"""Open-weight model client for free hosted APIs, all OpenAI-compatible: Groq, NVIDIA,
Cloudflare Workers AI, Mistral, SambaNova, Google (Gemma), Z.ai, OpenRouter and GitHub Models.

A provider whose secret is missing is skipped. A chain entry with model "auto" asks that
provider for its current model list and adds every open-weight chat model it serves,
so the pool keeps up when hosts add or retire models.

Only models listed in config/pipeline.json -> models.text / models.vision can be
called; anything else raises before a request is made. Each call is validated
by the caller's check function; a rejected answer is sent back once with the
error so the model can repair it, then the next model in the chain is tried.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from . import budget, events, store

ENDPOINTS = {
    "ollama": ("http://127.0.0.1:11434/api/chat", "OLLAMA_HOST"),
}
KEYLESS = {"ovh"}
ANON = "anonymous"
# Model-list endpoints used by "auto" entries.
MODEL_LISTS = {
    "groq": "https://api.groq.com/openai/v1/models",
    "nvidia": "https://integrate.api.nvidia.com/v1/models",
    "mistral": "https://api.mistral.ai/v1/models",
    "sambanova": "https://api.sambanova.ai/v1/models",
    "google": "https://generativelanguage.googleapis.com/v1beta/openai/models",
    "cloudflare": "https://api.cloudflare.com/client/v4/accounts/{account}/ai/models/search?task=Text%20Generation&per_page=100",
    "ovh": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/models",
}
# Names that mark a model as not a general chat model (embeddings, safety filters, speech...).
NOT_CHAT = ("embed", "rerank", "guard", "safeguard", "whisper", "tts", "orpheus", "reward", "retriev",
            "parse", "ocr", "clip", "speech", "audio", "lora", "diffusion", "flux", "-base", "medium")
# Hosts whose Gemma models reject a system message: it is folded into the user turn.
NO_SYSTEM = {"google"}
MAX_TOKENS = {"groq": 8000, "openrouter": 8000}
_fake: Callable | None = None
# Token usage the last _call() reported (None when the host sent none).
_last_usage: int | None = None
# Providers whose account-wide daily free allowance ran out during this process.
# Groq limits are per model, so Groq is never put here; its models fail over one by one.
_exhausted: set[str] = set()
_DAILY_CAP = {
    "cloudflare": ("4006", "daily free allocation"),
    "openrouter": ("free-models-per-day", "free model requests per day"),
    "nvidia": ("per day", "daily limit", "credits"),
    "mistral": ("per month", "monthly", "per day"),
    "sambanova": ("per day", "daily"),
    "zai": ("per day", "daily", "insufficient balance"),
}


class LLMError(RuntimeError):
    pass


def set_fake(fn: Callable | None) -> None:
    """Tests install a function (agent_id, prompt, kind) -> dict."""
    global _fake
    _fake = fn


def is_open(model: str) -> bool:
    fams = store.config()["models"].get("open_families", [])
    m = model.lower()
    return model == "auto" or model.startswith("auto-free") or any(f in m for f in fams)


_or_cache: dict = {}


def _openrouter_free(vision: bool) -> list[str]:
    """Current free open-weight models on OpenRouter (the free list rotates)."""
    key = "vision" if vision else "text"
    if key not in _or_cache:
        try:
            req = urllib.request.Request("https://openrouter.ai/api/v1/models", headers={"User-Agent": "dataaimentor-agents"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode())["data"]
        except Exception:  # noqa: BLE001
            data = []
        fams = store.config()["models"].get("open_families", [])
        picks = []
        for m in data:
            mid = m.get("id", "")
            mods = (m.get("architecture") or {}).get("input_modalities") or []
            if mid.endswith(":free") and any(f in mid.lower() for f in fams) and (not vision or "image" in mods):
                picks.append(mid)
        picks.sort(key=lambda x: next((i for i, f in enumerate(fams) if f in x.lower()), 99))
        _or_cache[key] = [m for m in picks if not any(w in m.lower() for w in NOT_CHAT)]
    return _or_cache[key]


_list_cache: dict = {}


def _listed(provider: str) -> list[str]:
    """Open-weight chat models a provider lists right now ([] if it can't be reached)."""
    if provider not in _list_cache:
        ids: list[str] = []
        token = _token(provider)
        if token and provider in MODEL_LISTS:
            url = MODEL_LISTS[provider].replace("{account}", os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""))
            try:
                req = urllib.request.Request(url, headers={**_auth(token), "User-Agent": "dataaimentor-agents"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    data = json.loads(r.read().decode())
                rows = data.get("data") or data.get("result") or []
                ids = [str(m.get("id") or m.get("name") or "") for m in rows if isinstance(m, dict)]
            except Exception as exc:  # noqa: BLE001 - discovery is best effort
                print(f"[llm] could not list {provider} models: {str(exc)[:120]}", flush=True)
        fams = store.config()["models"].get("open_families", [])
        picks = []
        for mid in ids:
            mid = mid.removeprefix("models/")
            low = mid.lower()
            if mid and any(f in low for f in fams) and not any(w in low for w in NOT_CHAT) and mid not in picks:
                picks.append(mid)
        picks.sort(key=lambda x: next((i for i, f in enumerate(fams) if f in x.lower()), 99))
        _list_cache[provider] = picks
    return _list_cache[provider]


def allowed(kind: str) -> list[dict]:
    entries = store.config()["models"][kind]
    seen = {(e["provider"], e["model"]) for e in entries}
    out = []
    for e in entries:
        if not is_open(e["model"]):
            raise LLMError(f"{e['model']} is not an open-weight model; refusing to call it")
        if e["provider"] == "openrouter" and e["model"].startswith("auto-free"):
            found = _openrouter_free(e["model"].endswith("vision"))
        elif e["model"] == "auto":
            found = _listed(e["provider"]) if kind == "text" else []
        else:
            out.append(e)
            continue
        for m in found[:e.get("max", 8)]:
            if (e["provider"], m) not in seen:
                seen.add((e["provider"], m))
                out.append({"provider": e["provider"], "model": m})
    return out


def _token(provider: str) -> str | None:
    # The only permitted inference provider is the local Ollama daemon.
    return ANON if provider == "ollama" else None


def _auth(token: str) -> dict:
    return {} if token == ANON else {"Authorization": f"Bearer {token}"}


def parse_json(raw: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()  # reasoning models
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
        raise


def _post(url: str, token: str, body: dict, timeout: int = 180, extra: dict | None = None) -> dict:
    headers = {**_auth(token), "Content-Type": "application/json",
               "Accept": "application/json", "User-Agent": "dataaimentor-agents"}
    headers.update(extra or {})
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode(errors="replace")
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        raise LLMError(f"non-JSON reply from {url.split('/')[2]}: {body[:160]!r}")


def _call(provider: str, model: str, messages: list, temperature: float, json_mode: bool) -> str:
    """Run inference only against the local Ollama daemon; never fall back to hosted APIs."""
    global _last_usage
    if provider != "ollama":
        raise LLMError(f"provider {provider!r} is disabled: local inference only")
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    local_messages = []
    for message in messages:
        content = message.get("content", "")
        images = []
        if isinstance(content, list):
            text_parts = []
            for item in content:
                if item.get("type") == "text":
                    text_parts.append(item.get("text", ""))
                elif item.get("type") == "image_url":
                    url = item.get("image_url", {}).get("url", "")
                    if url.startswith("data:") and "," in url:
                        images.append(url.split(",", 1)[1])
            content = "\\n".join(text_parts)
        row = {"role": message["role"], "content": content}
        if images:
            row["images"] = images
        local_messages.append(row)
    body = {
        "model": model,
        "messages": local_messages,
        "stream": False,
        "options": {"temperature": temperature, "num_predict": 4000},
    }
    if json_mode:
        body["format"] = "json"
    req = urllib.request.Request(
        host + "/api/chat",
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "dataaimentor-local-agents"},
    )
    try:
        with urllib.request.urlopen(req, timeout=240) as response:
            data = json.loads(response.read().decode())
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
        raise LLMError(f"local Ollama inference failed at {host}: {exc}") from exc
    content = (data.get("message") or {}).get("content") or ""
    if not content.strip():
        raise LLMError("local Ollama returned an empty completion")
    _last_usage = int(data.get("prompt_eval_count", 0) or 0) + int(data.get("eval_count", 0) or 0)
    return content

def ask_json(prompt: str, check: Callable[[dict], None] | None = None, *, system: str = "",
             temperature: float = 0.6, kind: str = "text", images: list[Path] | None = None) -> dict:
    """Ask the first available open-weight model for JSON that passes check()."""
    global _last_usage
    rec = events.current()
    if _fake:
        data = _fake(rec["agent"] if rec else "", prompt, kind)
        if check:
            check(data)
        return data

    sys_msg = (system + "\n" if system else "") + "Reply with one JSON object only. No markdown, no commentary."
    content: list | str = prompt
    if images:
        content = [{"type": "text", "text": prompt}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," +
                                                base64.b64encode(Path(p).read_bytes()).decode()}}
            for p in images]
    errors = []
    lim = budget.cfg()
    max_requests, repairs = int(lim["max_requests_per_ask"]), int(lim["repairs_per_model"])
    answered = 0  # requests that came back with an answer (and so cost tokens)
    for entry in allowed(kind):
        provider, model = entry["provider"], entry["model"]
        if not _token(provider) or provider in _exhausted:
            continue  # provider not configured or out of quota: fall through to the next one
        messages = [{"role": "system", "content": sys_msg}, {"role": "user", "content": content}]
        for attempt in range(1 + repairs):
            if answered >= max_requests:
                raise LLMError(f"gave up after {answered} model answers failed the checks (budget.max_requests_per_ask): "
                               + " | ".join(errors[-4:]))
            budget.check()  # raises BudgetExceeded once this lesson has used its tokens
            t0 = time.time()
            raw, tokens = "", 0
            _last_usage = None
            try:
                raw = _call(provider, model, messages, temperature, json_mode=True)
                answered += 1
                tokens = budget.charge(_last_usage or budget.estimate(sys_msg, prompt, raw,
                                                                      *[m["content"] for m in messages[2:]]))
                data = parse_json(raw)
                if check:
                    check(data)
                if rec is not None:
                    rec["model_calls"].append({"provider": provider, "model": model, "ok": True,
                                               "sec": round(time.time() - t0, 2), "tokens": tokens})
                return data
            except Exception as exc:  # noqa: BLE001 - any bad answer is fed back to the model
                if isinstance(exc, json.JSONDecodeError):
                    exc = ValueError(f"reply was not valid JSON ({exc}); it began {raw[:120]!r}")
                if rec is not None:
                    rec["model_calls"].append({"provider": provider, "model": model, "ok": False,
                                               "sec": round(time.time() - t0, 2), "tokens": tokens,
                                               "error": str(exc)[:200]})
                errors.append(f"{model}: {exc}")
                print(f"[llm] {model} attempt {attempt + 1} rejected: {str(exc)[:240]}", flush=True)
                if isinstance(exc, LLMError):
                    break  # transport failure: move to the next model
                messages = messages[:2] + [
                    {"role": "assistant", "content": raw[:8000]},
                    {"role": "user", "content": f"That answer was rejected: {exc}. Return the full corrected JSON."}]
    raise LLMError("all open-weight models failed: " + " | ".join(errors[-6:]))
