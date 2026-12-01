"""Streaming replies from a model provider, in the two wire formats provider
management supports: Anthropic, and OpenAI-compatible (OpenAI, OpenRouter,
Ollama, LiteLLM).

A stream takes the conversation in a neutral shape and converts it to its
wire format: `{"role": "user"|"assistant", "content": str}`, an assistant
message may add `"tool_calls": [{"id", "name", "arguments": dict}]`, and a
tool's result is `{"role": "tool", "tool_call_id": str, "content": str}`.
Tools are offered as `{"name", "description", "parameters": JSON Schema}`.

A stream yields parts: `{"text": str}` for a piece of answer text,
`{"tool_call": {"id", "name", "arguments": dict}}` for a complete tool call,
and `{"usage": int}` for tokens the provider reports. `STREAMS` maps a provider
type to its stream; an unknown type has none, which is how a test-only
stand-in stays unreachable in production.
"""

import json
import logging
from collections.abc import Callable, Iterator

import httpx

from src.ai.encryption import decrypt_api_key
from src.ai.llm_client import anthropic_url, openai_compatible_url
from src.ai.models import AiProvider
from src.assistant.masking import mask_urls
from src.insecure_tls import tls_verify

logger = logging.getLogger("roboscope.assistant")

Stream = Callable[[AiProvider, str, list[dict], list[dict]], Iterator[dict]]


def _client() -> httpx.Client:
    # Outbound to the model provider: honours INSECURE_TLS like every other path.
    return httpx.Client(timeout=httpx.Timeout(120.0, connect=5.0), verify=tls_verify())


def _api_key(provider: AiProvider) -> str | None:
    return decrypt_api_key(provider.api_key_encrypted) if provider.api_key_encrypted else None


def _sse_data(client: httpx.Client, url: str, headers: dict, payload: dict) -> Iterator[dict]:
    """POST and yield the JSON of each `data:` line of the event stream.

    A failure raises a RuntimeError with a fixed text any chat user may read;
    the provider's own answer and its URL go to the server log only, the URL's
    credentials masked."""
    try:
        with client.stream("POST", url, json=payload, headers=headers) as response:
            if response.status_code >= 400:
                body = response.read().decode(errors="replace")[:500]
                logger.warning(
                    "Model provider %s answered HTTP %s: %s",
                    mask_urls(url),
                    response.status_code,
                    mask_urls(body),
                )
                raise RuntimeError(
                    f"The model provider refused the request (HTTP {response.status_code})."
                )
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                yield json.loads(data)
    except httpx.ConnectError as e:
        logger.warning("Model provider unreachable at %s: %s", mask_urls(url), e)
        raise RuntimeError("The model provider is unreachable.") from e
    except httpx.TimeoutException as e:
        logger.warning("Model provider timed out at %s: %s", mask_urls(url), e)
        raise RuntimeError("The model provider did not answer in time.") from e


def _arguments(raw: str) -> dict:
    """A tool call's arguments; anything but a JSON object counts as none."""
    try:
        args = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return args if isinstance(args, dict) else {}


def _anthropic_messages(messages: list[dict]) -> list[dict]:
    out: list[dict] = []
    for m in messages:
        if m["role"] == "tool":
            role = "user"
            blocks = [
                {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
            ]
        else:
            role = m["role"]
            blocks = [{"type": "text", "text": m["content"]}] if m["content"] else []
            blocks += [
                {"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["arguments"]}
                for c in m.get("tool_calls") or []
            ]
        if not blocks:
            continue
        # Roles must alternate: all results of one step go back in one user
        # message, and a question after a stopped turn joins the one before.
        if out and out[-1]["role"] == role:
            out[-1]["content"] += blocks
        else:
            out.append({"role": role, "content": blocks})
    return out


def stream_anthropic(
    provider: AiProvider, system: str, messages: list[dict], tools: list[dict]
) -> Iterator[dict]:
    url = anthropic_url(provider)
    headers = {"anthropic-version": "2023-06-01"}
    if key := _api_key(provider):
        headers["x-api-key"] = key
    payload = {
        "model": provider.model_name,
        "max_tokens": provider.max_tokens,
        "temperature": min(max(provider.temperature, 0.0), 1.0),
        "system": system,
        "messages": _anthropic_messages(messages),
        "stream": True,
    }
    if tools:
        payload["tools"] = [
            {"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
            for t in tools
        ]
    calls: dict[int, dict] = {}  # content block index -> tool call being streamed
    with _client() as client:
        for event in _sse_data(client, url, headers, payload):
            kind = event.get("type")
            if kind == "content_block_delta":
                delta = event["delta"]
                if delta.get("type") == "text_delta":
                    yield {"text": delta["text"]}
                elif delta.get("type") == "input_json_delta":
                    calls[event["index"]]["json"] += delta.get("partial_json", "")
            elif kind == "content_block_start" and event["content_block"]["type"] == "tool_use":
                block = event["content_block"]
                calls[event["index"]] = {"id": block["id"], "name": block["name"], "json": ""}
            elif kind == "content_block_stop" and event["index"] in calls:
                c = calls.pop(event["index"])
                yield {
                    "tool_call": {
                        "id": c["id"],
                        "name": c["name"],
                        "arguments": _arguments(c["json"]),
                    }
                }
            elif kind == "message_start":
                yield {"usage": event["message"].get("usage", {}).get("input_tokens", 0)}
            elif kind == "message_delta":
                yield {"usage": event.get("usage", {}).get("output_tokens", 0)}
            elif kind == "error":
                logger.warning("Model provider reported: %s", mask_urls(str(event["error"])))
                raise RuntimeError("The model provider reported an error.")


def _openai_messages(messages: list[dict]) -> list[dict]:
    out = []
    for m in messages:
        if m.get("tool_calls"):
            m = {
                "role": "assistant",
                "content": m["content"] or None,
                "tool_calls": [
                    {
                        "id": c["id"],
                        "type": "function",
                        "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])},
                    }
                    for c in m["tool_calls"]
                ],
            }
        out.append(m)  # user, plain assistant and tool messages already fit
    return out


def stream_openai(
    provider: AiProvider, system: str, messages: list[dict], tools: list[dict]
) -> Iterator[dict]:
    url = openai_compatible_url(provider)
    headers = {}
    if key := _api_key(provider):
        headers["Authorization"] = f"Bearer {key}"
    payload = {
        "model": provider.model_name,
        "max_tokens": provider.max_tokens,
        "temperature": provider.temperature,
        "messages": [{"role": "system", "content": system}, *_openai_messages(messages)],
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if tools:
        payload["tools"] = [{"type": "function", "function": t} for t in tools]
    calls: dict[int, dict] = {}  # tool call index -> call being streamed in pieces
    with _client() as client:
        for chunk in _sse_data(client, url, headers, payload):
            for choice in chunk.get("choices") or []:
                delta = choice.get("delta") or {}
                if text := delta.get("content"):
                    yield {"text": text}
                for piece in delta.get("tool_calls") or []:
                    # Ollama sends each call whole and may leave out the index.
                    index = piece.get("index")
                    c = calls.setdefault(
                        len(calls) if index is None else index, {"id": None, "name": "", "json": ""}
                    )
                    c["id"] = c["id"] or piece.get("id")
                    fn = piece.get("function") or {}
                    c["name"] += fn.get("name") or ""
                    args = fn.get("arguments") or ""
                    c["json"] += args if isinstance(args, str) else json.dumps(args)
            if usage := chunk.get("usage"):
                yield {"usage": usage.get("total_tokens", 0)}
    for i, c in sorted(calls.items()):
        yield {
            "tool_call": {
                "id": c["id"] or f"call_{i}",
                "name": c["name"],
                "arguments": _arguments(c["json"]),
            }
        }


STREAMS: dict[str, Stream] = {
    "anthropic": stream_anthropic,
    "openai": stream_openai,
    "openrouter": stream_openai,
    "ollama": stream_openai,
    "litellm": stream_openai,
}


def stream_reply(
    provider: AiProvider, system: str, messages: list[dict], tools: list[dict]
) -> Iterator[dict]:
    stream = STREAMS.get(provider.provider_type)
    if stream is None:
        raise RuntimeError(f"Provider type '{provider.provider_type}' cannot drive the assistant")
    return stream(provider, system, messages, tools)
