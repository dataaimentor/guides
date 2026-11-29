# Instagram Morning Guides (@dataaimentor)

Three times a week this repository writes a 20-page Data & AI guide with Gemini,
renders it as dense 1080x1350 JPEG revision-handbook pages, and publishes a GitHub Release that Zapier
posts to Instagram.

Schedule: Monday, Wednesday, Friday at 7:30 AM IST (GitHub may start a few minutes late).

## Pages

| Page | Content |
|---|---|
| 1 | Cover |
| 2 | Contents |
| 3 | About this guide and key terms |
| 4-16 | 13 topics with table, code, tip and quick-revision Q&A: Beginner (4), Intermediate (4), Advanced (5) |
| 17 | Project roadmap |
| 18 | Learning roadmap |
| 19 | Cheat sheet |
| 20 | Logo, save and follow (logo: `assets/logo.png`, also on the cover) |

## Setup

1. Upload all files, including the hidden `.github` folder, to the `main` branch. Keep the repository public.
2. Settings > Secrets and variables > Actions > **Secrets**: add `GEMINI_API_KEY`.
   Secrets are per repository, so the one in `instagram_handle` is not shared.
3. Settings > Actions > General > Workflow permissions: **Read and write**.
4. **Preview:** Actions > Instagram Morning Guide > Run workflow, publish **off**.
   Download the `guide-preview` artifact and read all 20 pages.
5. **Zap:** create a new 2-step Zap (leave the evening one as it is).
   - Trigger: GitHub > New Release, repository `instagram_handle_morning`
   - Action: Instagram for Business > Publish Photo(s), account `@dataaimentor`
   - Media: the release assets' download URLs. Caption: release body.
6. **Test:** run the workflow with publish **on**. This posts publicly.
   Check that Instagram shows 20 pages in order.
7. **Go live:** Settings > Secrets and variables > Actions > **Variables**: add
   `AUTO_PUBLISH` = `true`. Delete it to pause.

## The 20-page limit

Meta's publishing API documents a maximum of 20 carousel items
(https://developers.facebook.com/documentation/instagram-platform/content-publishing).
Whether Zapier's action passes all 20 is not confirmed, so check it in step 6.
If the Zap fails or posts only 10, the publishing step has to change.

## Topics

`topics.json` holds 24 topics (8 weeks). Add new ones at the end. `history.json`
tracks the next one and only advances after the release is created. Each published
release also saves its JSON spec in `posts/<tag>.json` and a combined 20-page PDF
in `archive/<tag>.pdf`.

## Local use

    pip install -r requirements.txt
    python src/generate.py --spec sample/ai-data-engineering.json
    python -m unittest discover -s tests

## Accuracy

Gemini drafts each phase, reviews it in a second pass, and code checks page fit,
lengths and Python syntax. None of this proves the content is correct. Review
previews regularly.

Optional: set `GEMINI_MODEL` (comma separated, tried in order).
Fonts: Poppins and JetBrains Mono, SIL Open Font License (see `fonts/`).
