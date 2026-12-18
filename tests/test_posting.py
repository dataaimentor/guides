"""Every approved reel must reach Instagram: asset check, stranded reels, IG read-back, posting audit."""

from __future__ import annotations

import subprocess
from datetime import timedelta
from unittest import mock

from agents import engagement as E
from agents import flow_monitor as F
from agents import publisher, store
from tests.test_agents import TempState
from tests.test_critique import _Run


def _cp(out="", rc=0):
    return subprocess.CompletedProcess([], rc, out, "")


class PostingTests(TempState):
    def _posted(self, lid, title, hours_ago):
        store.write_json(store.STATE / "posted" / f"{lid}.json", {
            "lesson_id": lid, "title": title, "tag": f"reel-{lid}",
            "posted": (store.now() - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "hook": {"cover_title": title}})

    def test_missing_asset_is_reuploaded_then_verified(self):
        reel = self.tmp / "reel.mp4"
        reel.write_bytes(b"x" * 1234)
        calls = []
        replies = iter([_cp(""), _cp(""), _cp("reel.mp4\t1234\n")])

        def gh(*args, check=True):
            calls.append(args[:2])
            return next(replies) if args[1] == "view" else _cp()

        with mock.patch.object(publisher, "_gh", gh), mock.patch("time.sleep"):
            publisher.ensure_asset("t", reel, _Run())
        self.assertIn(("release", "upload"), calls)

    def test_asset_never_there_fails_the_slot(self):
        reel = self.tmp / "reel.mp4"
        reel.write_bytes(b"x" * 10)
        with mock.patch.object(publisher, "_gh", lambda *a, check=True: _cp("")), mock.patch("time.sleep"):
            with self.assertRaises(RuntimeError):
                publisher.ensure_asset("t", reel, _Run())

    def test_buffered_caption_gets_cta_at_publish(self):
        # Lesson buffered before the comment-to-DM CTA existed (pre-PR #62).
        dest = self.tmp / "publish"
        dest.mkdir()
        (dest / "caption.txt").write_text(
            "5× fewer copies with ELT\n\nSwitching to ELT means raw data lands first.\n\n"
            "How do you handle schema drift?\n\n#etl #elt #dataengineering")
        item = {"lesson_id": "data-engineering--m01-t02-data-lifecycle--07",
                "title": "ETL vs ELT Paradigm Shift", "domain": "data-engineering"}
        with mock.patch.object(store, "ROOT", self.tmp):
            out = publisher.ensure_caption_cta(dest, item)
            # Lesson 20 gets its specific keyword, not the generic ROADMAP.
            self.assertEqual(
                out.splitlines()[0],
                "📘 Comment ETL and I'll DM you the free 30-page "
                "ETL vs ELT Paradigm Shift Guide PDF.")
            self.assertEqual((dest / "caption.txt").read_text(), out)
            # Its per-reel PDF was generated for docs/ (Pages -> DM poller).
            pdf = self.tmp / "docs" / "reel-etl.pdf"
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
            # Idempotent: a second publish pass adds no second ask.
            self.assertEqual(publisher.ensure_caption_cta(dest, item), out)
        self.assertEqual(out.count("Comment ETL"), 1)

    def test_caption_with_cta_moved_to_first_line_at_publish(self):
        dest = self.tmp / "publish"
        dest.mkdir()
        caption = ("Hook\n\n📘 Comment SPARK and I'll DM you the free 20-page "
                   "Apache Spark and PySpark PDF.\n\n#spark #data")
        (dest / "caption.txt").write_text(caption)
        item = {"lesson_id": "x--01", "title": "Delta Lake on S3 with PySpark",
                "domain": "data-engineering"}
        with mock.patch.object(store, "ROOT", self.tmp):
            out = publisher.ensure_caption_cta(dest, item)
            # A generic SPARK ask is replaced by the lesson-specific keyword.
            self.assertTrue(out.splitlines()[0].startswith("📘 Comment DELTALAKE "))
            self.assertEqual(out.count("Comment "), 1)
            self.assertNotIn("Comment SPARK", out)
            self.assertEqual(publisher.ensure_caption_cta(dest, item), out)

    def test_instagram_read_back_confirms_or_flags(self):
        self._posted("a", "Batch is cheaper? Think again.", 30)
        self._posted("b", "Never made it", 30)
        self._posted("c", "Too recent", 2)
        E.save_snapshot([{"id": "9", "ts": "", "type": "REELS", "first_line": "Batch is cheaper? Think again."}], "t")
        out = E.confirm_posts()
        self.assertEqual((out["confirmed"], out["missing"], out["waiting"]), (["a"], ["b"], ["c"]))
        self.assertEqual(store.read_json(store.STATE / "posted" / "a.json")["ig_media_id"], "9")
        keys = {p["key"] for p in F.posting_problems()}
        self.assertEqual(keys, {"unposted:b"})

    def test_stranded_and_expiring_reels_are_raised_and_close_when_fixed(self):
        item = {"lesson_id": "s", "title": "Stuck", "created": store.stamp()}
        store.write_json(store.STATE / "ready" / "s.json", item)
        publisher.strand(item, "artifact unavailable")
        old = {"lesson_id": "o", "title": "Old", "created": (store.now() - timedelta(days=29)).strftime("%Y-%m-%dT%H:%M:%SZ")}
        store.write_json(store.STATE / "ready" / "o.json", old)
        res = F.posting_audit(issues=False)
        self.assertEqual(res["problems"], ["expiring:o", "stranded:s"])
        (store.STATE / "stranded" / "s.json").unlink()
        (store.STATE / "ready" / "o.json").unlink()
        F.posting_audit(issues=False)
        state = store.read_json(F.flow_dir() / "posting.json")
        self.assertTrue(all(v["status"] == "resolved" for v in state.values()))
