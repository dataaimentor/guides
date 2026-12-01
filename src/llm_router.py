"""Zero-cost open-weight LLM router for Data AI Mentor.

Routing order: local Ollama -> Groq free tier -> OpenRouter :free models ->
Cloudflare Workers AI free allocation -> Gemini fallback (handled by generate.py).

Only explicitly free endpoints are used. No paid model IDs are permitted.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

OLLAMA_DEFAULT_MODELS = (
    "qwen3:8b",
    "qwen2.5-coder:7b",
    "deepseek-r1:8b",
    "mistral:7b-instruct",
)

GROQ_MODELS = (
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
)

CLOUDFLARE_MODELS = (
    "@cf/openai/gpt-oss-120b",
    "@cf/openai/gpt-oss-20b",
    "@cf/qwen/qwen3.8-27b",
    "@cf/google/gemma-4-26b-a4b-it",
)

OPENROUTER_PREFERRED = (
    "nvidia/nemotron-3.5-lightning:free",
    "recursive/flint-v1.0:free",
    "google/gemma-4-26b-a4b-it:free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "baidu/ernie-5.5-flash-preview-20261110:free",
    "liquid/lfm-3-1.7b-20261106:free",
)

# Restrict dynamic discovery to known open-weight model families. Pricing is
# checked independently; a model must have a :free endpoint and $0 input/output.
OPEN_MODEL_FAMILIES = (
    "nvidia/", "recursive/", "google/", "qwen/", "deepseek/", "mistralai/",
    "baidu/", "liquid/",
)

_cursors: dict[str, int] = {}
_cooldowns: dict[str, float] = {}
_provider_cursor = 0
_openrouter_cache: list[str] | None = None
_groq_cache: list[str] | None = None


class ProviderFailure(RuntimeError):
    def __init__(self, provider: str, model: str, message: str,
                 provider_wide: bool = False, status_code: int | None = None):
        super().__init__(f"{provider}/{model}: {message}")
        self.provider = provider
        self.model = model
        self.provider_wide = provider_wide
        self.status_code = status_code


class NoFreeProviderAvailable(RuntimeError):
    """No configured zero-cost provider could complete the request."""


@dataclass(frozen=True)
class Provider:
    name: str
    endpoint: str
    key: str
    models: tuple[str, ...]
    headers: dict[str, str]
    kind: str = "openai"


def _json_request(url: str, headers: dict[str, str], body: bytes | None = None,
                  timeout: int = 25) -> dict[str, Any]:
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read().decode("utf-8", errors="replace")
    return json.loads(raw)


def discover_groq_open_models(key: str) -> list[str]:
    """Use the provider's live catalogue, but only our reviewed open-model allowlist."""
    global _groq_cache
    if _groq_cache is not None:
        return list(_groq_cache)
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
    try:
        data = _json_request("https://api.groq.com/openai/v1/models", headers, timeout=20)
        active = {item.get("id") for item in data.get("data", [])}
        _groq_cache = [model for model in GROQ_MODELS if model in active]
    except Exception as exc:
        print(f"Groq model discovery unavailable: {type(exc).__name__}: {exc}", file=sys.stderr)
        _groq_cache = list(GROQ_MODELS)
    return list(_groq_cache)


def discover_openrouter_free_models(key: str) -> list[str]:
    """Discover currently available free endpoints; never select paid models."""
    global _openrouter_cache
    if _openrouter_cache is not None:
        return list(_openrouter_cache)
    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": "dataaimentor-guides/2.0",
    }
    try:
        data = _json_request("https://openrouter.ai/api/v1/models", headers, timeout=20)
        available = []
        for item in data.get("data", []):
            model_id = str(item.get("id", ""))
            pricing = item.get("pricing") or {}
            architecture = item.get("architecture") or {}
            input_modes = architecture.get("input_modalities") or []
            output_modes = architecture.get("output_modalities") or []
            try:
                prompt_price = float(pricing["prompt"])
                completion_price = float(pricing["completion"])
            except (KeyError, TypeError, ValueError):
                continue
            if not model_id.endswith(":free"):
                continue
            if prompt_price != 0 or completion_price != 0:
                continue
            if not any(model_id.startswith(prefix) for prefix in OPEN_MODEL_FAMILIES):
                continue
            if "text" not in input_modes or "text" not in output_modes:
                continue
            if "embedding" in model_id.lower() or "rerank" in model_id.lower():
                continue
            available.append(model_id)
        ordered = [m for m in OPENROUTER_PREFERRED if m in available]
        ordered.extend(sorted(m for m in set(available) if m not in ordered))
        _openrouter_cache = ordered[:12]
    except Exception as exc:
        print(
            f"OpenRouter free-model discovery unavailable: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        # These are all explicit :free IDs; an unavailable ID will be skipped
        # by the normal 404/model fallback path. Never fall back to a paid slug.
        _openrouter_cache = list(OPENROUTER_PREFERRED)
    return list(_openrouter_cache)


def configured_providers() -> list[Provider]:
    providers: list[Provider] = []
    ollama_url = os.environ.get("OLLAMA_BASE_URL", "").strip()
    if ollama_url:
        if not ollama_url.endswith("/chat/completions"):
            ollama_url = ollama_url.rstrip("/")
            ollama_url += "/chat/completions" if ollama_url.endswith("/v1") else "/v1/chat/completions"
        ollama_models = tuple(
            model.strip() for model in (
                os.environ.get("OLLAMA_MODELS", "").strip()
                or ",".join(OLLAMA_DEFAULT_MODELS)
            ).split(",") if model.strip()
        )
        if ollama_models:
            providers.append(Provider(
                "ollama", ollama_url, "ollama", ollama_models,
                {"Authorization": "Bearer ollama"},
            ))
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    groq_free_ack = os.environ.get("GROQ_FREE_TIER_ACK", "").lower() in ("1", "true", "yes")
    if groq_key and groq_free_ack:
        models = discover_groq_open_models(groq_key)
        if models:
            providers.append(Provider(
                "groq", "https://api.groq.com/openai/v1/chat/completions",
                groq_key, tuple(models),
                {"Authorization": f"Bearer {groq_key}"},
            ))

    # OpenRouter :free variants are explicitly $0. Keep this ahead of
    # Workers AI to conserve the daily free neuron allocation.
    or_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if or_key:
        models = discover_openrouter_free_models(or_key)
        if models:
            providers.append(Provider(
                "openrouter", "https://openrouter.ai/api/v1/chat/completions",
                or_key, tuple(models),
                {
                    "Authorization": f"Bearer {or_key}",
                    "HTTP-Referer": "https://github.com/dataaimentor/guides",
                    "X-Title": "Data AI Mentor",
                },
            ))

    cf_key = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    cf_account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    cf_free_ack = os.environ.get("CLOUDFLARE_FREE_TIER_ACK", "").lower() in ("1", "true", "yes")
    if cf_key and cf_account and cf_free_ack:
        providers.append(Provider(
            "cloudflare",
            f"https://api.cloudflare.com/client/v4/accounts/{cf_account}/ai/v1/chat/completions",
            cf_key, CLOUDFLARE_MODELS,
            {"Authorization": f"Bearer {cf_key}"},
        ))
    return providers

def _parse_json(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        if start < 0:
            raise ValueError("Model response contained no JSON object")
        depth = 0
        quoted = escaped = False
        end = None
        for i in range(start, len(text)):
            char = text[i]
            if quoted:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if end is None:
            raise ValueError("Model response contained incomplete JSON")
        value = json.loads(text[start:end])
    if not isinstance(value, dict):
        raise ValueError("Model response must be a JSON object")
    return value


def _call(provider: Provider, model: str, prompt: str,
          temperature: float, max_tokens: int) -> str:
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an expert technical assistant. Follow the user instructions "
                    "exactly. For JSON tasks, return exactly one JSON object."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
    }
    if provider.name == "groq":
        payload["max_completion_tokens"] = max_tokens
    else:
        payload["max_tokens"] = max_tokens
    payload = json.dumps(payload).encode()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "dataaimentor-guides/2.0",
        **provider.headers,
    }
    try:
        data = _json_request(provider.endpoint, headers, payload, timeout=180)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        preview = " ".join(body[:300].split())
        provider_wide = exc.code in (401, 403, 500, 502, 503, 504) or (
            exc.code == 429 and provider.name != "groq"
        )
        raise ProviderFailure(
            provider.name, model, f"HTTP {exc.code}: {preview}",
            provider_wide, status_code=exc.code,
        ) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ProviderFailure(
            provider.name, model, f"{type(exc).__name__}: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise ProviderFailure(provider.name, model, "response body was not a JSON object")
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ProviderFailure(
            provider.name, model, f"response has no valid choices: {str(data)[:250]}"
        )
    choice = choices[0]
    message = choice.get("message") or {}
    if not isinstance(message, dict):
        raise ProviderFailure(provider.name, model, "choice.message was not an object")
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str) or not content.strip():
        raise ProviderFailure(
            provider.name, model,
            f"empty content; finish_reason={choice.get('finish_reason')!r}",
        )
    return content


def _generate(prompt: str, temperature: float, max_tokens: int,
              want_json: bool) -> str | dict:
    global _provider_cursor
    providers = configured_providers()
    failures = []
    if not providers:
        raise NoFreeProviderAvailable(
            "No free open-model provider configured. Set OLLAMA_BASE_URL, "
            "GROQ_API_KEY, OPENROUTER_API_KEY, or Cloudflare free-tier credentials."
        )

    # Round-robin across configured providers so free capacity is shared instead
    # of exhausting one provider while leaving the others unused.
    provider_start = _provider_cursor % len(providers)
    ordered = providers[provider_start:] + providers[:provider_start]
    now = time.monotonic()
    for provider in ordered:
        if _cooldowns.get(provider.name, 0) > now:
            failures.append(f"{provider.name}: provider cooldown active")
            continue
        start = _cursors.get(provider.name, 0) % len(provider.models)
        # Two model attempts per provider keeps quota use bounded. Failed
        # attempts advance the cursor so later stages reach the remaining models.
        attempts = min(2, len(provider.models))
        attempted = 0
        for offset in range(attempts):
            index = (start + offset) % len(provider.models)
            model = provider.models[index]
            attempted = offset + 1
            try:
                content = _call(provider, model, prompt, temperature, max_tokens)
                result = _parse_json(content) if want_json else content.strip()
                _cursors[provider.name] = (index + 1) % len(provider.models)
                _provider_cursor = (providers.index(provider) + 1) % len(providers)
                print(
                    f"LLM selected provider={provider.name} model={model}",
                    file=sys.stderr,
                )
                return result
            except ProviderFailure as exc:
                failures.append(str(exc))
                print(f"Open-model fallback: {exc}", file=sys.stderr)
                if exc.provider_wide:
                    if exc.status_code in (401, 403):
                        cooldown = 3600
                    elif exc.status_code == 429 and provider.name in ("openrouter", "cloudflare"):
                        cooldown = 12 * 60 * 60
                    else:
                        cooldown = 60
                    _cooldowns[provider.name] = time.monotonic() + cooldown
                    break
                continue
            except (ValueError, json.JSONDecodeError) as exc:
                failures.append(f"{provider.name}/{model}: invalid JSON: {exc}")
                print(
                    f"Open-model JSON rejected; trying another model "
                    f"provider={provider.name} model={model}: {exc}",
                    file=sys.stderr,
                )
                continue
        _cursors[provider.name] = (start + attempted) % len(provider.models)
    _provider_cursor = (provider_start + 1) % len(providers)
    summary = " | ".join(failures[-12:])
    raise NoFreeProviderAvailable(
        f"All configured free open-model providers failed: {summary}"
    )

def generate_json(prompt: str, temperature: float = 0.4,
                  max_tokens: int = 16384) -> dict:
    result = _generate(prompt, temperature, max_tokens, want_json=True)
    assert isinstance(result, dict)
    return result


def generate_text(prompt: str, temperature: float = 0.1,
                  max_tokens: int = 8192) -> str:
    result = _generate(prompt, temperature, max_tokens, want_json=False)
    assert isinstance(result, str)
    return result


def reset_state_for_tests() -> None:
    global _openrouter_cache, _groq_cache, _provider_cursor
    _cursors.clear()
    _cooldowns.clear()
    _provider_cursor = 0
    _openrouter_cache = None
    _groq_cache = None
