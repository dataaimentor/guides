"""Offline tests: a fake Gemini replays the sample guide, so no API key is needed."""

import copy
import json
import inspect
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import generate  # noqa: E402
import reel_audio  # noqa: E402
import reel_cover_director  # noqa: E402
import reel_generate  # noqa: E402
import render  # noqa: E402

SAMPLE = json.loads((ROOT / "sample" / "ai-data-engineering.json").read_text(encoding="utf-8"))
TOPICS = json.loads((ROOT / "topics.json").read_text(encoding="utf-8"))["topics"]


class FakeGemini:
    def __init__(self, bad_first_answer=False):
        self.phase = 0
        self.calls = 0
        self.bad = bad_first_answer

    def __call__(self, prompt, temperature=0.4):
        self.calls += 1
        if self.bad:
            self.bad = False
            return {"tagline": ""}
        if "Plan the guide" in prompt:
            outline = copy.deepcopy({k: SAMPLE[k] for k in ("tagline", "description", "about", "key_terms", "phases")})
            for phase in outline["phases"]:
                for section in phase["sections"]:
                    del section["blocks"]
            return outline
        if '"projects": [exactly 5' in prompt:
            return copy.deepcopy({k: SAMPLE[k] for k in ("projects", "cheat_sheet")})
        phase = SAMPLE["phases"][self.phase]
        if "technical reviewer" in prompt:
            self.phase += 1
        return {"sections": [{"blocks": copy.deepcopy(s["blocks"])} for s in phase["sections"]]}


class PipelineTest(unittest.TestCase):
    def test_cover_director_prompt_contains_reference_style_bible_and_source_context(self):
        prompt = reel_cover_director.build_cover_prompt(
            {"title": "SQL for Data Engineers", "scope": "queries and pipelines"},
            {"title": "SQL for Data Engineers", "beats": [{"narration": "Stop learning SQL the wrong way.", "type": "concept_cards"}]},
            [{"archetype": "editorial_left", "palette": "teal_coral"}],
        )
        self.assertIn("Purple Night", prompt)
        self.assertIn("Teal Coral Cream", prompt)
        self.assertIn("SQL for Data Engineers", prompt)
        self.assertIn("recent_cover_history", prompt)

    def test_cover_director_validates_and_enforces_last_five_variety(self):
        direction = {
            "archetype": "centered_hero", "palette": "purple_night",
            "hook": "Stop learning SQL", "accentWord": "SQL",
            "tag": "REEL 01", "supportLine": "Learn with practical examples.",
            "chips": ["SQL", "DATA"], "layoutNote": "Keep logo in crop.",
        }
        validated = reel_cover_director.validate_direction(direction)
        history = [
            {"archetype": a, "palette": p}
            for a, p in [
                ("centered_hero", "purple_night"),
                ("editorial_left", "teal_coral"),
                ("giant_number", "electric"),
                ("roadmap_timeline", "sunset"),
                ("chat_question", "purple_night"),
            ]
        ]
        varied = reel_cover_director.enforce_variety(validated, history)
        self.assertNotIn(varied["archetype"], {x["archetype"] for x in history})
        self.assertNotIn(varied["palette"], {x["palette"] for x in history})
        self.assertEqual(len(varied["chips"]), 2)

    def test_cover_director_manual_override_and_history_round_trip(self):
        direction = reel_cover_director.fallback_direction(
            {"title": "SQL for Data Engineers"}, {"title": "SQL for Data Engineers"}
        )
        override = reel_cover_director.enforce_variety(
            direction, [], {"archetype": "versus_split", "palette": "mono_pop"}
        )
        self.assertEqual(override["archetype"], "versus_split")
        self.assertEqual(override["palette"], "mono_pop")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cover_history.json"
            reel_cover_director.record_history(path, override, "sql")
            self.assertEqual(reel_cover_director.load_history(path)[0]["slug"], "sql")

    def test_cover_template_exposes_all_requested_archetypes_and_palette_tokens(self):
        template = (ROOT / "src" / "reel_template.html").read_text(encoding="utf-8")
        for archetype in reel_cover_director.ARCHETYPES:
            self.assertIn("cover--" + archetype, template)
        for palette in reel_cover_director.PALETTES:
            self.assertIn('data-cover-palette="' + palette + '"', template)
        self.assertIn('../assets/logo.png', template)
        self.assertIn('cover-roadmap-row', template)
        self.assertIn('cover-versus-badge', template)

    def test_cover_director_rejects_long_hooks_and_invalid_accent(self):
        base = {"archetype": "face_poster", "palette": "electric", "hook": "one two three four five six seven", "accentWord": "seven"}
        with self.assertRaises(ValueError):
            reel_cover_director.validate_direction(base)
        base["hook"] = "Stop learning SQL"
        base["accentWord"] = "Python"
        with self.assertRaises(ValueError):
            reel_cover_director.validate_direction(base)

    def test_sample_renders_twenty_jpegs_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = render.render(SAMPLE, Path(tmp))
            self.assertEqual([p.name for p in paths], sorted(p.name for p in paths))
            self.assertEqual(len(paths), 20)
            for p in paths:
                with Image.open(p) as img:
                    self.assertEqual((img.format, img.size), ("JPEG", (1080, 1350)))
                self.assertLess(p.stat().st_size, 8_000_000)
            pdf = render.save_pdf(paths, Path(tmp) / "guide.pdf")
            raw = pdf.read_bytes()
            self.assertTrue(raw.startswith(b"%PDF-"))
            self.assertEqual(raw.count(b"/Type /Page\n") + raw.count(b"/Type /Page\r") + raw.count(b"/Type /Page "), 20)

    def test_generation_with_retry(self):
        fake = FakeGemini(bad_first_answer=True)
        with mock.patch.object(generate, "call_gemini", fake):
            spec = generate.generate_spec(TOPICS[0])
        generate.validate(spec)
        self.assertEqual(fake.calls, 9)  # 1 rejected + outline + 3 x (draft, review) + extras
        self.assertEqual(len(render.build_pages(spec)), 20)

    def test_json_response_parser_accepts_fences_and_wrapped_object(self):
        self.assertEqual(generate._parse_json_response('```json\n{"ok": true}\n```'), {"ok": True})
        self.assertEqual(generate._parse_json_response('Result:\n{"ok": true}\nDone.'), {"ok": True})

    def test_json_response_parser_rejects_empty_or_non_object(self):
        for raw in ("", "   ", "not json", "[1, 2]"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                generate._parse_json_response(raw)

    def test_openai_compat_skips_empty_content_and_uses_next_model(self):
        class Response:
            status = 200
            def __init__(self, body):
                self.body = body
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return self.body.encode()

        responses = [
            Response(json.dumps({"choices": [{"message": {"content": ""}, "finish_reason": "stop"}],
                                 "usage": {"completion_tokens": 0}})),
            Response(json.dumps({"choices": [{"message": {"content": '{"ok": true}'},
                                               "finish_reason": "stop"}]})),
        ]
        with mock.patch.object(generate.urllib.request, "urlopen", side_effect=responses), \
             mock.patch.object(generate.time, "sleep"):
            result = generate._call_openai_compat(
                "https://example.test/chat/completions", "token",
                ("model-empty", "model-good"), "prompt", 0.2)
        self.assertEqual(result, {"ok": True})

    def test_call_gemini_never_uses_retired_github_models_endpoint(self):
        class Response:
            status = 200
            headers = {"Content-Type": "application/json"}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return json.dumps({"candidates": [{
                    "content": {"parts": [{"text": '{"ok": true}'}]},
                    "finishReason": "STOP",
                }]}).encode()

        request_urls = []
        def fake_urlopen(request, timeout=0):
            request_urls.append(request.full_url)
            return Response()

        with mock.patch.dict("os.environ", {
            "GITHUB_TOKEN": "must-not-be-used",
            "GROQ_API_KEY": "",
            "GEMINI_API_KEY": "test-key",
        }), mock.patch.object(generate, "discover_models", return_value=["gemini-2.5-flash"]), \
             mock.patch.object(generate.urllib.request, "urlopen", side_effect=fake_urlopen):
            self.assertEqual(generate.call_gemini("prompt"), {"ok": True})
        self.assertEqual(len(request_urls), 1)
        self.assertTrue(request_urls[0].startswith(
            "https://generativelanguage.googleapis.com/"
        ))
        self.assertFalse(any("models.github.ai" in url for url in request_urls))

    def test_openai_compat_fails_fast_on_non_json_provider_response(self):
        class Response:
            status = 200
            headers = {"Content-Type": "text/plain"}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return b"OK"

        with mock.patch.object(generate.urllib.request, "urlopen", return_value=Response()) as request:
            with self.assertRaisesRegex(RuntimeError, "non-JSON HTTP 200"):
                generate._call_openai_compat(
                    "https://example.test/chat/completions",
                    "token", ("model-a", "model-b"), "prompt", 0.2,
                )
        self.assertEqual(request.call_count, 1)

    def test_discovery_uses_only_models_returned_by_google(self):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return json.dumps({"models": [
                    {"name": "models/gemini-2.0-flash",
                     "supportedGenerationMethods": ["generateContent"]},
                    {"name": "models/text-embedding-004",
                     "supportedGenerationMethods": ["generateContent"]},
                    {"name": "models/gemini-2.5-flash",
                     "supportedGenerationMethods": ["generateContent"]},
                ]}).encode()

        with mock.patch.object(generate, "MODELS", ["retired-model"]), \
             mock.patch.object(generate.urllib.request, "urlopen", return_value=Response()):
            self.assertEqual(
                generate.discover_models("test-key"),
                ["gemini-2.5-flash", "gemini-2.0-flash"],
            )

    def test_generation_resumes_completed_checkpoint_without_llm_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            checkpoint = tmp / "generation-checkpoint.json"
            spec = copy.deepcopy(SAMPLE)
            spec.update(title=TOPICS[0]["title"], slug=TOPICS[0]["slug"], edition="2026")
            checkpoint.write_text(json.dumps({
                "topic_slug": TOPICS[0]["slug"],
                "spec": spec,
                "completed_phases": 3,
            }))
            with mock.patch.object(generate, "OUT", tmp), \
                 mock.patch.object(generate, "CHECKPOINT", checkpoint), \
                 mock.patch.object(generate, "call_gemini", side_effect=AssertionError("LLM call not expected")):
                resumed = generate.generate_spec(TOPICS[0])
            self.assertEqual(resumed["slug"], TOPICS[0]["slug"])
            self.assertFalse(checkpoint.exists())

    def test_mark_posted_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            out = tmp / "output"
            out.mkdir()
            (out / "post.json").write_text(json.dumps({
                "date": "2026-12-01", "slug": TOPICS[0]["slug"],
                "tag": "guide-2026-12-01-idempotent",
            }))
            history = tmp / "history.json"
            history.write_text(json.dumps({"next_topic_index": 0, "posted": []}))
            with mock.patch.object(generate, "HISTORY", history), \
                 mock.patch.object(generate, "OUT", out):
                generate.mark_posted()
                generate.mark_posted()
            saved = json.loads(history.read_text())
            self.assertEqual(saved["next_topic_index"], 1)
            self.assertEqual(len(saved["posted"]), 1)

    def test_caption_limits(self):
        caption = generate.caption_for(SAMPLE, {"hashtags": ["a", "b", "c", "d", "e", "f", "g"]})
        self.assertEqual(caption.count("#"), 5)
        self.assertIn("Comment '", caption)
        self.assertIn("PDF study guide right to your DMs", caption)
        self.assertIn("Practical AI Data Engineering Roadmap guide for data engineers", caption)
        self.assertLessEqual(len(caption), 2200)

    def test_global_audience_generation_guidance(self):
        self.assertIn("across the US, UK and other English-speaking markets", generate.STYLE)
        self.assertIn("45% hands-on tutorials", generate.STYLE)
        self.assertIn("primary audience is globally English-speaking", inspect.getsource(reel_generate.apply_narration_script))

    def test_global_schedule_uses_three_utc_slots(self):
        workflow = (ROOT / ".github" / "workflows" / "instagram-morning.yml").read_text(encoding="utf-8")
        for cron in ('"0 9 * * *"', '"0 14 * * *"', '"30 17 * * *"'):
            self.assertIn(cron, workflow)

    def test_rejects_broken_python_and_long_pages(self):
        spec = copy.deepcopy(SAMPLE)
        blocks = spec["phases"][0]["sections"][1]["blocks"]
        next(b for b in blocks if b["type"] == "code")["code"] = "def broken(:"
        with self.assertRaises(ValueError):
            generate.validate(spec)
        spec = copy.deepcopy(SAMPLE)
        spec["phases"][0]["sections"][0]["blocks"] = [{"type": "text", "text": "word " * 900}]
        with self.assertRaisesRegex(render.Overflow, "section 1"):
            render.build_pages(spec)

    def test_mark_posted(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "history.json").write_text('{"next_topic_index": 0, "posted": []}')
            (tmp / "post.json").write_text('{"date": "d", "slug": "s", "tag": "t"}')
            with mock.patch.object(generate, "HISTORY", tmp / "history.json"), mock.patch.object(generate, "OUT", tmp):
                generate.mark_posted()
                self.assertEqual(generate.next_topic()["slug"], TOPICS[1]["slug"])

    def test_topics_have_unique_slugs_and_short_titles(self):
        slugs = [t["slug"] for t in TOPICS]
        self.assertEqual(len(slugs), len(set(slugs)))
        for t in TOPICS:
            spec = dict(SAMPLE, title=t["title"])
            render.cover(spec)

    def test_character_reel_spec_and_audio(self):
        spec = reel_generate.build_character_reel_spec(TOPICS[0], topic_index=0)
        self.assertEqual(len(spec["beats"]), 5)
        self.assertEqual(spec["beats"][-1]["type"], "cta_card")
        self.assertIn("Data AI Mentor", spec["beats"][-1]["narration"])
        self.assertIn("Comment", spec["beats"][-1]["narration"])
        self.assertIn("send the PDF directly to your DMs", spec["beats"][-1]["narration"])
        with tempfile.TemporaryDirectory() as tmp:
            wav, timings = reel_audio.build_audio_track(spec["beats"], Path(tmp), use_tts=False)
            self.assertTrue(wav.exists())
            self.assertEqual(len(timings), 5)



    def test_edge_tts_is_the_only_voice_engine_and_stays_consistent_per_reel(self):
        beats = [{"narration": "First explanation."}, {"narration": "Second explanation."}]
        with tempfile.TemporaryDirectory() as tmp:
            calls = []
            def fake_edge(text, path, voice):
                calls.append(voice)
                path.write_bytes(b"edge-audio")
                return 2.0
            with mock.patch.object(reel_audio, "_synthesize_edge", side_effect=fake_edge):
                durations = reel_audio._synthesize_reel_beats(beats, Path(tmp))
            self.assertEqual(durations, [2.0, 2.0])
            self.assertEqual(calls, [reel_audio.EDGE_VOICES[0]] * 2)
            self.assertTrue((Path(tmp) / "beat_0.wav").exists())
            self.assertTrue((Path(tmp) / "beat_1.wav").exists())
        source = inspect.getsource(reel_audio)
        self.assertNotIn("kokoro", source.lower())
        self.assertIn("Microsoft Edge TTS", source)

    def test_edge_voice_failover_switches_voice_for_the_whole_reel(self):
        beats = [{"narration": "First explanation."}, {"narration": "Second explanation."}]
        with tempfile.TemporaryDirectory() as tmp:
            calls = []
            def fake_edge(text, path, voice):
                calls.append(voice)
                if voice == reel_audio.EDGE_VOICES[0]:
                    raise RuntimeError("first voice unavailable")
                path.write_bytes(b"edge-audio")
                return 2.0
            with mock.patch.object(reel_audio, "_synthesize_edge", side_effect=fake_edge):
                durations = reel_audio._synthesize_reel_beats(beats, Path(tmp))
            self.assertEqual(durations, [2.0, 2.0])
            self.assertEqual(calls, [reel_audio.EDGE_VOICES[0], reel_audio.EDGE_VOICES[1], reel_audio.EDGE_VOICES[1]])

    def test_reel_theme_selection_tracks_topic_intensity(self):
        self.assertEqual(reel_generate.choose_theme({"title": "Cloud Security", "scope": "privacy and compliance"}), "signal_red")
        self.assertEqual(reel_generate.choose_theme({"title": "Cloud Security", "scope": "privacy and compliance"}, 1), "sunset_gold")
        self.assertEqual(reel_generate.choose_theme({"title": "Production Architecture", "scope": "advanced observability"}), "midnight_cyan")
        self.assertEqual(reel_generate.choose_theme({"title": "Production Architecture", "scope": "advanced observability"}, 1), "royal_indigo")
        self.assertEqual(reel_generate.choose_theme({"title": "RAG for LLM Apps", "scope": "vector search"}), "royal_indigo")
        self.assertEqual(reel_generate.choose_theme({"title": "SQL Data Warehouse", "scope": "cloud pipelines"}), "terracotta_cream")
        self.assertEqual(reel_generate.choose_theme({"title": "Python Fundamentals", "scope": "beginner basics"}), "emerald_paper")

    def test_reel_scriptwriter_uses_guide_grounded_conversation(self):
        spec = reel_generate.build_character_reel_spec(TOPICS[0], topic_index=0)
        narrations = [
            "Imagine a service receives an incomplete response. The application should catch that before the bad data reaches another system.",
            "Think of this stage as a checkpoint. Each component validates its input, performs one job, and passes a predictable result forward.",
            "A prototype may work once, but production traffic exposes missing fields, slow calls, and unreliable context. Those failures need explicit checks.",
            "The model can return text, but the application needs structured fields. This schema constrains confidence and requires sources before downstream code trusts the answer.",
            "The full guide includes practical examples and interview revision. Comment the keyword shown here and the matching PDF will be sent to your DMs.",
        ]
        source = {"title": "Example", "tagline": "Learn it", "description": "A practical guide", "phases": []}
        with mock.patch.object(reel_generate.guide_generator, "call_gemini", return_value={"narrations": narrations}):
            reel_generate.apply_narration_script(spec, source)
        self.assertEqual(spec["narration_mode"], "guide-grounded-scriptwriter")
        self.assertEqual([b["narration"] for b in spec["beats"]], narrations)

    def test_reel_scriptwriter_falls_back_without_guide_source(self):
        spec = reel_generate.build_character_reel_spec(TOPICS[0], topic_index=0)
        original = [b["narration"] for b in spec["beats"]]
        reel_generate.apply_narration_script(spec, None)
        self.assertEqual(spec["narration_mode"], "built-in-fallback")
        self.assertEqual([b["narration"] for b in spec["beats"]], original)


    def test_cheat_sheet_layout_is_validated_before_render(self):
        spec = copy.deepcopy(SAMPLE)
        spec["cheat_sheet"] = [
            {"heading": f"Topic {i}", "lang": "text",
             "code": "\n".join(["x" * 65 for _ in range(8)])}
            for i in range(5)
        ]
        with mock.patch.object(generate.render, "cheat_sheet",
                               side_effect=render.Overflow("page content does not fit; shorten it")):
            with self.assertRaisesRegex(ValueError, "cheat sheet does not fit on one page"):
                generate.check_extras(spec)

    def test_workflow_master_publish_switch_cannot_be_bypassed(self):
        workflow = (ROOT / ".github" / "workflows" / "instagram-morning.yml").read_text(encoding="utf-8")
        self.assertIn("vars.AUTO_PUBLISH == 'true'", workflow)
        self.assertIn("vars.AUTO_PUBLISH == 'true' && (github.event_name == 'schedule' || inputs.publish)", workflow)
        self.assertNotIn("PUBLISH: ${{ github.event_name == 'schedule' || inputs.publish }}", workflow)


    def test_pipeline_has_bounded_automatic_recovery_and_failure_diagnostics(self):
        workflow = (ROOT / ".github" / "workflows" / "pipeline-recovery.yml").read_text(encoding="utf-8")
        main = (ROOT / ".github" / "workflows" / "instagram-morning.yml").read_text(encoding="utf-8")
        self.assertIn("run_attempt < 3", workflow)
        self.assertIn("gh run rerun", workflow)
        self.assertIn("run_attempt >= 3", workflow)
        self.assertIn("failed-run-diagnostics", main)
        self.assertIn("Write failure summary", main)
        self.assertNotIn("continue-on-error: true", main)
        self.assertNotIn("|| true", main.split("Restore checkpoint from the previous interrupted run", 1)[1].split("Write and render the next guide", 1)[0])

    def test_release_artifact_validation_runs_before_release_creation(self):
        workflow = (ROOT / ".github" / "workflows" / "instagram-morning.yml").read_text(encoding="utf-8")
        validator = ROOT / "src" / "validate_outputs.py"
        self.assertTrue(validator.is_file())
        self.assertIn("python src/validate_outputs.py", workflow)
        self.assertLess(workflow.index("python src/validate_outputs.py"),
                        workflow.index("Create GitHub Release (triggers Zapier)"))


    def test_cheat_sheet_final_render_has_compact_fallback(self):
        spec = copy.deepcopy(SAMPLE)
        spec["cheat_sheet"] = [
            {"heading": f"Extended Topic {i}", "lang": "python",
             "code": "\\n".join([
                 "from very_long_module_name import " + ("LongSymbolName" * 3),
                 "def build_enterprise_grade_pipeline_component():",
                 "    return validate_every_input_and_every_output_before_shipping()",
                 "    # Detailed explanation that may not fit in compact layout",
                 "    return True",
             ])}
            for i in range(5)
        ]
        original_flow = render.flow
        calls = {"count": 0}
        def fail_first_then_delegate(header, blocks, sizes=range(27, 19, -1)):
            calls["count"] += 1
            if calls["count"] == 1:
                raise render.Overflow("synthetic page overflow")
            return original_flow(header, blocks, sizes=sizes)
        with mock.patch.object(render, "flow", side_effect=fail_first_then_delegate):
            page = render.cheat_sheet(spec)
        self.assertIsNotNone(page.img)
        self.assertEqual(calls["count"], 1)  # fallback draws fixed cards without calling flow again

    def test_all_pages_are_buildable_for_overdense_cheat_sheet(self):
        spec = copy.deepcopy(SAMPLE)
        spec["cheat_sheet"] = [
            {"heading": f"Topic {i}", "lang": "python",
             "code": "\\n".join(["x = " + ("very_long_identifier_" * 4) for _ in range(8)])}
            for i in range(5)
        ]
        pages = render.build_pages(spec)
        self.assertEqual(len(pages), 20)


if __name__ == "__main__":
    unittest.main()
