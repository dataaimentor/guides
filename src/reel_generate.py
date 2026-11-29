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
    """Build a fast-paced 7-beat character explainer storyboard modeled on @itsflxkzy."""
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
            "hud_left": "// 01 - HOOK",
            "hud_right": "STACK 0/4",
            "pose": "point",
            "caption_tokens": [
                {"text": "Master", "pill": ""},
                {"text": title.split()[0], "serif": True},
                {"text": "Fast.", "pill": "orange"},
            ],
            "narration": f"Stop wasting months on random tutorials. Here is the real blueprint for {title}.",
            "card_type": "split_flap",
            "flap_label": "ROADMAP FLIPBOARD · LIVE",
            "flaps": [
                {"left": "RANDOM TUTORIALS", "right": "SKIP"},
                {"left": p1.upper()[:18], "right": "LAYER 1"},
                {"left": p2.upper()[:18], "right": "LAYER 2"},
                {"left": f"{p3.upper()[:18]}", "right": "LIVE"},
            ],
        },
        {
            "bg": "dark_slate",
            "hud_left": "// 02 - QUESTION",
            "hud_right": "PART 1/4",
            "pose": "explain",
            "caption_tokens": [
                {"text": "Where", "pill": ""},
                {"text": "do you", "pill": ""},
                {"text": "start?", "serif": True},
            ],
            "narration": f"Everyone asks where to actually start with {title} in production.",
            "card_type": "chat_hook",
            "chat_title": "Data & AI Engineers",
            "messages": [
                {"from": "them", "text": f"Wait... what actually matters in {title}?"},
                {"from": "me", "text": "Only 4 core layers. Let me show you."},
            ],
        },
        {
            "bg": "brand_indigo",
            "hud_left": "// 03 - SYSTEM",
            "hud_right": "4 LAYERS",
            "pose": "point",
            "caption_tokens": [
                {"text": "The", "pill": ""},
                {"text": "4 Core", "pill": "white"},
                {"text": "Layers", "serif": True},
            ],
            "narration": "Production teams connect four clean layers instead of brittle scripts.",
            "card_type": "brand_splash",
            "kicker": "DATA AI MENTOR • BLUEPRINT",
            "splash_title": title,
            "splash_sub": f"{p1} → {p2} → {p3} → {p4}",
        },
        {
            "bg": "cream_dots",
            "hud_left": "// 04 - STACK",
            "hud_right": "PART 2/4",
            "pose": "point",
            "caption_tokens": [
                {"text": "Inside", "pill": ""},
                {"text": "the", "pill": ""},
                {"text": "Architecture", "serif": True},
            ],
            "narration": f"First lock down {p1} and {p2} with typed data contracts and clean schemas.",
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
            "bg": "dark_slate",
            "hud_left": "// 05 - CODE",
            "hud_right": "200 OK",
            "pose": "explain",
            "caption_tokens": [
                {"text": "Real", "pill": ""},
                {"text": "Typed", "serif": True},
                {"text": "Python", "pill": "indigo"},
            ],
            "narration": "Then ship it in Python with strict validation and zero manual glue code.",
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
            "hud_left": "// 06 - VALUE",
            "hud_right": "COST $0",
            "pose": "celebrate",
            "caption_tokens": [
                {"text": "Full", "pill": ""},
                {"text": "20-Page", "serif": True},
                {"text": "Free.", "pill": "orange"},
            ],
            "narration": "We packed the entire 20-page architecture, code, and checklist into today's free guide.",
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
            "bg": "cream_dots",
            "hud_left": "// 07 - CTA",
            "hud_right": "COMMENT GUIDE",
            "pose": "wave",
            "caption_tokens": [
                {"text": "Comment", "pill": ""},
                {"text": "\"GUIDE\"", "pill": "orange"},
                {"text": "Below", "serif": True},
            ],
            "narration": "Follow Data A.I. Mentor and comment GUIDE below for the full 20-page roadmap!",
            "card_type": "comment_cta",
            "keyword": "GUIDE",
            "sheet_title": 'Comments · Comment "GUIDE"',
            "comments": [
                {"user": "dev.arjun", "text": "GUIDE 🔥"},
                {"user": "maya.ml", "text": "GUIDE please!"},
                {"user": "kai.data", "text": "GUIDE"},
            ],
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
