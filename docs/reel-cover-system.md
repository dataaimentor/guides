# AI-directed Reel covers

The Reel generator now asks the configured text model (Groq first, then Gemini fallback through `generate.call_gemini`) for a structured cover direction before rendering. The prompt in `prompts/reel_cover_director.md` contains the design rules and the six supplied reference frames' visual analysis: Purple Night Set A and Teal/Coral/Cream Set B. The model returns a hook, accent word, tag, support line, up to two chips, one of eight archetypes and one of five palettes.

The renderer remains the existing HTML/CSS + Playwright + FFmpeg pipeline. It uses the existing `assets/logo.png` as a circular image badge and keeps the teaching scenes, narration, code and CTA unchanged. The AI chooses layout direction; it does not generate a raster image.

## Archetypes

`centered_hero`, `editorial_left`, `giant_number`, `roadmap_timeline`, `chat_question`, `follow_cta`, `versus_split`, `face_poster`.

## Palette keys

`purple_night`, `teal_coral`, `electric`, `sunset`, `mono_pop`.

## Variety and manual overrides

`cover_history.json` records successful renders. The variety guard avoids archetypes and palettes used in the recent history whenever an unused option exists. There is a mathematical limit in the supplied brief: with exactly five palettes, it is impossible to guarantee a never-repeated palette across every rolling five-post window forever. Archetype + palette pairs remain varied; archetypes have eight choices.

Optional GitHub Actions repository variables:
- `REEL_COVER_ARCHETYPE`: `auto` or one of the eight archetype keys.
- `REEL_COVER_PALETTE`: `auto` or one of the five palette keys.
- `REEL_COVER_SAFE_ZONE`: `true` to show the 3:4 safe-area guide in the rendered preview, otherwise `false`.

Overrides are optional; defaults are `auto`. Cover history is committed with the successful run. No new publishing switch is introduced.

## Output

The existing export remains `output/reel.mp4` and `output/reel_cover.jpg` so downstream release and Zapier integrations keep their expected paths. The current cover renderer is deterministic HTML/CSS/SVG and uses the existing local logo; it does not ask an image model to invent a new logo or portrait.

## Adding an archetype or palette

1. Add its key and validation in `src/reel_cover_director.py`.
2. Add the design rules and output constraints in `prompts/reel_cover_director.md`.
3. Add a matching `.cover--<key>` layout in `src/reel_template.html`.
4. Add a regression test in `tests/test_pipeline.py`.
5. Run `python -m unittest discover -s tests -v`.
