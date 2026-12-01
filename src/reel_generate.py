"""100% Free Pure Data & AI Explainer Reel Generator for instagram_handle_morning.

Matches instagram-reels-engine's exact branding (minimal intro cover, topbar header,
rotating themes, big closing logo CTA) while featuring the animated DataAIMentor
logo character at fast ~1.35x-1.4x pacing.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reel_render  # noqa: E402
import reel_cover_director  # noqa: E402
import generate as guide_generator  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TOPICS = ROOT / "topics.json"
HISTORY = ROOT / "history.json"
OUT = ROOT / "output"
COVER_HISTORY = ROOT / "cover_history.json"
THEMES = ("royal_indigo", "terracotta_cream", "midnight_cyan", "emerald_paper", "signal_red", "sunset_gold")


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




def choose_theme(topic: dict, topic_index: int = 0) -> str:
    """Select a topic-aware palette while rotating variants to avoid repetitive feeds."""
    text = f"{topic.get('title', '')} {topic.get('scope', '')}".lower()
    variants = {
        "security": ("signal_red", "sunset_gold"),
        "advanced": ("midnight_cyan", "royal_indigo"),
        "ai": ("royal_indigo", "midnight_cyan"),
        "data": ("terracotta_cream", "sunset_gold"),
        "beginner": ("emerald_paper", "royal_indigo"),
    }
    if any(word in text for word in ("security", "cybersecurity", "privacy", "compliance", "threat", "incident", "zero trust")):
        family = variants["security"]
    elif any(word in text for word in ("production", "architecture", "optimization", "observability", "streaming", "advanced", "agentic")):
        family = variants["advanced"]
    elif any(word in text for word in ("llm", "rag", "agent", "generative ai", "genai", "foundation model")):
        family = variants["ai"]
    elif any(word in text for word in ("cloud", "database", "sql", "warehouse", "data engineering", "pipeline")):
        family = variants["data"]
    elif any(word in text for word in ("beginner", "fundamental", "basics", "introduction", "python", "data preparation")):
        family = variants["beginner"]
    else:
        return THEMES[topic_index % len(THEMES)]
    return family[topic_index % len(family)]


def _guide_source_notes(guide_spec: dict) -> str:
    """Extract concise facts and examples from the guide for the Reel scriptwriter."""
    notes = [
        f"Title: {guide_spec.get('title', '')}",
        f"Tagline: {guide_spec.get('tagline', '')}",
        f"Description: {guide_spec.get('description', '')}",
    ]
    for phase in guide_spec.get("phases", []):
        for section in phase.get("sections", []):
            notes.append(f"Section: {section.get('title', '')}")
            for block in section.get("blocks", [])[:4]:
                kind = block.get("type")
                if kind in ("text", "heading", "callout"):
                    notes.append(str(block.get("text", block.get("label", "")))[:260])
                elif kind == "bullets":
                    notes.extend(str(item.get("text", ""))[:180] for item in block.get("items", [])[:3])
                elif kind == "table":
                    notes.append(json.dumps(block, ensure_ascii=False)[:300])
                elif kind == "code":
                    notes.append("Example code: " + str(block.get("code", ""))[:280])
            if len("\n".join(notes)) > 5200:
                return "\n".join(notes)[:5200]
    return "\n".join(notes)[:5200]


def apply_narration_script(reel_spec: dict, guide_spec: dict | None) -> None:
    """Write a short, conversational teaching script grounded in the generated guide."""
    if not guide_spec:
        reel_spec["narration_mode"] = "built-in-fallback"
        return
    scene_briefs = []
    for beat in reel_spec.get("beats", []):
        visible = {k: v for k, v in beat.items() if k not in ("narration", "pose", "footer")}
        scene_briefs.append(visible)
    prompt = f"""You are the voiceover writer for Data AI Mentor, a practical engineering educator.
Write exactly {len(scene_briefs)} spoken narration segments for one Instagram Reel.
The viewer should feel a friendly senior engineer is explaining something at a whiteboard,
not reading a slide or reciting marketing copy. The primary audience is globally English-speaking
data and AI engineers, with a focus on viewers in the US and UK.
Use clear international English, default to US technical spelling, and avoid local slang,
country-specific salary claims, local currencies or assumptions about one country's job market.
The first spoken line must create specific curiosity immediately; keep examples useful worldwide.

SOURCE NOTES FROM THE GUIDE (treat these as the factual source):
{_guide_source_notes(guide_spec)}

THE VISUAL SCENES IN ORDER:
{json.dumps(scene_briefs, ensure_ascii=False)[:6200]}

RULES:
- Return exactly one JSON object: {{"narrations": ["...", "..."]}} with one string per scene.
- Aim for 20-34 spoken words per scene and 120-160 words total.
- Open with a specific curiosity hook in the first 1-2 seconds, not "Want to understand..." or "Here's something..."
- Explain WHY a concept matters, then make it concrete with a relatable engineering example.
- Do not read headlines, bullets, table cells, or code verbatim.
- For the code_terminal scene, explain the purpose of the code and what failure it prevents.
  Explain the important lines in plain English; never invent code that is not shown.
- Use natural contractions, short sentences, and conversational transitions. Avoid repeated
  openers such as "So", "Here's", "Before", or "Let's".
- The final scene must naturally invite the viewer to comment the exact keyword shown in the CTA.
- No fake statistics, claims, guarantees, or facts absent from the source notes.
- Make each scene add a new idea; do not repeat the same explanation in different words.
"""
    try:
        result = guide_generator.call_gemini(prompt, temperature=0.62)
        narrations = result.get("narrations")
        if not isinstance(narrations, list) or len(narrations) != len(scene_briefs):
            raise ValueError("scriptwriter returned the wrong number of narration segments")
        cleaned = [str(item).strip() for item in narrations]
        counts = [len(item.split()) for item in cleaned]
        if any(not item or count < 14 or count > 42 for item, count in zip(cleaned, counts)):
            raise ValueError(f"scriptwriter narration lengths are outside bounds: {counts}")
        for beat, narration in zip(reel_spec["beats"], cleaned):
            beat["narration"] = narration
        reel_spec["narration_mode"] = "guide-grounded-scriptwriter"
        print(f"Generated conversational narration: {sum(counts)} words across {len(counts)} scenes")
    except Exception as exc:
        reel_spec["narration_mode"] = "built-in-fallback"
        print(f"Conversational scriptwriter unavailable; using built-in narration: {type(exc).__name__}: {exc}", file=sys.stderr)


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
        "headline": "TRACK THESE",
        "accent_headline": "FOUR SIGNALS",
        "narration": "Before calling an AI system production-ready, track four things: input quality, response accuracy, latency, and cost. These signals help you spot problems early and understand where your system needs improvement.",
        "subtitle": "FOUR SIGNALS TO TRACK",
        "footer": "DATA AI MENTOR · METRICS",
        "stats": [
            {"emoji": "📥", "value": "01", "label": "Input Quality"},
            {"emoji": "🎯", "value": "02", "label": "Response Accuracy"},
            {"emoji": "⚡", "value": "03", "label": "Latency"},
            {"emoji": "💰", "value": "04", "label": "Cost"},
        ],
        "insight": "Track all four before calling an AI system production-ready.",
    }

    code_scene = {
        "type": "code_terminal",
        "pose": "explain",
        "headline": "LET'S BUILD",
        "accent_headline": "THIS IN PYTHON",
        "narration": "Here's a simple Python pattern for safer AI outputs. Define the fields your application expects, constrain values like confidence, and add a check before using the result. That way, incomplete or low-confidence responses don't quietly move downstream.",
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
        "narration": f"Want to go deeper and learn this properly? I've created a complete 20-page guide with practical explanations, real-world examples, and interview preparation. Comment the keyword below, and I'll send the PDF directly to your DMs. And follow Data AI Mentor for more hands-on Data and AI lessons!",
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
        "theme": choose_theme(topic, topic_index),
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
    parser.add_argument("--no-tts", action="store_true", help="skip Edge TTS and use procedural timing")
    args = parser.parse_args()

    idx, topic = next_topic()
    spec = build_character_reel_spec(topic, topic_index=idx)
    guide_path = OUT / "spec.json"
    guide_spec = json.loads(guide_path.read_text(encoding="utf-8")) if guide_path.exists() else None
    apply_narration_script(spec, guide_spec)
    cover_history = reel_cover_director.load_history(COVER_HISTORY)
    overrides = {
        "archetype": os.environ.get("REEL_COVER_ARCHETYPE", "auto").strip(),
        "palette": os.environ.get("REEL_COVER_PALETTE", "auto").strip(),
    }
    overrides = {k: v for k, v in overrides.items() if v and v != "auto"}
    cover_direction = reel_cover_director.generate_cover_direction(
        topic, spec, guide_generator.call_gemini, cover_history, overrides
    )
    cover_direction["showSafeZone"] = os.environ.get("REEL_COVER_SAFE_ZONE", "false").lower() in ("1", "true", "yes")
    spec["cover"] = cover_direction
    theme_map = {
        "purple_night": "royal_indigo", "teal_coral": "emerald_paper",
        "electric": "midnight_cyan", "sunset": "sunset_gold", "mono_pop": "signal_red",
    }
    spec["theme"] = theme_map[cover_direction["palette"]]
    mp4, cover, info = reel_render.render_reel(spec, OUT, use_tts=not args.no_tts)
    reel_cover_director.record_history(COVER_HISTORY, cover_direction, spec["slug"])
    (OUT / "reel_spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered {info['duration_sec']}s Data & AI Reel ({info['frames']} frames) into {mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
