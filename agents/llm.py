"""Strict local-only open-weight model client using the runner's Ollama daemon.

Text, vision and critic requests are sent only to the local Ollama service.
Hosted model providers and dynamic hosted model discovery are disabled.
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
MODEL_LISTS = {}  # Hosted model discovery is intentionally disabled.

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
    """Hosted model discovery is disabled by policy."""
    return []


def _listed(provider: str) -> list[str]:
    """Hosted model discovery is disabled by policy."""
    return []


def allowed(kind: str) -> list[dict]:
    """Return configured local Ollama models only; reject every hosted provider."""
    entries = store.config()["models"][kind]
    out = []
    for entry in entries:
        if entry.get("provider") != "ollama":
            raise LLMError(f"{entry.get('provider')!r} is disabled: local inference only")
        if not is_open(entry["model"]):
            raise LLMError(f"{entry['model']} is not an approved open model; refusing to call it")
        out.append(entry)
    return out


def _token(provider: str) -> str | None:
    # The only permitted inference provider is the local Ollama daemon.
    return ANON if provider == "ollama" else None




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
