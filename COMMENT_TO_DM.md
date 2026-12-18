# Comment-to-DM + follow gate (guides lesson Reels)

Guides has **no poller and sends no DMs**. Comment-to-DM delivery for lesson
Reels is handled by the **dataaimentor-content-platform** repo, behind its
follow gate. This file is the integration contract; lesson format/pipeline
are unchanged.

## What guides guarantees (every lesson path)

- Caption line 1 is exactly one keyword ask:
  `📘 Comment KEYWORD and I'll DM you the free N-page <exact catalog title> PDF.`
  (`agents/lead_magnet.py`: `caption_cta` / `with_caption_cta`; keyword+title
  pairs stay in sync with content-platform `config/lead_magnets.json`.)
- Produce path: `agents/pipeline.py` applies `with_caption_cta` when packaging
  `caption.txt` (`produce.yml`).
- Publish path: `agents/publisher.py` `ensure_caption_cta(dest, item)` rewrites
  the downloaded `caption.txt` **before** creating the GitHub Release that
  Zapier posts to Instagram (`publish.yml`, 14:30/19:30 IST), so buffered
  reels produced before the CTA existed still publish with it. Idempotent.
- PDFs live under `docs/`, served at https://dataaimentor.github.io/guides/.

## What content-platform does (follow gate, default on)

`comment_to_pdf.yml` runs its poller every 15 minutes over recent
@dataaimentor posts (lesson Reels included; resolution: per-Reel registry ->
`dataaimentor.github.io/guides/reel-<keyword>.pdf` pattern -> generic
catalog). With `FOLLOW_GATE=true` (default):

1. Keyword comment -> one private reply, "Send me the access" quick reply,
   **no PDF link** (state `pending_access`).
2. Tap -> opens Meta's 24-hour messaging window + User Profile consent ->
   `is_user_follow_business` check.
3. Following -> PDF DM. Not following -> follow prompt (Visit Profile /
   I'm following ✅), re-checked on every tap until they follow.
4. Profile field unavailable -> ask once, then deliver on the tap
   (`fallback_used` logged); nobody is stranded.

`FOLLOW_GATE=false` in content-platform is the only direct-PDF path; the
hosted webhook there routes through the same gate state machine. Nothing in
this repo can bypass the gate: there is no DM-sending code here
(`send_private_reply` / `send_message` do not exist in guides).
