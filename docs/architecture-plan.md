# Expanded agentic architecture plan

Status: proposal, 9 Dec 2026. Planning only: nothing in this file changes the pipeline. Each build step below would be its own pull request.

## Summary

Add five agents (Engagement Analyst, Design Agent, Research Agent, Copyright Guard, Flow Monitor), a shared memory, one bounded critique round and a token budget, in that order of value, but only after the current loop is unblocked. Today the QA agent rejects about 9 in 10 reels, mostly on false alarms, and that wastes the free quota every new agent would need.

- **First:** fix QA (4 of 42 reels approved; most rejections are a 29 px label against a 30 px limit, OCR misreading styled text, and a constant timing offset) and add the token budget gate.
- **Then:** Engagement Analyst on Windsor AI, scoped to the `dataaimentor` account. The data says the hook is the biggest lever: 77% to 98% of viewers skip in the first 3 seconds. The two reels from the new pipeline already have the best watch time, and one reached about 5 times the usual audience.
- **Design:** open-source only. SVG templates designed by hand in Penpot or Inkscape, filled and rendered headless by Inkscape and GIMP.
- **Shared memory:** text files in the repo plus a local embedding model; no API tokens, no new account.
- **Conversations:** one Scriptwriter and Editor round and a hook critic, tested A/B; about 3 times the tokens of the step, so it switches off when quota is low.
- **Biggest risks:** free quota, Windsor's free-plan limits (handled by using only the `dataaimentor` account and saving metrics daily), and copyright, which the guard handles by preventing copying, not just by crediting.

## Where the pipeline stands today

The ten-agent loop is well designed, but it is not yet producing: 2 reels have been posted since go-live on 4 Dec, the buffer is empty, and 41 of 74 lessons are parked (`state/health.json`, 9 Dec). New agents should go on top of a loop that runs, so the QA fix below comes before anything else in this plan.

Current loop: Curriculum Architect → Topic Scout → Lesson Planner → Scriptwriter → Hook Specialist → Art Director → Video Producer → Video QA → Publisher (GitHub Release → Zapier → Instagram), with the Supervisor auditing. Every agent appends to `out/events.jsonl`; state lives as JSON files committed to the repo (`state/`, `history.json`, `cover_history.json`).

### QA agent review: it rejects about 9 in 10 reels, mostly for reasons that are not real defects

Across the 42 QA decisions recorded in the repo's history (5 to 9 Dec), **4 reels were approved (10%)**. The failing checks:

| Check | Reels failed | What is really happening | Verdict |
| --- | --- | --- | --- |
| layout (font too small) | 30 of 42 | Almost all are the cover's "Lesson N · Topic" label rendered at 29 to 30 px against a 30 px minimum. The template shrinks text to fit and has no floor, so it lands a hair under the limit. A few are the "#01" badge at 19 px on replace scenes. | Real but trivial: a renderer bug, not a design flaw. |
| ocr_readability | 22 of 42 | Tesseract matches only 12% to 54% of words on stylised cover and flow scenes (threshold 55%). The layout probe already reads the exact text from the live page, so OCR mostly measures Tesseract's weakness with display fonts and gradients. | Mostly false alarms. |
| scene_sync | 18 of 42 | Every recorded drift is negative, between −0.81 s and −1.57 s. A one-direction offset points to a timing-reference error (the voice-track lead-in or Whisper's word timestamps), not to scenes that are actually out of sync. | Measurement bias. |
| vision_review | 0 (skipped 42 of 42) | The vision model never answered once (GitHub Models is broken), so the one check that judges what a viewer sees never ran. | Missing, not failing. |
| frozen_video, length | 1 each | Real defects. | Correct. |

So QA is strict where it should be lenient and silent where it matters. Recommended QA changes (small, before any new agent):

1. Give the template's shrink-to-fit a floor at `min_font_px`, and render the cover label at 32 px or more.
2. Make OCR advisory (log it, don't reject) on cover and flow scenes, or lower its threshold to about 0.35 there; keep it blocking only on plain text scenes.
3. Measure scene sync relative to the median drift of the reel, so a constant offset passes and only a scene that drifts from its neighbours fails.
4. Put a free vision model that actually answers first in the vision chain (Cloudflare Llama 4 Scout, or a free OpenRouter vision model), so the vision review runs.
5. Count failures by check in the Flow Monitor (below), so a check that rejects most reels is flagged within a day instead of after a week.

The agents' revision loop also spends text-model tokens on these false rejections: each rejected reel goes back to the Scriptwriter for up to 2 revisions, which is part of why the free quota runs out.

### What the first two weeks of data say

The first-3-seconds hook matters more than topic right now: across 32 reels posted 28 Nov to 8 Dec, 77% to 98% of viewers skipped within 3 seconds, and average watch time was 1 to 9 seconds, mostly under 3 (Windsor AI, `dataaimentor` account, pulled 9 Dec).

| Reel format | Posts | Views per post | 3-second skip rate | Avg watch time | Saves per post |
| --- | --- | --- | --- | --- | --- |
| New agent pipeline lessons (6 and 7 Dec) | 2 | 118 and 684 | 79% to 89% | 4.1 to 4.7 s | 6 |
| "Master X ⚡" explainers | 14 | 96 to 167 | 83% to 94% | 1.4 to 3.5 s (one at 8.7 s) | 2 |
| "Comment KEYWORD for the PDF" guides | 15 | 55 to 261 | 86% to 98% | 1.1 to 2.8 s | 1.5 |
| Carousels | 5 | 6 to 27 | n/a | n/a | under 1 |

Two things follow for the new agents. First, the two reels from the new pipeline are already the best by watch time, and "Batch is cheaper? Think again." (7 Dec) reached 599 accounts with 10 saves, about 5 times the usual reach, so getting the pipeline producing again is worth more than any new agent. Second, with about 100 views and 0 to 10 saves per reel, two weeks is too little data to rank topics with confidence; the Engagement Analyst should rank hooks and formats first and topics only as data builds up.

Reposts could not be read: Windsor returns them only for Instagram accounts connected through Facebook Login, and this account is connected with Instagram Login.

## Target architecture

The loop stays one nightly pipeline: the new agents slot into it, and three shared layers sit under every agent. Boxes marked ★ are new or changed.

```mermaid
flowchart LR
  IG["Instagram insights<br/>Windsor (dataaimentor) or Graph API, daily"] --> EA["★ Engagement Analyst<br/>scores hooks, formats, layouts, then topics"]
  EA --> CA["Curriculum Architect<br/>uses module scores"]
  CA --> TS["Topic Scout + Lesson Planner<br/>backlog ordered by scores"]
  TS --> RA["★ Research Agent<br/>fresh facts with source + licence"]
  RA --> CG["★ Copyright Guard<br/>approves sources, checks script overlap"]
  CG --> SW["★ Scriptwriter + Editor<br/>one critique round"]
  SW --> HK["★ Hooks + critic<br/>picked on hook scores"]
  HK --> AD["★ Art Director + Design Agent<br/>SVG templates, Inkscape + GIMP render"]
  AD --> VP["Video Producer<br/>voice, frames, MP4"]
  VP --> QA["Video QA<br/>fixed checks, vision review runs"]
  QA --> PB["Publisher<br/>caption with Sources credits"]
  PB -. "metrics 2 days later" .-> IG
  subgraph Shared["★ Used by every agent"]
    MEM["Shared memory: recall / remember"]
    TOK["Token budget gate in llm.py"]
    FM["Flow Monitor: one issue per problem, weekly digest"]
  end
```

Engagement data enters at the start and steers what gets made. The Research Agent and Copyright Guard sit before the Scriptwriter (the guard checks the finished script too), and the Publisher closes the loop by adding source credits and posting; each reel's metrics then feed the next ranking.

## The new agents

Five new agents, each a Python module in `agents/` registered in `agents/events.py`, like the existing ten. Most of their work is plain code; the language model is used only where judgment is needed, which keeps token use low.

| Agent | Runs | Reads | Writes | Free tool | LLM use |
| --- | --- | --- | --- | --- | --- |
| Engagement Analyst | Daily, before Produce | Per-reel metrics; `state/posted/` (which lesson, hook, layout each reel used) | `state/insights/topic_scores.json`, `hook_scores.json`, `design_scores.json` | Windsor AI (`dataaimentor` account only); Instagram Graph API as fallback | One short summary a week |
| Design Agent | Per reel, after Art Director | Visual brief, topic, design scores | Rendered scene assets from `assets/templates/` | In-repo renderer + FLUX; SVG templates filled and rendered with Inkscape and GIMP (open source, headless) | Small: picks a template and fills slots |
| Research Agent | Per lesson, before Scriptwriter | Lesson plan, research cache | `research/<lesson>.json`: facts, examples, each with URL, publisher, date, licence | Tavily or Exa free tier, plus keyless sources (arXiv, GitHub releases, Hacker News, official blogs' RSS) | Medium: query writing + summarising |
| Copyright Guard | Per lesson, after Research and after Scriptwriter | Research pack, script, caption | Approve or block; `credits` block for the caption | None (rules + text overlap) | Small: only for borderline cases |
| Flow Monitor | After every run + weekly | `out/events.jsonl`, QA reports, token ledger, health | One deduplicated GitHub issue; weekly digest; config change proposals | GitHub Actions + Issues | One weekly digest |

### Engagement Analyst

It turns two weeks of posting into a ranked list of what to make next. Per reel it pulls views, reach, likes, comments, saves, shares, reposts, average watch time and 3-second skip rate (all available for reels in the [Instagram media insights API](https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights/) and in Windsor's `instagram` connector). It joins them to what the pipeline knows about each reel: domain, module, topic, lesson type, hook pattern, layout, voice.

- **Score** per reel: (3 × saves + 3 × shares + 3 × reposts + 2 × comments + likes) ÷ reach, plus a watch-time term. Saves and shares weigh most because they signal value to the algorithm and to learners. Weights live in `config/pipeline.json` so they can be tuned.
- **Small samples:** with only a few reels per topic, raw averages mislead. Shrink each topic's score toward the channel average until it has 5 or more reels, and keep about 30% of slots for untested topics (explore versus exploit), so the channel does not lock onto its first lucky hit. At today's volume (about 100 views and 0 to 10 saves per reel), rank hook patterns and formats first, using skip rate and watch time, which every reel produces; rank topics once each has 5 or more reels.
- **Feeds:** Topic Scout and Lesson Planner order the backlog by topic score; Hook Specialist favours hook patterns that kept people past 3 seconds; Art Director and Design Agent favour layouts that scored well. Curriculum Architect reads module-level scores when it plans the next month.
- **Data source:** Windsor AI, scoped to the `dataaimentor` Instagram account only. One account fits Windsor's Forever Free plan, which after the 30-day trial allows 1 data source, 1 account and 30 days of history; Windsor lists its MCP under paid plans ([pricing](https://windsor.ai/documentation/reference/pricing/)). The agent keeps a swappable source, with the Instagram Graph API and a long-lived token as the free fallback. Because of the 30-day window, the agent saves each day's metrics into `state/insights/` so history builds up in the repo. Meta keeps media insights for 2 years and data can lag up to 48 hours, so a reel is scored only once it is 2 days old. Reposts need the account connected to Windsor through Facebook Login (linked to a Facebook Page); with the current Instagram Login connection they are not returned.

### Design Agent

It makes reels look less templated using only open-source tools, with no paid plan and no API quota. Templates are designed once, by hand; the agent fills and renders them automatically for each topic.

- **Templates are SVG files** in `assets/templates/` (cover styles, backgrounds, diagram frames, stickers), with named text slots such as `{title}` and `{lesson}`, and a font-size floor written into each slot so QA's minimum is met by design.
- **Designing templates (by hand, outside the run):** Penpot, self-hosted or on its free cloud, holds the template library and exports SVG; Inkscape is the desktop alternative. OpenPencil and OpenDesign can be used by hand for sketches, but they are interactive only, so they never run in the pipeline. A template goes live only after you approve it in a pull request.
- **In the nightly run (headless):** the Design Agent picks a template using the design scores, fills its slots with the lesson's text, and renders it with the Inkscape command line (SVG to 1080×1920 PNG). GIMP in batch mode (Script-Fu) handles raster steps such as grain, blur or compositing a FLUX illustration. Both install on the GitHub Actions Ubuntu runner with `apt`.
- **The LLM's job is small:** choose a template and write slot text within its character limits; it never draws.
- **Why not Canva or Figma:** Canva's Autofill API needs a paid plan ([autofill guide](https://www.canva.dev/docs/connect/autofill-guide/)), and Figma's free Starter plan allows about 20 file-read or image requests a month ([rate limits](https://developers.figma.com/docs/rest-api/rate-limits)). Open-source tools remove both limits.

### Research Agent

It gives lessons fresh examples: a new release, a real incident, a current benchmark. It runs once per lesson, writes 3 to 5 queries, and stores a research pack where every fact carries its URL, publisher, date and licence.

- **Search budget:** two reels a day is about 60 lessons a month. At 5 searches per lesson that is 300 searches, inside Tavily's 1,000 free credits a month; Exa's $10 monthly credit is the fallback ([free search APIs, Dec 2026](https://www.firecrawl.dev/blog/best-free-web-search-apis)). Keyless sources go first: arXiv, GitHub release notes, Hacker News, official engineering blogs over RSS.
- **Cache:** results are kept for 14 days by query, so a topic researched once is not searched again.
- **Text only:** it never downloads images or video from the web. Visuals come from the renderer and FLUX.

### Copyright Guard

It approves what the Research Agent brings, and it is mostly code, not a model.

1. **Source check:** official docs, standards bodies, government data, arXiv and permissively licensed repositories pass; known paywalled or all-rights-reserved media is used for facts only, never for wording.
2. **Overlap check:** compares the final script, on-screen text and code against every source. A run of 15 or more identical words, or a copied code block over 10 lines from a source without a permissive licence, blocks the reel and sends it back for rewording.
3. **Credits:** every source the script relied on goes into a `credits` list (title, publisher, URL). The Publisher adds a "Sources" block to the caption, within Instagram's 2,200-character caption limit, and links the full list from the GitHub Release.
4. **Borderline cases** (an unclear licence, a quoted statistic) go to a small model call; if still unclear, the reel uses the fact without the source's wording, or drops it.

Crediting a source does not make copying lawful, so the guard's main job is to prevent copying; credits are courtesy and traceability on top. This is a practical safeguard, not legal advice.

### Flow Monitor

It watches the whole loop and replaces today's habit of opening a new issue per failure (16 duplicates so far). After each run it computes, from `out/events.jsonl` and the QA reports: success rate per agent, rejection rate per QA check, tokens per agent and provider, runtime, buffer runway. It keeps one open issue per problem, updated in place. Once a week it writes a short digest (the one LLM call) and may propose a config change, such as "OCR rejected 60% of reels this week", as a pull request for you to approve, never applied by itself.

## Shared memory (agentic RAG)

Recommendation: a memory store that lives in the repo as text, with the search index rebuilt on the runner, using a small local embedding model. It costs no API tokens, needs no new account, and survives GitHub Actions' throwaway runners the same way the rest of `state/` does.

**How it is stored**

- `memory/*.jsonl`, one file per kind, committed like today's state files. Each record: id, kind, text (at most about 60 words), agent, lesson or topic, source URL if any, created date, expiry date, score.
- The index is built at the start of each run: SQLite's built-in FTS5 for keyword search, plus vectors from a local embedding model such as `BAAI/bge-small-en-v1.5` through `fastembed` (CPU, about 130 MB, cached between runs with `actions/cache`). Hybrid search: keyword and vector results merged.
- Text files keep memory reviewable in pull requests and easy to undo; a binary database committed every night would bloat the repo.

**What agents remember**

| Kind | Written by | Read by | Example |
| --- | --- | --- | --- |
| qa_lesson | Video QA, Flow Monitor | Scriptwriter, Art Director, Design Agent | "Flow nodes over 18 characters fail OCR on gradient backgrounds" |
| audience_insight | Engagement Analyst | Topic Scout, Hook Specialist, Scriptwriter | "Incident-story reels get 2x the saves of concept reels" |
| fact | Research Agent (after Copyright Guard approval) | Scriptwriter | A dated fact with its source and licence |
| taught | Publisher | Lesson Planner, Scriptwriter | One-line summary of every posted reel, so lessons don't repeat |
| style_rule | You, Flow Monitor | All creative agents | "Never open with a question twice in a row" |

**What makes it agentic:** agents get two functions, `recall(query, kinds, k=5)` and `remember(kind, text, …)`, and decide when to use them. A cheap default keeps cost down: each agent recalls once at the start, with its task as the query, and gets at most 5 records and about 600 tokens. Agents that need more (the Scriptwriter on a revision) may call `recall` again.

**Hygiene:** facts expire after 30 days, QA lessons after 60 unless reconfirmed; near-duplicates are merged on write; the Flow Monitor consolidates each kind weekly into fewer, sharper records. Without this, memory grows into noise and costs tokens on every call.

**Alternatives considered:** Cloudflare Vectorize with Workers AI embeddings works, but embeddings would draw on the same free daily allowance the text models need. Supabase pgvector is free but pauses inactive projects and adds a hosted dependency. Either is a reasonable upgrade later if memory passes tens of thousands of records.

## Agent conversations

Recommendation: use short, bounded critique rounds in two places, not open-ended debates. A debate between agents roughly triples the tokens of the step it covers, and the free quota is already the pipeline's bottleneck.

**Where a conversation pays for itself**

1. **Scriptwriter and Editor (new role, not a new agent):** the Editor reads the draft against a fixed rubric (one idea per reel, hook pays off in the first 5 seconds, every claim backed by the research pack, on-screen text within limits) and returns at most 5 numbered points. The Scriptwriter revises once. Catching a weak or over-long script here is far cheaper than catching it after a render and a QA rejection.
2. **Hook Specialist and Audience critic:** the Hook Specialist already writes six hooks and scores them itself. A second model scores them against `hook_scores.json` from the Engagement Analyst, so the winner is picked on evidence, not self-assessment.

**Where it does not pay:** Research and Copyright Guard should exchange structured verdicts (approve, reword, drop), not dialogue. Topic choice should come from data, not debate.

**Rules that keep it cheap**

- One round only: draft → critique → revision. A second round only if the critique flags a factual error.
- The critic uses a different, smaller model than the writer: a different model catches different mistakes, and a smaller one costs less.
- The critic sees the draft and rubric only, not the full prompt history.
- The token budget layer (next section) switches critique off when the day's allowance runs low; reels still ship without it.

**Cost estimate (assumption, to be measured):** a script call is about 3,000 tokens in and 1,500 out. Writer + critique + revision is about 3 calls, roughly 13,000 tokens per reel instead of 4,500. At 2 reels a day plus retries that is about 30,000 extra tokens a day, which fits within a 2 million token daily allowance but not within Groq's 200,000 per-model cap alone.

**Proving it works:** run it on half the reels for two weeks and let the Engagement Analyst compare saves, shares and watch time between the halves. Keep it only if those numbers improve.

## Token budget layer

Recommendation: put one budget gate inside `agents/llm.py`, the single place every model call already passes through. Today nothing counts tokens: the pipeline learns it is out of quota only from a 429 error (for example Groq's 200,000 tokens per day cap on 9 Dec, with 199,011 already used), and then retries burn more.

**What it does**

1. **Ledger:** records each call's `usage` (tokens in and out) by provider, model, agent and lesson into `state/token_ledger.json`, reset at each provider's daily reset time.
2. **Daily allowance per provider:** set in `config/pipeline.json` at about 80% of the provider's free cap, so a burst never hits the hard wall. A provider at its allowance is skipped for the day, without calling it.
3. **Budget per reel and per agent:** for example 25,000 tokens a reel, split across agents (Scriptwriter 8,000, Hook Specialist 4,000, critique 6,000, Research 4,000, others 3,000). An agent that hits its limit returns its best result so far instead of retrying.
4. **Priorities when the day runs low:** first finish reels already in progress, then start new ones. Optional steps switch off in this order: critique round, Research Agent (the lesson ships without fresh examples), weekly digests. QA's deterministic checks never need tokens.
5. **Reserve:** keep 15% of the day for revisions of reels already rendered, so a nearly finished reel is never lost for want of tokens.

**Ways to use fewer tokens**

- **Fix false QA rejections first:** each false rejection costs a full revision (Scriptwriter, Hook Specialist, Art Director again) plus a re-render. At a 90% rejection rate, this is likely the largest single waste.
- **Cap retries:** at most 2 attempts per lesson per day, then park it until the next day instead of re-queuing at once.
- **Shorter prompts:** send each agent only what it needs: memory recall at most 600 tokens, the style bible summarised once and cached.
- **Match model to task:** small models for classifying, scoring and critique; the large model only for scripts.
- **Cache:** identical prompts (same lesson, same step) reuse the stored answer within 24 hours.

The Flow Monitor reports tokens per approved reel each week; that number, not raw usage, shows whether the system is getting more efficient.

## Build order

Each step is one pull request, and the next starts only when the gate before it is met. The loop is unblocked first, and a basic Flow Monitor and the token budget come at the start, because every later agent spends tokens and needs watching.

1. **Unblock the loop.** QA fixes (font floor, OCR advisory on styled scenes, relative scene sync, a vision model that answers); token ledger and budget gate in `llm.py`; retry cap; one issue per problem instead of duplicates.
   - Gate: 7 days in a row with both daily posts filled from the buffer, and QA approving at least half of first renders.
2. **Engagement Analyst.** Daily scores for hooks, formats and layouts, then topics; Topic Scout and Hook Specialist read them.
   - Gate: scores file updated daily for a week, and backlog order visibly follows it.
3. **Shared memory.** `recall` and `remember`, starting with the `taught`, `qa_lesson` and `audience_insight` kinds.
   - Gate: no repeated lesson in 2 weeks; QA lessons recalled by the Scriptwriter.
4. **Editor critique round,** on half the reels as an A/B test.
   - Gate: after 2 weeks, keep it only if saves, shares or watch time improved and tokens per reel stayed within budget.
5. **Research Agent and Copyright Guard, shipped together.** Research never runs without the guard; credits appear in the caption.
   - Gate: every published fact has a credited source; zero overlap blocks overridden.
6. **Design Agent and template library.** Start with 5 to 10 SVG templates designed in Penpot or Inkscape and approved by you; the agent fills and renders them with Inkscape and GIMP.
   - Gate: QA approval rate does not drop; layout scores improve.
7. **Full Flow Monitor.** Weekly digest and config proposals as pull requests for you to approve.

## Risks, connections and assumptions

### Serious risks

| Risk | Where | Why it matters | Mitigation |
| --- | --- | --- | --- |
| Free quota runs out | All LLM agents, critique round | More agents and dialogue multiply token use; the pipeline already stalls on quota | Budget gate, optional steps switch off first, fix false QA rejections |
| Windsor free plan limits | Engagement Analyst | After the 30-day trial: 1 data source, 1 account, 30 days of history; MCP listed under paid plans | Scoped to `dataaimentor` only; daily metrics saved to the repo; Instagram Graph API as fallback |
| Copyright | Research Agent, captions | Copying wording or code from a source is infringement even with credit | Copyright Guard overlap check, text only, no web images, credits in caption |
| Template quality | Design Agent | Automatically filled templates can look repetitive or overflow their slots | Variety rules already in config, font-size floors in each slot, QA checks every render, new templates via PR |
| Search quota | Research Agent | Free tiers change often (Brave dropped its free plan for new users in Feb 2026) | Keyless sources first, 14-day cache, two providers |
| Memory turns into noise | Shared memory | Stale or duplicate memories cost tokens and mislead agents | Expiry dates, merge on write, weekly consolidation, 600-token recall cap |
| Thin data | Engagement Analyst | About 100 views a reel; early rankings are mostly chance | Shrinkage, 30% exploration, rank hooks before topics |

### What needs connecting or deciding

- [ ] **Windsor AI:** connected. The pipeline uses only the `dataaimentor` Instagram account. For reposts, reconnect it through Facebook Login. For the pipeline to call Windsor from GitHub Actions, add a Windsor API key as a repo secret, if the plan includes API access.
- [ ] **Instagram Graph API fallback:** a long-lived token for `dataaimentor`, as a repo secret.
- [ ] **Search:** a free Tavily key (and optionally Exa) as repo secrets.
- [ ] **Design templates:** pick Penpot (self-hosted or free cloud) or Inkscape for designing templates; needed from step 6. No account or key is needed in the pipeline itself.

### Assumptions

- Reels keep to 2 a day, about 60 lessons a month.
- Token figures for scripts (about 3,000 in, 1,500 out) are estimates; the ledger will measure them.
- Whether Windsor's free plan includes API access is not stated on its pricing page; treat it as unconfirmed.
- OpenPencil and OpenDesign are treated as interactive-only tools (no headless or command-line rendering); not verified against their documentation.
- QA figures come from the 42 decisions in the repo's history, 5 to 9 Dec; engagement figures from Windsor, 28 Nov to 8 Dec.

### Sources

- [Instagram media insights API](https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights/)
- [Windsor.ai pricing and plans](https://windsor.ai/documentation/reference/pricing/)
- [Canva Connect autofill guide](https://www.canva.dev/docs/connect/autofill-guide/)
- [Figma REST API rate limits](https://developers.figma.com/docs/rest-api/rate-limits)
- [The best free web search APIs for AI agents, Dec 2026](https://www.firecrawl.dev/blog/best-free-web-search-apis)
- Repository: `state/agents/video_qa.json` history and `state/health.json`
