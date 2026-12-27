"""Owner, 27 Dec 2026: every keyword PDF teaches something real (~30 pages)
and, like the reels, changes its design, structure, fonts and colours."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agents import lead_magnet, llm, pdf_studio, store, study_guide  # noqa: E402
import fakes  # noqa: E402

LESSON = {"id": "data-engineering--m01-t04-data-storage-basics--01", "title": "Immutable storage for raw data",
          "domain": "data-engineering", "angle": "Why raw data is kept read-only",
          "key_points": ["Prevents accidental overwrites", "Enables reproducible pipelines"]}


class FakeModels(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [mock.patch.object(store, "STATE", self.tmp / "state"),
                        mock.patch.object(store, "OUT", self.tmp / "out"),
                        mock.patch.dict("os.environ", {"BOOKS_PRIVATE_DIR": str(self.tmp / "private")})]
        for p in self.patches:
            p.start()
        llm.set_fake(fakes.fake)

    def tearDown(self):
        llm.set_fake(None)
        for p in self.patches:
            p.stop()


class DesignVarietyTests(unittest.TestCase):
    def test_each_pdf_avoids_the_last_three_looks_on_every_axis(self):
        recent = []
        for i in range(12):
            d = pdf_studio.pick_design(f"KW{i}", recent)
            for prev in recent[-3:]:
                for axis in ("palette", "fonts", "cover", "plan"):
                    self.assertNotEqual(d[axis], prev[axis], (i, axis))
            recent.append(d)

    def test_the_same_pdf_keeps_its_look_and_records_it(self):
        self.assertEqual(pdf_studio.pick_design("A", []), pdf_studio.pick_design("A", []))
        d = pdf_studio.pick_design("IMMUTABLE", [])
        secs = [("Why raw data stays read-only", [("p", "Raw data is the **first copy** you land."),
                                                  ("code", "x = 1\nprint(x)"), ("q", "Q1 Why?"),
                                                  ("table", "A | B\nc | d")])]
        pdf = pdf_studio.build_study_pdf("Immutable storage Guide", "IMMUTABLE", secs, d)
        self.assertEqual(lead_magnet.brand_problems(pdf), [])
        got = lead_magnet.read_design(pdf)
        self.assertEqual(got["cover"], d["cover"])
        self.assertEqual(got["palette"], d["palette"])

    def test_every_cover_and_heading_style_draws(self):
        secs = [("A heading that is long enough to wrap over two lines here", [("p", "Text " * 80),
                                                                               ("bullet", "Lead: detail")])]
        for i, cover in enumerate(pdf_studio.COVERS):
            d = pdf_studio.pick_design(f"C{i}", [])
            d.update(cover=cover, heading=pdf_studio.HEADINGS[i % len(pdf_studio.HEADINGS)])
            pdf = pdf_studio.build_study_pdf("Some topic Guide", "TOPIC", secs, d)
            self.assertEqual(lead_magnet.brand_problems(pdf), [], cover)


class ContentChecksTests(unittest.TestCase):
    def chapter(self, **over):
        ch = fakes.study_chapters('titles exactly ["One"]')["chapters"][0]
        ch.update(over)
        return ch

    def test_a_real_chapter_passes(self):
        study_guide.check_chapters([self.chapter()], ["One"])

    def test_filler_short_or_broken_chapters_are_sent_back(self):
        filler = self.chapter()
        filler["blocks"] = filler["blocks"] + [{"type": "text", "text": "Why it matters: this is where designs "
                                               "quietly succeed or fail, and that is the whole point here."}]
        with self.assertRaisesRegex(ValueError, "remove the phrase"):
            study_guide.check_chapters([filler], ["One"])
        with self.assertRaisesRegex(ValueError, "words"):
            study_guide.check_chapters([self.chapter(blocks=self.chapter()["blocks"][4:])], ["One"])
        broken = self.chapter()
        broken["blocks"] = [b if b["type"] != "code" else {**b, "code": "def f(:\n    pass"}
                            for b in broken["blocks"]]
        with self.assertRaisesRegex(ValueError, "does not compile"):
            study_guide.check_chapters([broken], ["One"])
        no_answer = self.chapter()
        no_answer["blocks"] = [b if b["type"] != "quiz" else {**b, "items": [{"q": "Why?", "a": ""}]}
                               for b in no_answer["blocks"]]
        with self.assertRaisesRegex(ValueError, "answer"):
            study_guide.check_chapters([no_answer], ["One"])

    def test_to_sections_keeps_code_tables_and_answers(self):
        secs = study_guide.to_sections({"chapters": [self.chapter()]})
        kinds = [k for k, _ in secs[0][1]]
        for k in ("p", "bullet", "code", "table", "box:warn", "q"):
            self.assertIn(k, kinds)
        self.assertTrue(any(t.startswith("**Answer:**") for k, t in secs[0][1]))


class ReelPdfTests(FakeModels):
    """Owner, 27 Dec 2026: the DMed guide is free and at most 5 pages; it points
    to the full guide on Gumroad. It needs no model call."""

    def test_reel_pdf_is_a_free_guide_of_at_most_five_pages(self):
        offer = lead_magnet.reel_offer(LESSON, {})
        llm.set_fake(lambda *a: (_ for _ in ()).throw(AssertionError("no model call expected")))
        data = lead_magnet.build_reel_pdf(LESSON, offer, fakes.script())
        self.assertTrue(lead_magnet.is_study_pdf(data))
        self.assertEqual(lead_magnet.brand_problems(data), [])
        self.assertTrue(3 <= lead_magnet.pdf_page_count(data) <= 5)
        self.assertIn(b"gumroad.com", data)               # the button to the full guides
        self.assertIn(b"MERGE", data)                     # the reel's own content
        self.assertIn(b"survives", data)                  # the reel's question

    def test_old_template_pdf_is_replaced_by_the_free_guide(self):
        root = self.tmp / "repo"
        (root / "docs").mkdir(parents=True)
        offer = lead_magnet.reel_offer(LESSON, {})
        old = lead_magnet.build_pdf("Old guide", "sub", [("Page", ["text"])] * 3, offer["keyword"])
        (root / "docs" / offer["pdf"]).write_bytes(old)
        path, pages = lead_magnet.ensure_reel_pdf(root, LESSON, offer, fakes.script())
        self.assertTrue(lead_magnet.is_study_pdf(path.read_bytes()))
        self.assertLessEqual(pages, 5)

    def test_a_free_guide_is_kept_as_it_is(self):
        root = self.tmp / "repo2"
        (root / "docs").mkdir(parents=True)
        offer = lead_magnet.reel_offer(LESSON, {})
        path, _ = lead_magnet.ensure_reel_pdf(root, LESSON, offer, fakes.script())
        first = path.read_bytes()
        path, _ = lead_magnet.ensure_reel_pdf(root, LESSON, offer)
        self.assertEqual(path.read_bytes(), first)


class ResumeTests(FakeModels):
    def test_a_guide_that_runs_out_of_time_resumes_where_it_stopped(self):
        calls = []

        def counting(agent, prompt, kind):
            calls.append("chapter" if "in full now" in prompt else "outline")
            return fakes.fake(agent, prompt, kind)

        llm.set_fake(counting)
        with mock.patch("time.time", side_effect=[0, 0, 0, 10_000] + [10_000] * 50):
            with self.assertRaises(study_guide.OutOfTime):
                study_guide.write(LESSON, None, "course", keyword="IMMUTABLE", minutes=1)
        self.assertEqual(calls, ["outline", "chapter", "chapter"])
        self.assertIsNone(study_guide.load_cached("IMMUTABLE"))
        self.assertTrue(study_guide.load_partial("IMMUTABLE"))
        calls.clear()
        guide = study_guide.write(LESSON, None, "course", keyword="IMMUTABLE")
        self.assertEqual(calls, ["chapter"] * 10)  # 12 planned, 2 already written
        self.assertEqual(len(guide["chapters"]), 12)

    def test_rebuild_skips_pdfs_that_are_already_study_guides(self):
        self.assertEqual(lead_magnet.rebuild_pdfs([], minutes=1), 0)


if __name__ == "__main__":
    unittest.main()


class CoverVarietyTests(unittest.TestCase):
    def test_about_twenty_covers_and_none_of_the_last_ten_repeats(self):
        self.assertGreaterEqual(len(pdf_studio.COVERS), 20)
        recent = []
        for i in range(30):
            d = pdf_studio.pick_design(f"cover{i}", recent)
            self.assertNotIn(d["cover"], {r["cover"] for r in recent[-10:]}, i)
            recent.append(d)

    def test_every_cover_draws_with_the_brand(self):
        secs = [("Chapter one", [("p", "Text " * 40), ("code", "x = 1\nprint(x)")])]
        for cover in pdf_studio.COVERS:
            d = pdf_studio.pick_design(cover, [])
            d["cover"] = cover
            pdf = pdf_studio.build_study_pdf("Immutable storage for raw data Guide", "IMMUTABLE", secs, d,
                                             chips=["Object Lock", "Versioning", "Replay"],
                                             promise="Keep raw data read-only so any pipeline can be replayed.")
            self.assertEqual(lead_magnet.brand_problems(pdf), [], cover)
            self.assertEqual(lead_magnet.read_design(pdf)["cover"], cover)
