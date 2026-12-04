# Data AI Mentor — agentic reel studio (@dataaimentor)

Ten agents, all on open-weight models, run a never-ending course on Instagram:
one domain per month, two reels a day, each reel reviewed frame by frame before
it is published.

| Agent | Does |
|---|---|
| Curriculum Architect | Picks the month's domain and designs its full course (modules → topics); extends it with new seasons; adds new domains when all are taught |
| Topic Scout | Keeps the lesson backlog full — the loop never runs dry |
| Lesson Planner | Topic → subtopics → reel-sized lessons: concept, code walkthrough, real project, client scenario, complex problem, ad-hoc incident |
| Scriptwriter | Beat-by-beat script: what is said and what is shown |
| Hook Specialist | Six openings in different patterns, scored, deduplicated against recent hooks |
| Art Director | Writes the visual brief and the design spec (layout, palette, type, motion); variety enforced in code |
| Video Producer | Kokoro voice-over + Playwright frames + FFmpeg → 1080×1920 MP4 |
| Video QA | Container, layout (live DOM), black/frozen frames, logo match, OCR, loudness, Whisper transcript vs script, scene sync, vision-model review; sends failures back for revision |
| Publisher | Oldest approved reel → GitHub Release → existing Zapier zap → Instagram; keeps a copy in `archive/` |
| Supervisor | Pre-flight, hand-offs, revision routing, collection, health audit and alerts |

## Models (open-weight only)

`config/pipeline.json` is an allowlist; `agents/llm.py` refuses anything else.
Text: `openai/gpt-oss-120b`, `openai/gpt-oss-20b` on Groq, then DeepSeek V3 and
Llama 3.3 70B on GitHub Models. Vision QA: Llama 4 Maverick / Scout on GitHub
Models. Voice: Kokoro-82M (Apache-2.0) on CPU. Speech check: faster-whisper.

## Workflows

| Workflow | When | What |
|---|---|---|
| `produce.yml` | 02:10 IST nightly, or on demand | Plan → parallel reel jobs (one per lesson) → collect into the buffer |
| `publish.yml` | 2:30 PM and 7:30 PM IST | Publishes the next approved reel; starts production if the buffer is low |
| `curriculum.yml` | 1st of each month | New domain, course and lesson plan |
| `monitor.yml` | Every 6 h and after each run | Health audit; opens/closes one issue when red |
| `pipeline-recovery.yml` | After a failure | Bounded retries |
| `tests.yml` | Every push | Offline unit tests + a full render smoke test |

Production is decoupled from posting: reels are made ahead into a buffer
(`state/ready/`), so a slow or failed render never delays a post.

## Setup

1. Secrets: `GROQ_API_KEY`. Optional `GITHUB_MODELS_TOKEN` (a PAT with `models:read`);
   otherwise the workflow token is used for GitHub Models.
2. Variable `AUTO_PUBLISH=true` turns on scheduled posting (unchanged master switch).
3. Settings → Actions → Workflow permissions: read and write.
4. Run **Produce reels (agents)** once by hand to fill the buffer.
5. Dashboard: `docs/agents.html` on GitHub Pages. Add a fine-grained token with
   Actions read/write to start runs from the page.

## Creative direction

`prompts/*.md` hold the prompts (style bible, scriptwriter, hook, art director).
Edit them to change the channel's voice and look; no code changes needed.

## Local

    pip install -r requirements.txt && python -m playwright install chromium
    python -m unittest discover -s tests -t .
    AGENT_LLM=fake python -m agents.cli plan --count 1   # offline dry run

The previous Gemini + Edge TTS pipeline is in `legacy/` (not run).
