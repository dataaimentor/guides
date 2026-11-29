"""100% Free Fast-Paced Character Explainer Reel Generator for instagram_handle_morning.

Generates an @itsflxkzy-inspired 7-beat UI-metaphor Reel starring the DataAIMentor
logo character at ~1.4x-1.5x energetic pacing, paired with the morning guide topic.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reel_render  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TOPICS = ROOT / "topics.json"
HISTORY = ROOT / "history.json"
OUT = ROOT / "output"


def build_character_reel_spec(topic: dict) -> dict:
    """Build a fast-paced 7-beat character explainer storyboard for any guide topic."""
    title = topic.get("title", "AI Data Engineering")
    slug = topic.get("slug", "ai-guide")
    scope = topic.get("scope", "Python, SQL, pipelines, RAG, and production AI systems")
    parts = [p.strip() for p in scope.split(",") if p.strip()]
    p1 = parts[0] if len(parts) > 0 else "Python & SQL"
    p2 = parts[1] if len(parts) > 1 else "Data Pipelines"
    p3 = parts[2] if len(parts) > 2 else "RAG & Agents"
    p4 = parts[3] if len(parts) > 3 else "Production Eval"

    beats = [
        {
            "bg": "cream_dots",
            "pose": "explain",
            "caption_tokens": [
                {"text": "Master", "pill": ""},
                {"text": title.split()[0], "pill": "indigo"},
                {"text": "Fast.", "pill": ""},
            ],
            "narration": f"Everyone asks what you actually need to master {title} right now.",
            "card_type": "chat_hook",
            "chat_title": "Data & AI Engineers",
            "messages": [
                {"from": "them", "text": f"Wait... where do I even start with {title}?"},
                {"from": "me", "text": "Skip the 40-hour fluff. Here is the exact 4-layer stack."},
            ],
        },
        {
            "bg": "brand_indigo",
            "pose": "point",
            "caption_tokens": [
                {"text": "The", "pill": ""},
                {"text": "4 Core", "pill": "white"},
                {"text": "Layers", "pill": ""},
            ],
            "narration": f"Instead of random tutorials, production engineers focus on four connected layers.",
            "card_type": "brand_splash",
            "kicker": "DATA AI MENTOR • ROADMAP",
            "splash_title": title,
            "splash_sub": f"{p1} → {p2} → {p3} → {p4}",
        },
        {
            "bg": "cream_dots",
            "pose": "point",
            "caption_tokens": [
                {"text": "Inside", "pill": ""},
                {"text": "The Stack", "pill": "orange"},
            ],
            "narration": f"First, lock down {p1} and {p2} so your data is clean, typed, and reproducible.",
            "card_type": "browser_card",
            "url": f"dataaimentor.ai/{slug}",
            "card_title": f"{title}: Core Blueprint",
            "items": [
                f"01 · {p1.title()} & Clean Contracts",
                f"02 · {p2.title()} & Lakehouse Sync",
                f"03 · {p3.title()} & {p4.title()}",
            ],
        },
        {
            "bg": "cream_dots",
            "pose": "explain",
            "caption_tokens": [
                {"text": "Real", "pill": ""},
                {"text": "Production", "pill": "indigo"},
                {"text": "Code", "pill": ""},
            ],
            "narration": "Then wire it cleanly in Python with schema validation and zero brittle glue code.",
            "card_type": "code_card",
            "filename": f"{slug.replace('-', '_')[:16]}.py",
            "status": "200 OK · TYPED",
            "code": [
                f"# {title[:32]}",
                "from pydantic import BaseModel",
                "",
                "class PipelineSpec(BaseModel):",
                "    source: str",
                "    verified: bool = True",
                "",
                "def ship(spec: PipelineSpec):",
                "    return {'status': 'LIVE', 'ok': spec.verified}",
            ],
        },
        {
            "bg": "cream_dots",
            "pose": "celebrate",
            "caption_tokens": [
                {"text": "Save", "pill": ""},
                {"text": "6 Months", "pill": "orange"},
                {"text": "Free.", "pill": "white"},
            ],
            "narration": "We packed the entire 20-page architecture, code, and checklist into one free morning guide.",
            "card_type": "receipt_card",
            "receipt_title": "Morning Guide",
            "receipt_tag": "20 Pages",
            "rows": [
                {"label": "Architecture Diagrams", "value": "Included"},
                {"label": "Production Code Patterns", "value": "Included"},
                {"label": "Interview & Project Checklist", "value": "Included"},
            ],
            "total_label": "Course Value",
            "total_val": "$299.00",
            "payoff_label": "Your Cost Today",
            "payoff_val": "$0.00",
        },
        {
            "bg": "dark_slate",
            "pose": "wave",
            "caption_tokens": [
                {"text": "Grab", "pill": ""},
                {"text": "The Guide", "pill": "orange"},
            ],
            "narration": "Follow Data A.I. Mentor and swipe through today's full 20-page guide!",
            "card_type": "lockscreen_cta",
            "notif_title": "DataAIMentor • now",
            "notif_body": f"Follow @dataaimentor & save '{title}'!",
        },
    ]

    return {
        "slug": slug,
        "title": title,
        "beats": beats,
    }


def next_topic() -> dict:
    topics = json.loads(TOPICS.read_text(encoding="utf-8"))["topics"]
    index = json.loads(HISTORY.read_text(encoding="utf-8"))["next_topic_index"]
    if index >= len(topics):
        index = 0
    return topics[index]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-tts", action="store_true", help="skip edge-tts and use procedural timing")
    args = parser.parse_args()

    topic = next_topic()
    spec = build_character_reel_spec(topic)
    mp4, cover, info = reel_render.render_reel(spec, OUT, use_tts=not args.no_tts)
    (OUT / "reel_spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered {info['duration_sec']}s Character Reel ({info['frames']} frames) into {mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
