"""Owner, 27 Dec 2026 ("Build them in"): the reel opens on the trap, saves are
asked for honestly, and it ends on a question over real pages of the free PDF."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agents import hook_specialist, lead_magnet, llm, pipeline, scriptwriter, store, video_producer  # noqa: E402
from engine import scenes as SC  # noqa: E402
import fakes  # noqa: E402

LESSON = {"id": "data-engineering--m01-t04-data-storage-basics--01", "title": "Immutable storage for raw data",
          "domain": "data-engineering", "kind": "concept", "angle": "Why raw data is kept read-only",
          "key_points": ["Prevents accidental overwrites"], "topic_title": "Data Storage Basics"}


class EngagementTests(unittest.TestCase):
    def test_reel_ends_on_the_question_over_pdf_pages(self):
        script = fakes.script()
        card = video_producer.closing_card(script, ["a.jpg", "b.jpg", "c.jpg", "d.jpg"])
        self.assertEqual(card["type"], "peek")
        self.assertEqual(card["narration"], script["question"])
        self.assertEqual(card["content"]["pages"], ["a.jpg", "b.jpg", "c.jpg"])
        SC.check_scene(card, "card")
        self.assertNotIn("a.jpg", SC.on_screen_text(card))  # page paths are never read as on-screen text
        hook = {"type": "cover", "narration": "Your raw files get overwritten tonight.",
                "content": {"style": "question", "title": "Is your raw data *safe*?"}}
        plan = video_producer.assemble({**LESSON, "id": "x"}, {}, "Course", hook, script,
                                       {"design": {}, "scene_files": [], "scene_plan": []}, "v", ["a.jpg"])
        self.assertEqual(plan["scenes"][-1]["type"], "peek")
        self.assertEqual(plan["scenes"][-2]["type"], "recap")

    def test_script_needs_an_answerable_question_and_no_bait(self):
        chk = scriptwriter.check(LESSON)
        d = fakes.script()
        d.pop("question")
        with self.assertRaisesRegex(ValueError, "question"):
            chk(d)
        d = fakes.script()
        d["question"] = "Like if you got it right: INSERT or MERGE?"
        with self.assertRaisesRegex(ValueError, "bait"):
            chk(d)
        d = fakes.script()
        chk(d)
        self.assertIn("save", d["scenes"][-1]["content"]["cta"].lower())
        self.assertTrue(lead_magnet.has_spoken_cta(d["scenes"][-1]["narration"], LESSON))

    def test_hooks_open_on_the_trap_not_an_intro(self):
        self.assertTrue(hook_specialist.INTRO.match("Hey guys, today we talk about storage"))
        self.assertTrue(hook_specialist.INTRO.match("Welcome back! Raw data..."))
        self.assertFalse(hook_specialist.INTRO.match("Overwriting raw files deletes your only replay copy."))

    def test_caption_asks_the_question_asks_to_save_and_teases_the_next_lesson(self):
        lines = pipeline.engagement_lines(fakes.script(), {"next": "Listing Parquet files on HDFS vs S3"})
        self.assertTrue(lines[0].startswith("INSERT or MERGE"))
        self.assertIn("Save this", lines[1])
        self.assertIn("Next in this series: Listing Parquet files on HDFS vs S3", lines[2])
        for ln in lines:
            self.assertNotRegex(ln.lower(), r"like if|tag a friend|@(?!dataaimentor)")

    def test_spoken_cta_says_any_word_and_caption_keeps_the_keyword(self):
        offer = lead_magnet.reel_offer(LESSON, {})
        self.assertIn("Comment any word", lead_magnet.spoken_cta(LESSON, offer))
        cap = lead_magnet.caption_cta(LESSON, offer)
        self.assertTrue(cap.startswith(f"📘 Comment {offer['keyword']} (any word works) and I'll DM you"))
        self.assertEqual(lead_magnet._CTA_RE.search(cap).group(1), offer["keyword"])


class PeekPagesTests(unittest.TestCase):
    def test_three_real_pages_and_the_pdf_keeps_their_look(self):
        lesson = {**LESSON, "id": "test--peek--01", "title": "Zebra partition pruning drills"}
        tmp = Path(tempfile.mkdtemp())
        with mock.patch.object(store, "STATE", tmp / "state"), mock.patch.object(store, "OUT", tmp / "out"):
            llm.set_fake(fakes.fake)
            try:
                offer = lead_magnet.reel_offer(lesson, {})
                self.assertFalse((lead_magnet.ROOT / "docs" / offer["pdf"]).exists())
                pages = lead_magnet.peek_pages(lesson, offer, fakes.script(), tmp / "peek")
                self.assertEqual(len(pages), 3)
                from agents import study_guide
                part = study_guide.load_partial(offer["keyword"])
                self.assertEqual(len(part["chapters"]), 1)
                self.assertTrue((tmp / "out" / "results" / f"study-{offer['keyword'].lower()}.guide").exists())
                data = lead_magnet.build_reel_pdf(lesson, offer)
                d = lead_magnet.read_design(data)
                self.assertEqual(d["palette"], part["design"]["palette"])
                self.assertEqual(d["cover"], part["design"]["cover"])
            finally:
                llm.set_fake(None)


if __name__ == "__main__":
    unittest.main()
