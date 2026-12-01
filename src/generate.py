"""Write one 20-page guide with Gemini, render it, and save the release metadata.

  python src/generate.py                      next topic in topics.json (needs GEMINI_API_KEY)
  python src/generate.py --spec FILE.json     render an existing spec, no API call
  python src/generate.py --mark-posted        advance history.json after the release succeeded
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TOPICS = ROOT / "topics.json"
HISTORY = ROOT / "history.json"
OUT = ROOT / "output"
CHECKPOINT = OUT / "generation-checkpoint.json"
IST = timezone(timedelta(hours=5, minutes=30))
MODELS = [m.strip() for m in os.environ.get("GEMINI_MODEL", "").split(",") if m.strip()]
MAX_HASHTAGS = 5
ATTEMPTS = 3
MIN_SECTION_CHARS = 1000


# ---------------------------------------------------------------- Gemini

def discover_models(key: str) -> list[str]:
    """Discover models enabled for this key; avoid stale model IDs."""
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models",
        headers={"x-goog-api-key": key, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        candidates = []
        for item in data.get("models", []):
            name = item.get("name", "").removeprefix("models/")
            lower = name.lower()
            if "generateContent" not in item.get("supportedGenerationMethods", []):
                continue
            if "gemini" not in lower or any(x in lower for x in ("embedding", "tts", "image", "live", "deprecated")):
                continue
            candidates.append(name)
    except Exception as exc:
        print(f"Gemini model discovery warning: {type(exc).__name__}: {exc}", file=sys.stderr)
        candidates = []
    candidates = sorted(set(candidates), key=lambda n: ("flash" not in n.lower(), "preview" in n.lower(), tuple(-int(v) for v in re.findall(r"\d+", n)), n.lower()))
    if MODELS:
        preferred = [m for m in MODELS if m in candidates]
        candidates = preferred + [m for m in candidates if m not in preferred]
    return candidates[:8] or ["gemini-2.5-flash"]

def _parse_json_response(raw: str) -> dict:
    """Parse a JSON object, tolerating fences and harmless surrounding prose."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Model returned empty message.content")
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        # Some compatible endpoints ignore the JSON-only instruction and wrap
        # the object in prose. Extract one balanced object without truncating
        # braces that appear inside quoted strings.
        start = text.find("{")
        if start < 0:
            raise ValueError("Model response contained no JSON object")
        depth, quoted, escaped, end = 0, False, False, None
        for index in range(start, len(text)):
            char = text[index]
            if quoted:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = False
                continue
            if char == '"':
                quoted = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        if end is None:
            raise ValueError("Model response contained an incomplete JSON object")
        value = json.loads(text[start:end])
    if not isinstance(value, dict):
        raise ValueError("Model response JSON must be an object")
    return value


OSS_GROQ_MODELS = tuple(
    model.strip() for model in os.environ.get(
        "GROQ_MODELS", "openai/gpt-oss-120b,openai/gpt-oss-20b"
    ).split(",") if model.strip()
)

def _response_preview(raw: str, limit: int = 240) -> str:
    return " ".join(raw[:limit].split())

def _call_openai_compat(endpoint: str, key: str, models: tuple[str, ...], prompt: str, temperature: float) -> dict:
    """Call an OpenAI-compatible provider with bounded retries and clear failures."""
    if not models:
        raise RuntimeError("No models configured for OpenAI-compatible provider")
    last = "no model tried"
    for model in models:
        for attempt, wait in enumerate((0, 3, 10), start=1):
            if wait:
                time.sleep(wait)
            payload = json.dumps({
                "model": model,
                "messages": [
                    {"role": "system", "content": "Return exactly one valid JSON object."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": temperature,
                "max_tokens": 16384,
            }).encode()
            req = urllib.request.Request(endpoint, data=payload, headers={
                "Content-Type": "application/json", "Accept": "application/json",
                "Authorization": f"Bearer {key}",
                "User-Agent": "dataaimentor-guides/2.0",
            })
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    status = getattr(resp, "status", 200)
                    content_type = getattr(resp, "headers", {}).get("Content-Type", "")
                    raw = resp.read().decode("utf-8", errors="replace")
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise RuntimeError(
                        f"Provider returned non-JSON HTTP {status}; "
                        f"content_type={content_type!r}; "
                        f"body_preview={_response_preview(raw)!r}"
                    ) from exc
                choices = data.get("choices") or []
                if not choices:
                    raise RuntimeError(
                        f"{model}: response has no choices; "
                        f"provider_error={str(data.get('error', data))[:300]!r}"
                    )
                choice = choices[0]
                message = choice.get("message") or {}
                content = message.get("content")
                if isinstance(content, list):
                    content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
                if not isinstance(content, str) or not content.strip():
                    last = f"{model}: empty content; finish_reason={choice.get('finish_reason')!r}"
                    break
                try:
                    return _parse_json_response(content)
                except (ValueError, json.JSONDecodeError) as exc:
                    last = f"{model}: invalid generated JSON: {exc}; preview={_response_preview(content)!r}"
                    break
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                last = f"{model}: HTTP {exc.code}; {_response_preview(body, 400)}"
                if exc.code in (401, 403):
                    raise RuntimeError(last) from exc
                if exc.code in (400, 404, 422) or exc.code not in (408, 425, 429, 500, 502, 503, 504):
                    break
                if attempt == 3:
                    break
            except (urllib.error.URLError, TimeoutError) as exc:
                last = f"{model}: network error {type(exc).__name__}: {exc}"
                if attempt == 3:
                    break
            except RuntimeError:
                raise
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                last = f"{model}: invalid provider response {type(exc).__name__}: {exc}"
                break
            print(f"LLM provider retry {attempt}/3 for {model}: {last}", file=sys.stderr)
        print(f"LLM provider model unavailable - {last}", file=sys.stderr)
    raise RuntimeError(f"OpenAI-compatible provider failed: {last}")

def call_gemini(prompt: str, temperature: float = 0.4) -> dict:
    """Use optional Groq first, then Gemini; GitHub Models has been retired."""
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_key:
        try:
            return _call_openai_compat(
                "https://api.groq.com/openai/v1/chat/completions",
                groq_key, OSS_GROQ_MODELS, prompt, temperature,
            )
        except Exception as exc:
            print(f"Groq unavailable; falling back to Gemini: {type(exc).__name__}: {exc}", file=sys.stderr)
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is required when Groq is unavailable")
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature, "responseMimeType": "application/json",
            "maxOutputTokens": 32768,
        },
    }).encode()
    models = discover_models(key)
    last = "no model tried"
    for model in models:
        for attempt, wait in enumerate((0, 4, 12), start=1):
            if wait:
                time.sleep(wait)
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                data=payload, headers={
                    "Content-Type": "application/json", "Accept": "application/json",
                    "x-goog-api-key": key,
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    status = getattr(resp, "status", 200)
                    content_type = resp.headers.get("Content-Type", "")
                    raw = resp.read().decode("utf-8", errors="replace")
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise RuntimeError(
                        f"Gemini returned non-JSON HTTP {status}; content_type={content_type!r}; "
                        f"body_preview={_response_preview(raw)!r}"
                    ) from exc
                candidates = data.get("candidates") or []
                if not candidates:
                    feedback = data.get("promptFeedback") or {}
                    last = f"{model}: no candidates; block_reason={feedback.get('blockReason')!r}"
                    break
                candidate = candidates[0]
                parts = (candidate.get("content") or {}).get("parts") or []
                content = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought"))
                if not content.strip():
                    last = f"{model}: empty content; finish_reason={candidate.get('finishReason')!r}"
                    break
                try:
                    return _parse_json_response(content)
                except (ValueError, json.JSONDecodeError) as exc:
                    last = f"{model}: invalid generated JSON: {exc}; preview={_response_preview(content)!r}"
                    break
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                last = f"{model}: HTTP {exc.code}; {_response_preview(body, 400)}"
                if exc.code in (401, 403):
                    raise RuntimeError(last) from exc
                if exc.code in (400, 404, 422) or exc.code not in (408, 425, 429, 500, 502, 503, 504):
                    break
                if attempt == 3:
                    break
            except (urllib.error.URLError, TimeoutError) as exc:
                last = f"{model}: network error {type(exc).__name__}: {exc}"
                if attempt == 3:
                    break
            except RuntimeError:
                raise
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                last = f"{model}: malformed Gemini response {type(exc).__name__}: {exc}"
                break
            print(f"Gemini retry {attempt}/3 for {model}: {last}", file=sys.stderr)
        print(f"Gemini model unavailable - {last}", file=sys.stderr)
    raise RuntimeError(f"Gemini failed across {len(models)} discovered model(s): {last}")

# ---------------------------------------------------------------- validation

def need(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def text_ok(value, limit: int, where: str) -> None:
    need(isinstance(value, str) and value.strip() != "", f"{where} must be non-empty text")
    need(len(value) <= limit, f"{where} is {len(value)} characters, maximum {limit}")


def check_python(code: str, where: str) -> None:
    try:
        ast.parse(code)
    except SyntaxError as exc:
        raise ValueError(f"{where}: Python syntax error on line {exc.lineno}: {exc.msg}") from exc


def check_code(item: dict, where: str, max_lines: int) -> None:
    code = item.get("code")
    need(isinstance(code, str) and code.strip() != "", f"{where}: empty code")
    lines = code.rstrip().split("\n")
    need(len(lines) <= max_lines, f"{where}: {len(lines)} code lines, maximum {max_lines}")
    need(max(map(len, lines)) <= 70, f"{where}: a code line exceeds 70 characters")
    if str(item.get("lang", "")).lower() == "python":
        check_python(code, where)


def check_outline(spec: dict) -> None:
    text_ok(spec.get("tagline"), 60, "tagline")
    text_ok(spec.get("description"), 170, "description")
    about = spec.get("about") or {}
    for key, low, high in (("prerequisites", 1, 3), ("outcomes", 3, 4), ("how_to", 3, 4)):
        need(isinstance(about.get(key), list) and low <= len(about[key]) <= high,
             f"about.{key} needs {low}-{high} items")
        for t in about[key]:
            text_ok(t, 90, f"about.{key}")
    terms = spec.get("key_terms")
    need(isinstance(terms, list) and 5 <= len(terms) <= 6, "key_terms needs 5-6 rows")
    for row in terms:
        need(isinstance(row, list) and len(row) == 2, "each key term is [term, meaning]")
        text_ok(row[0], 20, "term")
        text_ok(row[1], 60, "meaning")
    phases = spec.get("phases")
    need(isinstance(phases, list) and len(phases) == 3, "exactly 3 phases required")
    for phase, count in zip(phases, render.SECTIONS_PER_PHASE):
        text_ok(phase.get("name"), 14, "phase.name")
        text_ok(phase.get("summary"), 60, "phase.summary")
        text_ok(phase.get("milestone"), 70, "phase.milestone")
        need(len(phase.get("sections", [])) == count, f"phase {phase.get('name')} needs {count} sections")
        for s in phase["sections"]:
            text_ok(s.get("title"), 46, "section.title")
            text_ok(s.get("short"), 28, "section.short")
            kw = s.get("keywords")
            if isinstance(kw, str) and len(kw) > 40:
                trimmed = kw[:40].rsplit(",", 1)[0].strip() or kw[:40].rsplit(" ", 1)[0].strip() or kw[:40]
                s["keywords"] = trimmed
            text_ok(s.get("keywords"), 40, "section.keywords")
            hrs = s.get("hours")
            if isinstance(hrs, (int, float)) and not isinstance(hrs, bool):
                s["hours"] = max(5, min(80, int(round(float(hrs)))))
            need(isinstance(s.get("hours"), int) and 5 <= s["hours"] <= 80, "section.hours must be 5-80")


def check_table(block: dict, where: str, max_cols: int = 3) -> int:
    cols, rows = block.get("columns"), block.get("rows")
    need(isinstance(cols, list) and 2 <= len(cols) <= max_cols, f"{where}: table needs 2-{max_cols} columns")
    need(isinstance(rows, list) and 2 <= len(rows) <= 6, f"{where}: table needs 2-6 rows")
    total = 0
    for row in [cols] + rows:
        need(isinstance(row, list) and len(row) == len(cols), f"{where}: table row has wrong cell count")
        for cell in row:
            text_ok(cell, 60, f"{where}.table cell")
            total += len(cell)
    return total


def check_blocks(blocks, where: str) -> None:
    need(isinstance(blocks, list) and 6 <= len(blocks) <= 11, f"{where}: needs 6-11 blocks")
    kinds = [b.get("type") for b in blocks]
    need("code" in kinds, f"{where}: needs a code block")
    for required in ("table", "callout", "revise"):
        need(required in kinds, f"{where}: needs a {required} block")
    total = 0
    for b in blocks:
        kind = b.get("type")
        if kind in ("text", "heading"):
            text_ok(b.get("text"), 320 if kind == "text" else 50, f"{where}.{kind}")
            total += len(b["text"])
        elif kind == "bullets":
            need(isinstance(b.get("items"), list) and 2 <= len(b["items"]) <= 6, f"{where}: 2-6 bullets")
            for item in b["items"]:
                text_ok(item.get("text"), 130, f"{where}.bullet")
                total += len(item["text"]) + len(item.get("label") or "")
        elif kind == "code":
            check_code(b, where, 18)
            total += len(b["code"])
        elif kind == "callout":
            text_ok(b.get("label"), 24, f"{where}.callout.label")
            text_ok(b.get("text"), 180, f"{where}.callout.text")
        elif kind == "table":
            total += check_table(b, where)
        elif kind == "revise":
            need(isinstance(b.get("items"), list) and 2 <= len(b["items"]) <= 4, f"{where}: 2-4 revision questions")
            for item in b["items"]:
                text_ok(item.get("q"), 80, f"{where}.question")
                text_ok(item.get("a"), 140, f"{where}.answer")
                total += len(item["q"]) + len(item["a"])
        else:
            raise ValueError(f"{where}: unknown block type {kind!r}")
    need(total >= MIN_SECTION_CHARS,
         f"{where}: too thin ({total} characters, minimum {MIN_SECTION_CHARS})")


def check_extras(spec: dict) -> None:
    projects = spec.get("projects")
    need(isinstance(projects, list) and len(projects) == 5, "exactly 5 projects required")
    for pr in projects:
        text_ok(pr.get("name"), 38, "project.name")
        text_ok(pr.get("level"), 14, "project.level")
        text_ok(pr.get("build"), 110, "project.build")
        text_ok(pr.get("skills"), 80, "project.skills")
    sheet = spec.get("cheat_sheet")
    need(isinstance(sheet, list) and len(sheet) == 5, "exactly 5 cheat sheet items required")
    for item in sheet:
        text_ok(item.get("heading"), 40, "cheat.heading")
        check_code(item, "cheat sheet", 8)
    try:
        render.apply_document_theme(spec)
        render.cheat_sheet(spec)
    except render.Overflow as exc:
        raise ValueError(f"cheat sheet does not fit on one page: {exc}") from exc


def validate(spec: dict) -> None:
    check_outline(spec)
    for phase in spec["phases"]:
        for s in phase["sections"]:
            check_blocks(s.get("blocks"), s["title"])
    check_extras(spec)


# ---------------------------------------------------------------- prompts

STYLE = """You are writing a detailed study guide for @dataaimentor on Instagram.
Readers range from beginners to working engineers across the US, UK and other English-speaking markets.
Write globally useful technical education, not content tied to one country's hiring market or slang.
Rules:
- Be technically accurate and specific. Explain the why, trade-offs and failure modes.
- Use current, real APIs. Never invent functions, flags, products, statistics or prices.
- Use clear international English, default to US technical spelling, and avoid region-specific idioms.
- Use ISO 8601 dates and metric units where relevant; do not assume a local currency or country-specific service.
- Prefer practical, reusable examples for working engineers; explain production consequences, not only definitions.
- Across the wider editorial calendar, aim approximately for 45% hands-on tutorials, 25% production engineering,
  20% AI engineering and 10% career/interview education. Keep each individual guide tightly focused on its topic.
- Do not mention model version names; use a placeholder such as MODEL_NAME.
- Never put real keys or secrets in code.
- Plain ASCII punctuation. No emojis. No markdown syntax such as ** or backticks.
- Respect every character limit. Return only JSON."""


def ask(prompt: str, check) -> dict:
    """Call Gemini until the answer passes validation, feeding errors back."""
    feedback = ""
    for attempt in range(1, ATTEMPTS + 1):
        result = call_gemini(prompt + feedback)
        try:
            check(result)
            return result
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            print(f"Rejected answer {attempt}/{ATTEMPTS}: {exc}", file=sys.stderr)
            reason = str(exc)
            if "does not fit on one page" in reason or "page content does not fit" in reason:
                feedback = (
                    f"\n\nYour previous answer was rejected because a page overflowed: {reason}. "
                    "Rewrite the FULL response with substantially shorter page content. "
                    "Reduce the text and table content by at least 25 percent, use shorter code, "
                    "and remove repetition. Preserve the required block types, technical accuracy, "
                    "and the exact number and order of sections. Do not merely repeat the previous answer."
                )
            elif "code line exceeds" in reason:
                feedback = (
                    f"\n\nYour previous answer was rejected: {reason}. "
                    "Rewrite every code example with lines no longer than 60 characters. "
                    "Use shorter expressions and line breaks; preserve valid syntax and structure."
                )
            else:
                feedback = (
                    f"\n\nYour previous answer was rejected: {reason}. "
                    "Return a corrected full answer that fixes every validation error while "
                    "preserving the required structure and exact number of items."
                )
    raise RuntimeError("Gemini could not produce a valid answer")


def outline_prompt(topic: dict) -> str:
    return f"""{STYLE}

Plan the guide "{topic['title']}". Scope: {topic['scope']}
It must cover the whole topic from zero to advanced in exactly 13 sections:
4 in phase 1 (Beginner), 4 in phase 2 (Intermediate), 5 in phase 3 (Advanced).
JSON schema (numbers are maximum characters):
{{"tagline": "60", "description": "170, one sentence on the journey",
 "key_terms": [5-6 rows of ["term, 20", "plain meaning, 60"]],
 "about": {{"prerequisites": ["1-3 items, 90"], "outcomes": ["3-4 items, 90"], "how_to": ["3-4 items, 90"]}},
 "phases": [{{"name": "Beginner|Intermediate|Advanced", "summary": "60", "milestone": "70",
   "sections": [{{"title": "46", "short": "28", "keywords": "40, comma separated", "hours": 20}}]}}]}}"""


def sections_prompt(topic: dict, spec: dict, phase_index: int) -> str:
    plan = [[s["title"] for s in p["sections"]] for p in spec["phases"]]
    wanted = spec["phases"][phase_index]["sections"]
    return f"""{STYLE}

Guide: "{topic['title']}". Full section plan by phase: {json.dumps(plan)}
Write the full page content for these sections only, in this order:
{json.dumps([{'title': s['title'], 'keywords': s['keywords']} for s in wanted])}

Each section fills exactly one dense portrait page of a revision handbook:
1100-1450 characters in total, counting code. Use 6-9 blocks in a logical order:
a definition (text), key points (bullets), a comparison or decision table, one code example
of 6-10 lines, a "callout" (label such as "Common Mistake" or "Best Practice"), and last a
"revise" block with 2-3 interview-style questions and short answers. Include numbers or rules
of thumb only when they are accurate. No filler, no repetition across sections.
Code: at most 16 lines, maximum 68 characters per line (never exceed 70),
runnable or clearly labelled pseudocode,
with lang "python", "sql", "bash", "yaml" or "text".
Block shapes (numbers are maximum characters):
{{"type":"text","text":"320"}} {{"type":"heading","text":"50"}}
{{"type":"bullets","items":[{{"label":"24","text":"130"}}]}}  (2-6 items)
{{"type":"table","columns":["60","60"],"rows":[["60","60"]]}}  (2-3 columns, 2-6 rows)
{{"type":"code","lang":"python","code":"..."}}
{{"type":"callout","label":"24","text":"180"}}
{{"type":"revise","items":[{{"q":"80","a":"140"}}]}}  (2-4 items)
Return {{"sections":[{{"blocks":[...]}}]}} with exactly {len(wanted)} entries."""


def extras_prompt(topic: dict) -> str:
    return f"""{STYLE}

Guide: "{topic['title']}". Scope: {topic['scope']}
Return (numbers are maximum characters):
{{"projects": [exactly 5, easiest first, {{"name":"38","level":"Beginner|Intermediate|Advanced",
   "build":"110","skills":"80"}}],
 "cheat_sheet": [exactly 5, {{"heading":"40","lang":"python|sql|bash|yaml|text",
   "code":"at most 6 lines, 70 characters per line"}}]}}"""


def review_prompt(topic: dict, sections: list) -> str:
    return f"""{STYLE}

You are now the technical reviewer for "{topic['title']}". Check every claim and code
example below. Fix anything wrong, outdated or invented. Keep the same structure,
block types and length limits; leave correct text unchanged.
{json.dumps({'sections': sections})}
Return the corrected {{"sections":[...]}} with exactly {len(sections)} entries."""


def generate_spec(topic: dict) -> dict:
    """Generate with durable phase checkpoints so interrupted runs can resume."""
    OUT.mkdir(parents=True, exist_ok=True)
    spec = None
    if CHECKPOINT.exists():
        try:
            checkpoint = read_json(CHECKPOINT)
            candidate = checkpoint.get("spec")
            if checkpoint.get("topic_slug") == topic["slug"] and isinstance(candidate, dict):
                check_outline(candidate)
                spec = candidate
                print(f"Resuming {topic['slug']} from saved generation checkpoint", file=sys.stderr)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"Ignoring invalid generation checkpoint: {exc}", file=sys.stderr)
    if spec is None:
        spec = ask(outline_prompt(topic), check_outline)
        spec.update(title=topic["title"], slug=topic["slug"], edition=str(datetime.now(IST).year))
        write_json(CHECKPOINT, {"topic_slug": topic["slug"], "spec": spec, "completed_phases": 0})

    for index, phase in enumerate(spec["phases"]):
        if all(isinstance(section.get("blocks"), list) for section in phase["sections"]):
            continue

        def check(result, phase=phase, index=index):
            items = result["sections"]
            need(len(items) == len(phase["sections"]), f"need {len(phase['sections'])} sections")
            for meta, item in zip(phase["sections"], items):
                check_blocks(item["blocks"], meta["title"])
                number = sum(render.SECTIONS_PER_PHASE[:index]) + 1
                header = render.section_header(index + 1, phase, number, meta, True)
                try:
                    render.flow(header, item["blocks"])
                except render.Overflow as exc:
                    raise ValueError(
                        f"{meta['title']} does not fit on one page, shorten it ({exc})"
                    ) from exc

        draft = ask(sections_prompt(topic, spec, index), check)
        try:
            reviewed = ask(review_prompt(topic, draft["sections"]), check)
        except RuntimeError as exc:
            print(
                f"Review pass failed; using validated draft for phase {index + 1}: {exc}",
                file=sys.stderr,
            )
            reviewed = draft
        for meta, item in zip(phase["sections"], reviewed["sections"]):
            meta["blocks"] = item["blocks"]
        write_json(CHECKPOINT, {
            "topic_slug": topic["slug"], "spec": spec, "completed_phases": index + 1
        })
        print(f"Checkpoint saved after phase {index + 1}/3", file=sys.stderr)

    def check_generated_extras(result):
        candidate = dict(spec)
        candidate.update(result)
        check_extras(candidate)

    # Validate extras even when resuming a checkpoint. If an earlier run
    # checkpointed a page that overflows, regenerate the extras instead of
    # failing repeatedly on the same persisted invalid content.
    try:
        check_extras(spec)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        prompt = extras_prompt(topic)
        if "does not fit on one page" in str(exc) or "page content does not fit" in str(exc):
            prompt += (
                "\n\nThe previous cheat sheet overflowed its single page. "
                "Use substantially shorter headings and code examples; "
                "keep each example to at most 4 short lines."
            )
        extras = ask(prompt, check_generated_extras)
        spec["projects"], spec["cheat_sheet"] = extras["projects"], extras["cheat_sheet"]
    validate(spec)
    CHECKPOINT.unlink(missing_ok=True)
    return spec


# ---------------------------------------------------------------- caption and files

def derive_keyword(topic: dict) -> str:
    if topic.get("keyword"):
        return topic["keyword"].upper().strip()
    slug = (topic.get("slug") or "").lower()
    if "agent" in slug:
        return "AGENT"
    if "data" in slug or "pipeline" in slug:
        return "DATA"
    if "rag" in slug or "vector" in slug:
        return "RAG"
    if "sql" in slug:
        return "SQL"
    if "mcp" in slug or "tool" in slug:
        return "TOOLS"
    if "llm" in slug or "genai" in slug:
        return "AI"
    return "ROADMAP"


def caption_for(spec: dict, topic: dict) -> str:
    keyword = derive_keyword(topic)
    sections = [s["short"] for p in spec["phases"] for s in p["sections"]]
    hours = sum(render.phase_hours(p) for p in spec["phases"])
    tags = [re.sub(r"[^A-Za-z0-9]", "", t) for t in topic.get("hashtags", [])]
    tags = [f"#{t}" for t in tags if t][:MAX_HASHTAGS]
    body = "\n".join(f"{i}. {name}" for i, name in enumerate(sections, 1))
    caption = (f"💬 Comment '{keyword}' below and I'll send you the complete 20-page {spec['title']} PDF study guide right to your DMs!\n\n"
               f"{spec['title']} ({spec['edition']})\n\n"
               f"Practical {spec['title']} guide for data engineers, analytics engineers and AI engineers.\n"
               f"{spec['description']}\n\n"
               f"Inside: 13 topics, 5 projects, about {hours} study hours\n\n{body}\n\n"
               f"📥 Comment '{keyword}' to get the free PDF sent to your direct messages!\n"
               f"Save it for quick revision and follow {render.HANDLE} for daily Data & AI guides.\n\n{' '.join(tags)}")
    need(len(caption) <= 2200, "caption exceeds Instagram's 2,200 character limit")
    return caption


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    """Atomically replace JSON files so cancelled runners cannot truncate them."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temp_name = handle.name
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


def next_topic() -> dict:
    topics = read_json(TOPICS)["topics"]
    index = read_json(HISTORY)["next_topic_index"]
    if index >= len(topics):
        raise RuntimeError("All topics are posted. Add new ones to the end of topics.json.")
    return topics[index]


def mark_posted() -> None:
    """Idempotently record a release; reruns must never advance history twice."""
    meta = read_json(OUT / "post.json")
    history = read_json(HISTORY)
    posted = history.setdefault("posted", [])
    if any(item.get("tag") == meta["tag"] for item in posted):
        print(f"History already contains {meta['tag']}; no change.")
        return
    posted.append({"date": meta["date"], "slug": meta["slug"], "tag": meta["tag"]})
    topics = read_json(TOPICS)["topics"]
    topic_index = next(
        (i for i, item in enumerate(topics) if item["slug"] == meta["slug"]),
        history.get("next_topic_index", 0),
    )
    history["next_topic_index"] = max(history.get("next_topic_index", 0), topic_index + 1)
    write_json(HISTORY, history)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, help="render this spec instead of calling Gemini")
    parser.add_argument("--mark-posted", action="store_true")
    args = parser.parse_args()
    if args.mark_posted:
        mark_posted()
        return 0

    if args.spec:
        spec = read_json(args.spec)
        topic = next((t for t in read_json(TOPICS)["topics"] if t["slug"] == spec["slug"]), spec)
    else:
        topic = next_topic()
        spec = generate_spec(topic)
    validate(spec)

    today = datetime.now(IST).strftime("%Y-%m-%d")
    tag = f"guide-{today}-{spec['slug']}"
    pages = render.render(spec, OUT / "pages")
    pdf_path = render.save_pdf(pages, OUT / f"{tag}.pdf")
    caption = caption_for(spec, topic)
    write_json(OUT / "spec.json", spec)
    (OUT / "caption.txt").write_text(caption, encoding="utf-8")
    write_json(OUT / "post.json", {
        "date": today, "slug": spec["slug"], "tag": tag,
        "title": spec["title"], "pages": [str(p.relative_to(ROOT)) for p in pages],
        "pdf": str(pdf_path.relative_to(ROOT))})
    print(f"Rendered {len(pages)} pages and {pdf_path.name} for '{spec['title']}' into {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
