"""Offline tests for the agent pipeline. No network: the model chain is faked."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agents import curriculum as C
from agents import events, hook_specialist, llm, store, supervisor, topic_scout, video_qa
from engine import design as D
from engine import scenes as SC
from tests import fakes


class TempState(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [mock.patch.object(store, "STATE", self.tmp / "state"),
                        mock.patch.object(store, "CURRICULUM", self.tmp / "curriculum"),
                        mock.patch.object(store, "OUT", self.tmp / "out")]
        for p in self.patches:
            p.start()
        for d in ("ready", "posted", "claims", "agents"):
            (self.tmp / "state" / d).mkdir(parents=True)
        llm.set_fake(fakes.fake)

    def tearDown(self):
        llm.set_fake(None)
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp)


class DesignTests(unittest.TestCase):
    def test_every_palette_meets_contrast(self):
        for mood in ("dark", "light"):
            for hue in range(0, 360, 15):
                for off in (60, 150, 240):
                    pal = D.build_palette(hue, mood, off)
                    self.assertGreaterEqual(min(pal["checks"].values()), 4.5, (mood, hue, off, pal["checks"]))

    def test_variety_never_repeats_last_reel(self):
        recent = []
        for i in range(30):
            d = {"layout": "centered", "font_pair": "grotesk", "transition": "fade", "background": "grid",
                 "caption_style": "karaoke", "base_hue": 200}
            d, _ = D.enforce_variety(d, recent, f"s{i}")
            fp = D.fingerprint(d)
            if recent:
                for k in ("layout", "font_pair", "transition", "background", "hue_family"):
                    self.assertNotEqual(fp[k], recent[-1][k], k)
            self.assertNotIn(D.fingerprint_id(fp), {D.fingerprint_id(r) for r in recent})
            recent.append(fp)

    def test_batch_lanes_differ(self):
        lanes = D.allocate_lanes(4, [], "x")
        self.assertEqual(len({l["layout"] for l in lanes}), 4)
        self.assertEqual(len({l["font_pair"] for l in lanes}), 4)

    def test_all_fonts_exist(self):
        for name, rel in D.FONT_FILES.items():
            self.assertTrue((store.ROOT / "fonts" / rel).exists(), name)


class ContractTests(unittest.TestCase):
    def test_fixture_script_passes_and_long_text_fails(self):
        for i, s in enumerate(fakes.script()["scenes"]):
            SC.check_scene(s, f"s{i}")
        bad = {"type": "points", "narration": "one two three four", "content": {"headline": "x" * 60, "items": ["a", "b"]}}
        with self.assertRaises(ValueError):
            SC.check_scene(bad, "bad")

    def test_only_open_weight_models_configured(self):
        cfg = store.config()["models"]
        ids = [m["model"] for k in ("text", "vision") for m in cfg[k]]
        open_prefixes = ("openai/gpt-oss", "meta/llama", "deepseek/", "mistral-ai/", "microsoft/phi", "qwen/")
        for m in ids:
            self.assertTrue(m.startswith(open_prefixes), m)

    def test_model_chain_falls_through_transport_errors(self):
        calls = []

        def fake_call(provider, model, messages, temperature, json_mode):
            calls.append(model)
            if len(calls) < 3:
                raise llm.LLMError("down")
            return '{"ok": true}'
        with mock.patch.object(llm, "_call", fake_call):
            self.assertEqual(llm.ask_json("p"), {"ok": True})
        self.assertEqual(len(calls), 3)

    def test_wer(self):
        self.assertEqual(video_qa.wer("a b c".split(), "a b c".split()), 0)
        self.assertAlmostEqual(video_qa.wer("a b c d".split(), "a x c".split()), 0.5)


class LoopTests(TempState):
    def test_month_rotation(self):
        d1 = C.domain_for_month("2026-12")
        d2 = C.domain_for_month("2027-01")
        self.assertNotEqual(d1["slug"], d2["slug"])
        self.assertEqual(C.domain_for_month("2026-12")["slug"], d1["slug"])

    def test_backlog_is_never_empty(self):
        with mock.patch.object(store, "month_key", return_value="2026-12"):
            out = topic_scout.ensure_backlog(10)
            self.assertGreaterEqual(len(out["queue"]), 10)
            slug = out["domain"]["slug"]
            course = C.load_course(slug)
            # plan every topic and post every lesson: the scout must extend the course
            for t in C.ordered_topics(course):
                if not C.topic_path(slug, t["id"]).exists():
                    store.write_json(C.topic_path(slug, t["id"]), {"topic_id": t["id"], "subtopics": []})
            for l in C.lessons_of(slug):
                store.write_json(store.STATE / "posted" / f"{l['id']}.json", {"lesson_id": l["id"]})
            before = len(course["modules"])
            out = topic_scout.ensure_backlog(5)
            self.assertGreater(len(C.load_course(slug)["modules"]), before)
            self.assertGreaterEqual(len(out["queue"]), 5)

    def test_claims_hide_lessons_and_failures_park(self):
        with mock.patch.object(store, "month_key", return_value="2026-12"):
            q = topic_scout.ensure_backlog(5)["queue"]
            lid = q[0]["id"]
            C.claim(lid)
            self.assertEqual(C.stage_of(lid), "in_production")
            for _ in range(3):
                C.claim(lid)
                C.release_claim(lid, failed=True)
            self.assertEqual(C.stage_of(lid), "parked")

    def test_collect_moves_approved_reels_to_buffer(self):
        with mock.patch.object(store, "month_key", return_value="2026-12"):
            q = topic_scout.ensure_backlog(5)["queue"]
            ok, bad = q[0]["id"], q[1]["id"]
            for lid in (ok, bad):
                C.claim(lid)
            res = self.tmp / "dl" / "result-a" / "results"
            res.mkdir(parents=True)
            store.write_json(res / f"{ok}.json", {"lesson_id": ok, "title": "T", "domain": "d", "approved": True,
                                                  "run_id": "1", "finished": store.stamp(), "sha256": "x", "artifact": "reel-x",
                                                  "fingerprint": {"layout": "poster"}, "hook": {"spoken": "h", "pattern": "story"},
                                                  "caption_preview": "c", "series_label": "S"})
            supervisor.collect([ok, bad], str(self.tmp / "dl/*/results/*.json"), str(self.tmp / "dl/*/events.jsonl"))
            self.assertEqual(C.stage_of(ok), "ready")
            self.assertEqual(C.stage_of(bad), "planned")
            health = json.loads((store.STATE / "health.json").read_text())
            self.assertEqual(health["ready"], 1)


class HookTests(unittest.TestCase):
    def test_similar_hooks_are_penalised(self):
        self.assertGreater(hook_specialist.similarity("Your pipeline will run twice tonight",
                                                      "Your pipeline runs twice tonight"), 0.45)

    def test_registry_is_complete(self):
        self.assertEqual(len(events.REGISTRY), 10)


if __name__ == "__main__":
    unittest.main()
