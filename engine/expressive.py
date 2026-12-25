"""Expressive delivery: an emotion and a pause for every spoken line (25 Dec 2026).

Same rules as the content platform (renderers/expressive.py).

Owner's rules for the reels: sound like him explaining, never robotic; each
line carries a mood (excited, curious, calm, surprised, serious); pauses vary
in length like a person thinking; emphasis and pace change with the mood.

The script agent's scenes can set ``emotion`` themselves; when a scene has
none (or an unknown one), :func:`tag` picks one from where the line sits and
what it says. :func:`plan_from_scenes` turns the scenes into the line plan the
cloned-voice worker reads: Chatterbox gets an expressiveness level per mood,
IndicF5 switches to the owner's reference clip for that mood when he has
recorded one (VOICE_REF_<MOOD>_B64), and every line gets its own pause.
"""
from __future__ import annotations

import hashlib
import re

EMOTIONS = ("excited", "curious", "calm", "surprised", "serious")
# Chatterbox "exaggeration" per mood (0.5 is its neutral); kept moderate so it
# never sounds like a cartoon.
EXAGGERATION = {"excited": 0.7, "surprised": 0.65, "curious": 0.5, "serious": 0.38, "calm": 0.3}
BASE_PAUSE = {"excited": 0.28, "surprised": 0.45, "curious": 0.42, "serious": 0.32, "calm": 0.22}

_SERIOUS = re.compile(r"\b(never|wrong|mistake|careful|trap|danger|breaks?|fails?|lose|leak|bug)\b", re.I)
_SURPRISE = re.compile(r"\d|\b(actually|turns out|real total|instead|returned|but)\b", re.I)
_CALM = re.compile(r"^(use|the fix|fix|write|keep|always|so|here'?s|think of|imagine|step)\b", re.I)


def tag(text: str, kind: str = "", index: int = 0, total: int = 1) -> str:
    t = str(text or "").strip()
    if index == 0:
        return "curious" if t.endswith("?") else "excited"
    if kind == "cta":
        return "excited"
    if kind == "stat":
        return "surprised"
    if t.endswith("?"):
        return "curious"
    if kind in ("code", "terminal") or _CALM.match(t):
        return "calm"
    if _SERIOUS.search(t):
        return "serious"
    if _SURPRISE.search(t):
        return "surprised"
    if index >= total - 1:
        return "excited"
    return "calm"


def _jitter(text: str) -> float:
    """-0.06..+0.06 s, the same every render, so pauses are uneven like speech."""
    h = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:4], 16)
    return (h / 0xFFFF - 0.5) * 0.12


def pause_after(text: str, emotion: str, next_kind: str = "") -> float:
    p = BASE_PAUSE.get(emotion, 0.3)
    t = str(text or "").rstrip()
    if t.endswith("?"):
        p += 0.2
    if t.endswith("..."):
        p += 0.15
    if next_kind == "stat":
        p += 0.2          # a beat before the reveal
    return round(max(0.12, min(0.9, p + _jitter(t))), 2)


# Kokoro can't act a mood, but its pace can follow it.
KOKORO_SPEED = {"excited": 1.08, "surprised": 1.0, "curious": 1.02, "serious": 0.97, "calm": 0.98}
_KIND = {"stat": "stat", "code": "code", "terminal": "code", "quiz": "question", "recap": "cta"}


def plan(scenes: list[dict]) -> list[dict]:
    """[{emotion, pause}] per scene; a scene's own "emotion" wins."""
    out, total = [], len(scenes)
    for i, sc in enumerate(scenes):
        text = str(sc.get("narration", "")).strip()
        kind = _KIND.get(sc.get("type", ""), sc.get("type", ""))
        own = sc.get("emotion")
        emo = own if own in EMOTIONS else tag(text, kind, i, total)
        nxt = scenes[i + 1].get("type", "") if i + 1 < total else ""
        out.append({"emotion": emo, "pause": pause_after(text, emo, nxt)})
    return out
