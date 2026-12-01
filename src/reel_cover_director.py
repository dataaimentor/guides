"""AI-directed cover art direction and deterministic five-post variety guard."""

from __future__ import annotations

import json
import re
from pathlib import Path

ARCHETYPES = (
    "centered_hero", "editorial_left", "giant_number", "roadmap_timeline",
    "chat_question", "follow_cta", "versus_split", "face_poster",
)
PALETTES = ("purple_night", "teal_coral", "electric", "sunset", "mono_pop")
HISTORY_LIMIT = 5

def _safe_text(value, limit=90):
    return re.sub(r"\\s+", " ", str(value or "")).strip()[:limit]

def build_cover_prompt(topic: dict, reel_spec: dict, recent: list[dict]) -> str:
    from pathlib import Path
    brief = Path(__file__).resolve().parent.parent / "prompts" / "reel_cover_director.md"
    design_rules = brief.read_text(encoding="utf-8")
    source = {
        "topic": topic.get("title", reel_spec.get("title", "[TOPIC]")),
        "scope": topic.get("scope", ""),
        "existing_hook_source": reel_spec.get("beats", [{}])[0].get("narration", ""),
        "existing_scene_types": [b.get("type", "") for b in reel_spec.get("beats", [])],
        "recent_cover_history": recent[-HISTORY_LIMIT:],
    }
    return design_rules + "\\n\\nCURRENT REEL INPUT (preserve its existing teaching content):\\n" + json.dumps(source, ensure_ascii=False)

def fallback_direction(topic: dict, reel_spec: dict) -> dict:
    title = _safe_text(reel_spec.get("title") or topic.get("title") or "[TOPIC]")
    words = title.split()
    hook = " ".join(words[:min(5, len(words))]) or "[YOUR HOOK]"
    return {
        "archetype": "centered_hero", "palette": "purple_night",
        "hook": hook, "accentWord": words[-1] if words else "[KEYWORD]",
        "tag": "DATA AI MENTOR", "supportLine": "Practical engineering, explained clearly.",
        "chips": [], "layoutNote": "Keep the character badge and hook inside the profile crop.",
    }

def validate_direction(direction: dict) -> dict:
    if not isinstance(direction, dict):
        raise ValueError("cover director must return a JSON object")
    archetype = direction.get("archetype")
    palette = direction.get("palette")
    if archetype not in ARCHETYPES:
        raise ValueError(f"unsupported cover archetype: {archetype!r}")
    if palette not in PALETTES:
        raise ValueError(f"unsupported cover palette: {palette!r}")
    hook = _safe_text(direction.get("hook"), 80)
    if not hook or len(hook.split()) > 6:
        raise ValueError("cover hook must contain 1-6 words")
    accent = _safe_text(direction.get("accentWord"), 30)
    if not accent or accent.lower() not in hook.lower():
        raise ValueError("accentWord must appear in the hook")
    chips = direction.get("chips", [])
    if not isinstance(chips, list):
        chips = []
    return {
        "archetype": archetype, "palette": palette, "hook": hook,
        "accentWord": accent, "tag": _safe_text(direction.get("tag"), 32) or "DATA AI MENTOR",
        "supportLine": _safe_text(direction.get("supportLine"), 90),
        "chips": [_safe_text(x, 16) for x in chips[:2] if _safe_text(x, 16)],
        "layoutNote": _safe_text(direction.get("layoutNote"), 140),
    }

def enforce_variety(direction: dict, history: list[dict], overrides: dict | None = None) -> dict:
    """Avoid either archetype or palette from the previous five posts unless manually overridden."""
    result = dict(direction)
    overrides = overrides or {}
    recent = history[-HISTORY_LIMIT:]
    used_arch = {x.get("archetype") for x in recent}
    used_pal = {x.get("palette") for x in recent}
    if overrides.get("archetype") in ARCHETYPES:
        result["archetype"] = overrides["archetype"]
    elif result.get("archetype") in used_arch:
        start = ARCHETYPES.index(result["archetype"]) if result.get("archetype") in ARCHETYPES else 0
        result["archetype"] = next((ARCHETYPES[(start+i) % len(ARCHETYPES)] for i in range(1, len(ARCHETYPES)+1) if ARCHETYPES[(start+i) % len(ARCHETYPES)] not in used_arch), ARCHETYPES[start])
    if overrides.get("palette") in PALETTES:
        result["palette"] = overrides["palette"]
    elif result.get("palette") in used_pal:
        start = PALETTES.index(result["palette"]) if result.get("palette") in PALETTES else 0
        result["palette"] = next((PALETTES[(start+i) % len(PALETTES)] for i in range(1, len(PALETTES)+1) if PALETTES[(start+i) % len(PALETTES)] not in used_pal), PALETTES[start])
    return result

def generate_cover_direction(topic: dict, reel_spec: dict, model_call, history: list[dict], overrides: dict | None = None) -> dict:
    prompt = build_cover_prompt(topic, reel_spec, history)
    try:
        generated = validate_direction(model_call(prompt, temperature=0.55))
    except Exception as exc:
        print(f"Cover director fallback: {type(exc).__name__}: {exc}")
        generated = fallback_direction(topic, reel_spec)
    return enforce_variety(generated, history, overrides)

def load_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (ValueError, OSError):
        return []

def record_history(path: Path, direction: dict, slug: str) -> None:
    history = load_history(path)
    history.append({"slug": slug, "archetype": direction["archetype"], "palette": direction["palette"]})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history[-50:], indent=2) + "\\n", encoding="utf-8")
