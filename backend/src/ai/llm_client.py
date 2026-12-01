"""Unified LLM client supporting OpenAI, Anthropic, OpenRouter, and Ollama."""

import logging
from dataclasses import dataclass

from src.ai.encryption import decrypt_api_key
from src.ai.models import AiProvider
from src.insecure_tls import tls_verify

logger = logging.getLogger("roboscope.ai.llm_client")


@dataclass
class LlmResponse:
    """Response from an LLM call."""

    content: str
    tokens_used: int


def call_llm(provider: AiProvider, system_prompt: str, user_prompt: str) -> LlmResponse:
    """Send a chat completion request to the configured LLM provider.

    Supports: openai, anthropic, openrouter, ollama.
    All except Anthropic use the OpenAI-compatible API format.
    """
    api_key = None
    if provider.api_key_encrypted:
        api_key = decrypt_api_key(provider.api_key_encrypted)

    if provider.provider_type == "anthropic":
        return _call_anthropic(provider, api_key, system_prompt, user_prompt)
    else:
        return _call_openai_compatible(provider, api_key, system_prompt, user_prompt)


def openai_compatible_url(provider: AiProvider) -> str:
    """The chat-completions URL of an OpenAI-compatible provider."""
    base_url = provider.api_base_url
    if not base_url and provider.provider_type == "litellm":
        raise ValueError(
            "LiteLLM provider requires a Base URL (the gateway endpoint, "
            "e.g. http://litellm.internal:4000)."
        )
    if not base_url:
        if provider.provider_type == "openrouter":
            base_url = "https://openrouter.ai/api/v1"
        elif provider.provider_type == "ollama":
            base_url = "http://localhost:11434/v1"
        else:
            base_url = "https://api.openai.com/v1"
    return f"{base_url.rstrip('/')}/chat/completions"


def _call_openai_compatible(
    provider: AiProvider,
    api_key: str | None,
    system_prompt: str,
    user_prompt: str,
) -> LlmResponse:
    """Call an OpenAI-compatible API (OpenAI, OpenRouter, Ollama, Azure)."""
    import httpx

    url = openai_compatible_url(provider)

    headers: dict[str, str] = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": provider.model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": provider.temperature,
        "max_tokens": provider.max_tokens,
    }

    logger.info(
        "Calling %s (%s) model=%s",
        provider.provider_type,
        url,
        provider.model_name,
    )

    # M3: a short connect timeout + a bounded read timeout. The old flat
    # timeout=300 meant a misconfigured/unreachable provider (e.g. Ollama not
    # running) blocked the single ThreadPoolExecutor(max_workers=1) for 5
    # minutes, starving every other background task. Translate connection /
    # timeout errors into a clear, actionable message.
    timeout = httpx.Timeout(120.0, connect=5.0)
    try:
        with httpx.Client(timeout=timeout, verify=tls_verify()) as client:
            response = client.post(url, json=payload, headers=headers)
            if response.status_code >= 400:
                _raise_with_body(response)
            data = response.json()
    except httpx.ConnectError as e:
        raise RuntimeError(
            f"LLM provider unreachable at {url} — check the provider URL and "
            "that the service is running."
        ) from e
    except httpx.TimeoutException as e:
        raise RuntimeError(
            f"LLM provider timed out at {url} — it may be overloaded or unreachable."
        ) from e

    # H4: validate shape — providers/proxies (e.g. Ollama under load) can
    # return 200 with `choices: []` or a missing message/content. The old
    # direct index/key access raised an opaque IndexError/KeyError that
    # surfaced as a cryptic job failure; give a clear, actionable message.
    choices = data.get("choices") or []
    content = choices[0].get("message", {}).get("content") if choices else None
    if not content:
        raise RuntimeError(
            "The LLM returned no content (empty 'choices' or missing message). "
            "The provider may be overloaded or the request was content-filtered."
        )
    tokens = data.get("usage", {}).get("total_tokens", 0)

    return LlmResponse(content=content, tokens_used=tokens)


def anthropic_url(provider: AiProvider) -> str:
    """The Messages API URL of an Anthropic provider."""
    return f"{(provider.api_base_url or 'https://api.anthropic.com').rstrip('/')}/v1/messages"


def _call_anthropic(
    provider: AiProvider,
    api_key: str | None,
    system_prompt: str,
    user_prompt: str,
) -> LlmResponse:
    """Call the Anthropic Messages API."""
    import httpx

    url = anthropic_url(provider)

    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "anthropic-version": "2023-06-01",
    }
    if api_key:
        headers["x-api-key"] = api_key

    # Clamp temperature to Anthropic's valid range (0.0–1.0)
    temperature = min(max(provider.temperature, 0.0), 1.0)

    payload = {
        "model": provider.model_name,
        "max_tokens": provider.max_tokens,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
        "temperature": temperature,
    }

    logger.info(
        "Calling anthropic (%s) model=%s",
        url,
        provider.model_name,
    )

    # M3: a short connect timeout + a bounded read timeout. The old flat
    # timeout=300 meant a misconfigured/unreachable provider (e.g. Ollama not
    # running) blocked the single ThreadPoolExecutor(max_workers=1) for 5
    # minutes, starving every other background task. Translate connection /
    # timeout errors into a clear, actionable message.
    timeout = httpx.Timeout(120.0, connect=5.0)
    try:
        with httpx.Client(timeout=timeout, verify=tls_verify()) as client:
            response = client.post(url, json=payload, headers=headers)
            if response.status_code >= 400:
                _raise_with_body(response)
            data = response.json()
    except httpx.ConnectError as e:
        raise RuntimeError(
            f"LLM provider unreachable at {url} — check the provider URL and "
            "that the service is running."
        ) from e
    except httpx.TimeoutException as e:
        raise RuntimeError(
            f"LLM provider timed out at {url} — it may be overloaded or unreachable."
        ) from e

    content = ""
    for block in data.get("content", []):
        if block.get("type") == "text":
            content += block["text"]

    tokens = data.get("usage", {}).get("input_tokens", 0) + data.get("usage", {}).get(
        "output_tokens", 0
    )

    return LlmResponse(content=content, tokens_used=tokens)


def _raise_with_body(response) -> None:
    """Raise an error that includes the API response body for debugging."""
    try:
        body = response.json()
        detail = body.get("error", {}).get("message", "") or str(body)
    except Exception:
        detail = response.text[:500]
    raise RuntimeError(f"LLM API error {response.status_code}: {detail}")
