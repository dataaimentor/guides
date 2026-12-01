# Instagram Daily Guides & Reels (@dataaimentor)

This repository generates a 20-page Data & AI study guide and a short explainer Reel with Gemini and local Kokoro TTS. When publishing is enabled, it creates a GitHub Release that triggers the existing Zapier publishing flow.

## Global posting schedule

Three posts are scheduled every day:

| UTC cron | India (IST) | UK winter (GMT) | US Eastern winter (EST) | Audience window |
|---|---:|---:|---:|---|
| 00 09 * * * | 2:30 PM | 9:00 AM | 4:00 AM | UK morning |
| 00 14 * * * | 7:30 PM | 2:00 PM | 9:00 AM | US morning + UK afternoon |
| 30 17 * * * | 11:00 PM | 5:30 PM | 12:30 PM | US midday + UK evening |

The workflow uses fixed UTC cron times. UK and US local times move by one hour when daylight-saving time changes; the US and UK change clocks on different dates. Recheck the local-time table during March and October/November. This is a two-to-three-week test schedule, not a claim that these are universally optimal times.

Scheduled publishing remains gated by the existing repository variable `AUTO_PUBLISH=true`. Manual preview and publish behavior is unchanged.

## Audience strategy

See [Global audience growth plan](docs/GLOBAL_AUDIENCE_GROWTH.md) for the editorial mix, Reel/caption guidance, measurement plan and review cadence. Use [the weekly analytics template](analytics/instagram_weekly_metrics_template.csv) to record Instagram Insights.

## Existing pipeline

- 20-page guide rendered as 1080x1350 JPEG pages and a PDF.
- Short vertical explainer Reel with guide-grounded narration.
- Kokoro-ONNX is the primary local voice; Microsoft Edge TTS is emergency fallback only.
- A GitHub Release is created only when publishing is enabled. The existing Zapier Release trigger and Instagram publishing action remain unchanged.
- Preview runs create artifacts only and do not create a Release or publish to Instagram.

## Setup

1. Keep the repository public and ensure Actions has read/write workflow permissions.
2. Add `GEMINI_API_KEY` and, if used, `GROQ_API_KEY` as Actions secrets.
3. Preview from Actions with `publish=false`; inspect the guide and Reel artifacts.
4. Keep the existing Zapier GitHub Release trigger connected to this repository and the existing Instagram publishing action.
5. Test a manual publish only when you intend to post publicly.
6. Set repository variable `AUTO_PUBLISH=true` to enable scheduled publishing. Delete or set it to another value to pause.

## Topics and history

`topics.json` holds the topic queue. `history.json` tracks the next topic and advances only after the release is created. Each published release saves its JSON spec in `posts/<tag>.json` and a PDF in `archive/<tag>.pdf`.

## Local use

    pip install -r requirements.txt
    python src/generate.py --spec sample/ai-data-engineering.json
    python -m unittest discover -s tests

## Accuracy

The generator drafts and reviews guide content and checks code, lengths and layout. These checks do not guarantee factual accuracy; review previews regularly.
