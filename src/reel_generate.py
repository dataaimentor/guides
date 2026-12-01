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

    concept_scene = {
        "type": "concept_cards",
        "pose": "point",
        "headline": h1,
        "accent_headline": h2,
        "narration": f"Want to really understand {title}? Don't just memorize the definition. There are three important engineering concepts you need to understand, especially when working on real-world projects. Let's break them down.",
        "subtitle": "START WITH THESE 3",
        "footer": "DATA AI MENTOR · ARCHITECTURE",
        "cards": [
            {"symbol": "⚡", "title": p1.upper()[:24], "detail": f"Typed interfaces, clean schemas & async {p1}"},
            {"symbol": "🧠", "title": f"{p2.upper()} & {p3.upper()}"[:24], "detail": f"Ground AI outputs with {p2} and {p3}"},
            {"symbol": "🛡️", "title": p4.upper()[:24], "detail": f"Automated evals & guardrails for {p4}"},
        ],
    }

    pipeline_scene = {
        "type": "pipeline_flow",
        "pose": "explain",
        "headline": "HOW IT",
        "accent_headline": "ACTUALLY WORKS",
        "narration": f"So, how does this actually work in a real project? First, we start with {p1}. Then we bring in {p2}, use {p3} to process the workflow, and finally validate everything with {p4}. Each component has a role, and together they make the entire system work.",
        "subtitle": "FOLLOW THE DATA FLOW",
        "footer": "RELIABLE BY DESIGN",
        "steps": [
            {"step": "📥", "title": p1.upper()[:22], "detail": "Validate inputs with strict Pydantic schemas"},
            {"step": "🔍", "title": p2.upper()[:22], "detail": "Ingest, clean & index fresh domain context"},
            {"step": "🤖", "title": p3.upper()[:22], "detail": "Execute tool calls & grounded generation"},
            {"step": "🚀", "title": p4.upper()[:22], "detail": "Score latency, cost & accuracy before ship"},
        ],
    }

    comparison_scene = {
        "type": "comparison_table",
        "pose": "point",
        "headline": "DEMO VS",
        "accent_headline": "REAL WORLD",
        "narration": "Here's something many developers underestimate. Building a demo that works is one thing. Building a system that works reliably under real-world conditions is completely different. So, what actually changes when we move from a prototype to production?",
        "subtitle": "WHAT CHANGES IN PRODUCTION?",
        "footer": "ENGINEERING BEST PRACTICES",
        "col_feature": "LAYER",
        "col_old": "❌ DEMO",
        "col_new": "✅ PRODUCTION",
        "rows": [
            {"feature": "INPUTS", "old_val": "❌ RAW STRINGS", "new_val": "✅ TYPED SCHEMAS"},
            {"feature": "CONTEXT", "old_val": "❌ PROMPT STUFF", "new_val": "✅ HYBRID RAG"},
            {"feature": "TESTING", "old_val": "❌ VIBES ONLY", "new_val": "✅ CI EVALS"},
            {"feature": "COST / LAG", "old_val": "❌ UNBOUNDED", "new_val": "✅ CACHED + FAST"},
        ],
    }

    myth_scene = {
        "type": "myth_vs_fact",
        "pose": "explain",
        "headline": "THINK YOU KNOW",
        "accent_headline": "THIS ALREADY?",
        "narration": f"Let's clear up a common misconception about {title}. Many people think getting good results is all about writing better prompts. But what happens behind the scenes matters just as much. Things like {p2} and {p4} can make the difference between a quick demo and a reliable solution.",
        "subtitle": "LET'S CLEAR THIS UP",
        "footer": "PRODUCTION LESSONS",
        "myth": f"\"We only need a bigger prompt for {p1}.\"",
        "myth_detail": "❌ Breaks silently on edge cases, hallucinates & burns API budget.",
        "fact": f"\"Typed {p1} + grounded {p2} + automated {p4}.\"",
        "fact_detail": "✅ Deterministic schemas, traceable sources & measurable accuracy.",
    }

    stat_scene = {
        "type": "stat_spotlight",
        "pose": "point",
        "headline": "WHAT REALLY",
        "accent_headline": "MATTERS",
        "narration": "But how do you know whether your implementation is actually good? Don't just look at whether it works. Measure its performance, accuracy, latency, and cost. Because a system that works in a demo isn't automatically ready for production.",
        "subtitle": "MEASURE WHAT MATTERS",
        "footer": "DATA AI MENTOR · METRICS",
        "stats": [
            {"emoji": "⚡", "value": "4.2x", "label": "Faster Responses"},
            {"emoji": "🎯", "value": "99.1%", "label": "Schema Accuracy"},
            {"emoji": "💰", "value": "-68%", "label": "Token Cost Saved"},
            {"emoji": "🛡️", "value": "0", "label": "Silent Failures"},
        ],
        "insight": f"Master {p1} & {p4} to ship confident AI systems.",
    }

    code_scene = {
        "type": "code_terminal",
        "pose": "explain",
        "headline": "LET'S BUILD",
        "accent_headline": "THIS IN PYTHON",
        "narration": "Let's bring this into Python. Instead of blindly trusting what an AI model returns, we can define structured outputs, validate the response, and check whether the required information is actually present. This makes our applications much more predictable and easier to maintain.",
        "subtitle": "SEE THE CODE IN ACTION",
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
    }

    cta_scene = {
        "type": "cta_card",
        "pose": "celebrate",
        "headline": "WANT THE COMPLETE",
        "accent_headline": "LEARNING GUIDE?",
        "narration": f"Want to learn this topic step by step? I've put together a complete 20-page PDF guide covering the fundamentals, practical concepts, real-world applications, and interview preparation. Just comment {keyword} below, and I'll send the guide straight to your DMs. Follow Data AI Mentor for more practical Data and AI content!",
        "subtitle": "GET YOUR FREE PDF GUIDE",
        "footer": "DATA AI MENTOR · @DATAAIMENTOR",
        "cta_title": f'💬 Comment "{keyword}" Below',
        "cta_sub": "I will automatically DM you this exact 20-page PDF guide!",
        "cta_button": f'COMMENT "{keyword}" ->',
        "takeaways": [
            f"💬 Comment '{keyword}' on this Reel right now",
            "📥 Get ONLY this 20-page PDF sent to your DMs",
            "🔖 Save this reel & follow @dataaimentor",
        ],
    }

    archetypes = [
        [concept_scene, pipeline_scene, comparison_scene, code_scene, cta_scene],
        [myth_scene, stat_scene, comparison_scene, code_scene, cta_scene],
        [stat_scene, pipeline_scene, myth_scene, concept_scene, cta_scene],
        [comparison_scene, concept_scene, code_scene, stat_scene, cta_scene],
    ]
    beats = archetypes[topic_index % len(archetypes)]

    badges = (
        f"🔥 DATA & AI • {keyword}",
        f"⚡ {keyword} • DEEP DIVE",
        f"🤖 AI SYSTEMS • {keyword}",
        f"🚀 BLUEPRINT • {keyword}",
    )

    return {
        "slug": slug,
        "title": title,
        "badge": badges[topic_index % len(badges)],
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
