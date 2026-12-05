"""Open-weight model client: Groq and GitHub Models, OpenAI-compatible APIs.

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

from . import events, store

ENDPOINTS = {
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
    "github": ("https://models.github.ai/inference/chat/completions", "GITHUB_MODELS_TOKEN"),
}
_fake: Callable | None = None


class LLMError(RuntimeError):
    pass


def set_fake(fn: Callable | None) -> None:
    """Tests install a function (agent_id, prompt, kind) -> dict."""
    global _fake
    _fake = fn


def allowed(kind: str) -> list[dict]:
    return store.config()["models"][kind]


def _token(provider: str) -> str | None:
    _, env = ENDPOINTS[provider]
    tok = os.environ.get(env)
    if not tok and provider == "github":
        tok = os.environ.get("GITHUB_TOKEN")
    return tok


def parse_json(raw: str) -> dict:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
        raise


def _post(url: str, token: str, body: dict, timeout: int = 180) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json",
        "Accept": "application/json", "User-Agent": "dataaimentor-agents"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode(errors="replace")
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        raise LLMError(f"non-JSON reply from {url.split('/')[2]}: {body[:160]!r}")


def _call(provider: str, model: str, messages: list, temperature: float, json_mode: bool) -> str:
    url, _ = ENDPOINTS[provider]
    token = _token(provider)
    if not token:
        raise LLMError(f"{provider}: no token configured")
    body = {"model": model, "messages": messages, "temperature": temperature,
            "max_tokens": 4000 if provider == "github" else 8000}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if provider == "groq" and model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "medium"
    last = None
    for attempt in range(4):
        try:
            data = _post(url, token, body)
            content = data["choices"][0]["message"].get("content") or ""
            if not content.strip():
                raise LLMError("empty completion")
            return content
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            last = LLMError(f"{provider}/{model} HTTP {exc.code}: {detail}")
            if exc.code == 400 and json_mode and "response_format" in body:
                body.pop("response_format")  # some hosts reject JSON mode; prompt still demands JSON
                continue
            if exc.code in (401, 403, 404):
                break
            wait = min(60, int(exc.headers.get("retry-after", "0") or 0) or 4 * (attempt + 1))
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, LLMError, KeyError) as exc:
            last = LLMError(f"{provider}/{model}: {type(exc).__name__}: {exc}")
            time.sleep(3 * (attempt + 1))
    raise last or LLMError("unknown failure")


def ask_json(prompt: str, check: Callable[[dict], None] | None = None, *, system: str = "",
             temperature: float = 0.6, kind: str = "text", images: list[Path] | None = None) -> dict:
    """Ask the first available open-weight model for JSON that passes check()."""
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
    for entry in allowed(kind):
        provider, model = entry["provider"], entry["model"]
        messages = [{"role": "system", "content": sys_msg}, {"role": "user", "content": content}]
        for attempt in range(3):
            t0 = time.time()
            raw = ""
            try:
                raw = _call(provider, model, messages, temperature, json_mode=True)
                data = parse_json(raw)
                if check:
                    check(data)
                if rec is not None:
                    rec["model_calls"].append({"provider": provider, "model": model, "ok": True,
                                               "sec": round(time.time() - t0, 2)})
                return data
            except Exception as exc:  # noqa: BLE001 - any bad answer is fed back to the model
                if isinstance(exc, json.JSONDecodeError):
                    exc = ValueError(f"reply was not valid JSON ({exc}); it began {raw[:120]!r}")
                if rec is not None:
                    rec["model_calls"].append({"provider": provider, "model": model, "ok": False,
                                               "sec": round(time.time() - t0, 2), "error": str(exc)[:200]})
                errors.append(f"{model}: {exc}")
                print(f"[llm] {model} attempt {attempt + 1} rejected: {str(exc)[:240]}", flush=True)
                if isinstance(exc, LLMError):
                    break  # transport failure: move to the next model
                messages = messages[:2] + [
                    {"role": "assistant", "content": raw[:8000]},
                    {"role": "user", "content": f"That answer was rejected: {exc}. Return the full corrected JSON."}]
    raise LLMError("all open-weight models failed: " + " | ".join(errors[-6:]))
