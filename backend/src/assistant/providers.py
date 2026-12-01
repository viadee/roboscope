"""Streaming replies from a model provider, in the two wire formats provider
management supports: Anthropic, and OpenAI-compatible (OpenAI, OpenRouter,
Ollama, LiteLLM).

A stream yields parts: `{"text": str}` for a piece of answer text and
`{"usage": int}` for tokens the provider reports. `STREAMS` maps a provider
type to its stream; an unknown type has none, which is how a test-only
stand-in stays unreachable in production.
"""

import json
from collections.abc import Callable, Iterator

import httpx

from src.ai.encryption import decrypt_api_key
from src.ai.llm_client import openai_compatible_url
from src.ai.models import AiProvider
from src.insecure_tls import tls_verify

Stream = Callable[[AiProvider, str, list[dict]], Iterator[dict]]


def _client() -> httpx.Client:
    # Outbound to the model provider: honours INSECURE_TLS like every other path.
    return httpx.Client(timeout=httpx.Timeout(120.0, connect=5.0), verify=tls_verify())


def _api_key(provider: AiProvider) -> str | None:
    return decrypt_api_key(provider.api_key_encrypted) if provider.api_key_encrypted else None


def _sse_data(client: httpx.Client, url: str, headers: dict, payload: dict) -> Iterator[dict]:
    """POST and yield the JSON of each `data:` line of the event stream."""
    try:
        with client.stream("POST", url, json=payload, headers=headers) as response:
            if response.status_code >= 400:
                body = response.read().decode(errors="replace")[:500]
                raise RuntimeError(f"LLM API error {response.status_code}: {body}")
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                yield json.loads(data)
    except httpx.ConnectError as e:
        raise RuntimeError(f"LLM provider unreachable at {url}") from e
    except httpx.TimeoutException as e:
        raise RuntimeError(f"LLM provider timed out at {url}") from e


def stream_anthropic(provider: AiProvider, system: str, messages: list[dict]) -> Iterator[dict]:
    url = f"{(provider.api_base_url or 'https://api.anthropic.com').rstrip('/')}/v1/messages"
    headers = {"anthropic-version": "2023-06-01"}
    if key := _api_key(provider):
        headers["x-api-key"] = key
    payload = {
        "model": provider.model_name,
        "max_tokens": provider.max_tokens,
        "temperature": min(max(provider.temperature, 0.0), 1.0),
        "system": system,
        "messages": messages,
        "stream": True,
    }
    with _client() as client:
        for event in _sse_data(client, url, headers, payload):
            kind = event.get("type")
            if kind == "content_block_delta" and event["delta"].get("type") == "text_delta":
                yield {"text": event["delta"]["text"]}
            elif kind == "message_start":
                yield {"usage": event["message"].get("usage", {}).get("input_tokens", 0)}
            elif kind == "message_delta":
                yield {"usage": event.get("usage", {}).get("output_tokens", 0)}
            elif kind == "error":
                raise RuntimeError(f"LLM API error: {event['error'].get('message', '')}")


def stream_openai(provider: AiProvider, system: str, messages: list[dict]) -> Iterator[dict]:
    url = openai_compatible_url(provider)
    headers = {}
    if key := _api_key(provider):
        headers["Authorization"] = f"Bearer {key}"
    payload = {
        "model": provider.model_name,
        "max_tokens": provider.max_tokens,
        "temperature": provider.temperature,
        "messages": [{"role": "system", "content": system}, *messages],
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    with _client() as client:
        for chunk in _sse_data(client, url, headers, payload):
            for choice in chunk.get("choices") or []:
                if text := (choice.get("delta") or {}).get("content"):
                    yield {"text": text}
            if usage := chunk.get("usage"):
                yield {"usage": usage.get("total_tokens", 0)}


STREAMS: dict[str, Stream] = {
    "anthropic": stream_anthropic,
    "openai": stream_openai,
    "openrouter": stream_openai,
    "ollama": stream_openai,
    "litellm": stream_openai,
}


def stream_reply(provider: AiProvider, system: str, messages: list[dict]) -> Iterator[dict]:
    stream = STREAMS.get(provider.provider_type)
    if stream is None:
        raise RuntimeError(f"Provider type '{provider.provider_type}' cannot drive the assistant")
    return stream(provider, system, messages)
