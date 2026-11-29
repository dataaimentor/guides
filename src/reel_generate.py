"""100% Free Pure Data & AI Explainer Reel Generator for instagram_handle_morning.

Matches instagram-reels-engine's exact branding (minimal intro cover, topbar header,
rotating themes, big closing logo CTA) while featuring the animated DataAIMentor
logo character at fast ~1.35x-1.4x pacing.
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
THEMES = ("royal_indigo", "terracotta_cream", "midnight_cyan", "emerald_paper")


def derive_keyword(topic: dict) -> str:
    """Derive a punchy, easy-to-type trigger keyword for comment automation."""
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


def build_character_reel_spec(topic: dict, topic_index: int = 0) -> dict:
    """Build a pure Data & AI 5-scene storyboard matching instagram-reels-engine."""
    title = topic.get("title", "AI Engineering Roadmap")
    slug = topic.get("slug", "ai-engineering")
    keyword = derive_keyword(topic)
    scope = topic.get("scope", "Python, APIs, LLM apps, RAG, agents, evaluation and deployment")
    parts = [p.strip() for p in scope.split(",") if p.strip()]
    p1 = parts[0] if len(parts) > 0 else "Python & APIs"
    p2 = parts[1] if len(parts) > 1 else "Data Pipelines"
    p3 = parts[2] if len(parts) > 2 else "RAG & Agents"
    p4 = parts[3] if len(parts) > 3 else "Evals & Serving"

    words = title.upper().split()
    h1 = " ".join(words[:2])[:22]
    h2 = (" ".join(words[2:4]) or "EXPLAINED.")[:22]

    beats = [
        {
            "type": "concept_cards",
            "pose": "point",
            "headline": h1,
            "accent_headline": h2,
            "narration": f"To master {title} in production, focus on three core engineering pillars.",
            "subtitle": "3 CORE ENGINEERING PILLARS",
            "footer": "DATA AI MENTOR · ARCHITECTURE",
            "cards": [
                {"symbol": "⚡", "title": p1.upper()[:24], "detail": f"Typed interfaces, clean schemas, and async {p1}"},
                {"symbol": "🔍", "title": f"{p2.upper()} & {p3.upper()}"[:24], "detail": f"Ground LLM outputs with reliable {p2} and {p3}"},
                {"symbol": "🛡️", "title": p4.upper()[:24], "detail": f"Automated regression gates and production {p4}"},
            ],
        },
        {
            "type": "pipeline_flow",
            "pose": "explain",
            "headline": "PRODUCTION",
            "accent_headline": "SYSTEM FLOW.",
            "narration": f"Requests flow through {p1}, grounded {p2}, {p3}, and automated {p4} checks.",
            "subtitle": "END-TO-END DATA & AI PIPELINE",
            "footer": "RELIABLE BY DESIGN",
            "steps": [
                {"step": "01", "title": p1.upper()[:22], "detail": "Validate inputs with strict Pydantic schemas"},
                {"step": "02", "title": p2.upper()[:22], "detail": "Ingest, clean, and index fresh domain context"},
                {"step": "03", "title": p3.upper()[:22], "detail": "Execute tool calls and grounded generation"},
                {"step": "04", "title": p4.upper()[:22], "detail": "Score latency, cost, and accuracy before ship"},
            ],
        },
        {
            "type": "comparison_table",
            "pose": "point",
            "headline": "PROTOTYPE VS",
            "accent_headline": "PRODUCTION.",
            "narration": "Here is what separates fragile weekend demos from reliable enterprise AI systems.",
            "subtitle": "DEMO VS PRODUCTION STACK",
            "footer": "ENGINEERING BEST PRACTICES",
            "col_feature": "LAYER",
            "col_old": "DEMO",
            "col_new": "PRODUCTION",
            "rows": [
                {"feature": "INPUTS", "old_val": "✗ RAW STRINGS", "new_val": "✓ TYPED SCHEMAS"},
                {"feature": "CONTEXT", "old_val": "✗ PROMPT STUFF", "new_val": "✓ HYBRID RAG"},
                {"feature": "TESTING", "old_val": "✗ VIBES ONLY", "new_val": "✓ CI EVALS"},
                {"feature": "COST / LAG", "old_val": "✗ UNBOUNDED", "new_val": "✓ CACHED + FAST"},
            ],
        },
        {
            "type": "code_terminal",
            "pose": "explain",
            "headline": "CLEAN PYTHON.",
            "accent_headline": "REAL PATTERNS.",
            "narration": "In Python, typed models and clear tool boundaries keep your AI pipeline predictable.",
            "subtitle": "PRODUCTION PYTHON PATTERN",
            "footer": "TYPED DATA & AI INTERFACES",
            "filename": f"{slug.replace('-', '_')[:16]}.py",
            "lang": "python",
            "status": "200 OK · SCHEMA VERIFIED",
            "code": [
                f"# {title[:34]}",
                "from pydantic import BaseModel, Field",
                "",
                "class AgentOutput(BaseModel):",
                "    answer: str",
                "    confidence: float = Field(ge=0.0, le=1.0)",
                "    sources: list[str]",
                "",
                "def verify(res: AgentOutput) -> bool:",
                "    return res.confidence >= 0.85 and len(res.sources) > 0",
            ],
        },
        {
            "type": "cta_card",
            "pose": "celebrate",
            "headline": "GET THE 20-PAGE PDF",
            "accent_headline": f"COMMENT '{keyword}'.",
            "narration": f"Want the complete 20-page guide? Comment {keyword} below and I will direct message you the full study guide PDF right now! Follow Data A.I. Mentor for more.",
            "subtitle": "INSTANT DIRECT MESSAGE AUTOMATION",
            "footer": "DATA AI MENTOR · @DATAAIMENTOR",
            "cta_title": f'Comment "{keyword}" Below',
            "cta_sub": "I will automatically DM you the complete 20-page guide PDF!",
            "cta_button": f'COMMENT "{keyword}" ->',
            "takeaways": [
                f"Comment '{keyword}' on this Reel right now",
                "Get the 20-page PDF guide sent straight to your DMs",
                "Save this reel and follow @dataaimentor",
            ],
        },
    ]

    return {
        "slug": slug,
        "title": title,
        "badge": "DATA & AI • ROADMAP",
        "theme": THEMES[topic_index % len(THEMES)],
        "beats": beats,
    }


def next_topic() -> tuple[int, dict]:
    topics = json.loads(TOPICS.read_text(encoding="utf-8"))["topics"]
    index = json.loads(HISTORY.read_text(encoding="utf-8"))["next_topic_index"]
    if index >= len(topics):
        index = 0
    return index, topics[index]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-tts", action="store_true", help="skip edge-tts and use procedural timing")
    args = parser.parse_args()

    idx, topic = next_topic()
    spec = build_character_reel_spec(topic, topic_index=idx)
    mp4, cover, info = reel_render.render_reel(spec, OUT, use_tts=not args.no_tts)
    (OUT / "reel_spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered {info['duration_sec']}s Data & AI Reel ({info['frames']} frames) into {mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
