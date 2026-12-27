"""Full guides on Gumroad (owner, 27 Dec 2026): one book per topic shared by
every reel on it, Rs 79, a weekly Rs 249 bundle of up to 5, drafts until
GUMROAD_PUBLISH is on, never published without the PDF, never in the repo."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from agents import books, gumroad, llm, store
from agents.pdf_studio import pick_design
from tests import fakes


class FakeGumroad:
    def __init__(self):
        self.calls, self.products, self.n = [], {}, 0

    def __call__(self, method, url, body, headers):
        self.calls.append((method, url.split("?")[0]))
        if "amazonaws" in url or "s3" in url:
            return 200, b"", {"ETag": '"etag1"'}
        assert headers.get("Authorization") == "Bearer tok"
        data = json.loads(body.decode()) if body else {}
        path = url.replace(gumroad.API, "")
        if path == "/files/presign":
            return 200, json.dumps({"success": True, "upload_id": "u1", "key": "attachments/x/f.pdf",
                                    "file_url": "https://s3.amazonaws.com/g/f.pdf",
                                    "parts": [{"part_number": 1, "presigned_url": "https://s3.amazonaws.com/put1"}]}).encode(), {}
        if path == "/files/complete":
            assert data["parts"] == [{"part_number": 1, "etag": '"etag1"'}]
            return 200, b'{"success": true, "file_url": "https://s3.amazonaws.com/g/f.pdf"}', {}
        if path == "/products" and method == "POST":
            self.n += 1
            pid = f"p{self.n}"
            self.products[pid] = {"id": pid, "short_url": f"https://dataaimentor.gumroad.com/l/{pid}",
                                  "published": False, "files": data.get("files") or [], "req": data}
            return 200, json.dumps({"success": True, "product": self.products[pid]}).encode(), {}
        pid = path.split("/")[2]
        prod = self.products[pid]
        if path.endswith("/enable"):
            prod["published"] = True
        elif method == "PUT" and path == f"/products/{pid}" and "files" in data:
            prod["files"] = data["files"]
        elif path.endswith("/bundle_contents"):
            prod["bundle"] = [p["product_id"] for p in data["products"]]
        return 200, json.dumps({"success": True, "product": prod}).encode(), {}


def topic_lesson(n=1):
    from agents import curriculum
    return curriculum.lessons_of("data-engineering")[n]


class BooksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.fake = FakeGumroad()
        self.patches = [mock.patch.object(store, "STATE", self.tmp / "state"),
                        mock.patch.object(store, "OUT", self.tmp / "out"),
                        mock.patch.object(store, "ROOT", self.tmp),
                        mock.patch.object(gumroad, "TRANSPORT", self.fake),
                        mock.patch.dict(os.environ, {"BOOKS_PRIVATE_DIR": str(self.tmp / "private"),
                                                     "GUMROAD_ACCESS_TOKEN": "tok", "GUMROAD_PUBLISH": ""})]
        for p in self.patches:
            p.start()
        (self.tmp / "state").mkdir()
        llm.set_fake(fakes.fake)

    def tearDown(self):
        llm.set_fake(None)
        for p in self.patches:
            p.stop()

    def _write(self, lesson):
        data = books.load()
        book = books.book_for_lesson(lesson, data)
        books.write_book(book, data, minutes=5)
        return data, book

    def test_every_reel_on_a_topic_shares_one_book(self):
        a, b = topic_lesson(0), topic_lesson(1)
        self.assertEqual(books.topic_key(a), books.topic_key(b))
        data = books.load()
        self.assertIs(books.book_for_lesson(a, data), books.book_for_lesson(b, data))
        self.assertIn(a["id"], data["books"][books.topic_key(a)]["lessons"])

    def test_book_text_and_pdf_stay_private_and_only_the_cover_is_public(self):
        data, book = self._write(topic_lesson(0))
        self.assertTrue(books.private_pdf(book["key"]).exists())
        self.assertTrue(20 <= book["pages"] <= 45, book["pages"])
        public = json.dumps(books.load())
        self.assertNotIn("Raw data is the first copy", public)   # chapter text never in the index
        self.assertTrue((self.tmp / book["cover"]).exists())
        self.assertFalse(list((self.tmp).glob("docs/*.pdf")))

    def test_ship_makes_a_draft_with_the_pdf_and_publishes_only_when_switched_on(self):
        data, book = self._write(topic_lesson(0))
        books.ship(data)
        prod = self.fake.products[book["product_id"]]
        self.assertEqual(book["status"], "draft")
        self.assertFalse(prod["published"])
        self.assertEqual(prod["req"]["price"], 7900)
        self.assertEqual(prod["req"]["price_currency_type"], "inr")
        self.assertTrue(prod["files"])
        self.assertTrue(any(u.endswith("/covers") for _, u in self.fake.calls))
        with mock.patch.dict(os.environ, {"GUMROAD_PUBLISH": "on"}):
            books.ship(data)
        self.assertEqual(book["status"], "live")
        self.assertTrue(prod["published"])

    def test_a_removed_pdf_is_attached_again_and_a_cover_is_not_doubled(self):
        data, book = self._write(topic_lesson(0))
        books.ship(data)
        prod = self.fake.products[book["product_id"]]
        prod["files"] = []
        prod["covers"] = [{"id": "c1"}]
        book["images"] = False
        n_covers = sum(u.endswith("/covers") for _, u in self.fake.calls)
        books.ship(data)
        self.assertTrue(prod["files"])
        self.assertIn("file_attached", book)
        self.assertEqual(sum(u.endswith("/covers") for _, u in self.fake.calls), n_covers)
        self.assertTrue(any(u.endswith("/thumbnail") for _, u in self.fake.calls))
        self.assertFalse(prod["published"])

    def test_never_publishes_a_product_without_its_file(self):
        self.fake.products["p9"] = {"id": "p9", "published": False, "files": []}
        with self.assertRaises(gumroad.GumroadError):
            gumroad.publish("p9")
        self.assertFalse(self.fake.products["p9"]["published"])

    def test_daily_cap_stops_new_products(self):
        log = {"created": [{"at": datetime.now(timezone.utc).isoformat(), "kind": "guide", "key": f"k{i}", "id": "x"}
                           for i in range(gumroad.MAX_NEW_PER_DAY)]}
        store.write_json(store.STATE / gumroad.LOG, log)
        data, book = self._write(topic_lesson(0))
        books.ship(data)
        self.assertFalse(book.get("product_id"))

    def test_weekly_bundle_groups_a_series_of_up_to_five(self):
        data = books.load()
        now = datetime.now(timezone.utc)
        for i in range(7):
            data["books"][f"k{i}"] = {"key": f"k{i}", "title": f"Book {i}: Guide", "series": "Foundations",
                                      "series_key": "de--m01", "status": "live", "product_id": f"pp{i}",
                                      "published": (now - timedelta(days=i)).isoformat(), "pages": 36,
                                      "design": pick_design(f"b{i}", [])}
        data["books"]["old"] = {**data["books"]["k0"], "key": "old", "published": (now - timedelta(days=20)).isoformat()}
        for k in [f"k{i}" for i in range(7)]:
            self.fake.products[data["books"][k]["product_id"]] = {"id": data["books"][k]["product_id"], "files": [1]}
        made = books.make_bundles(data, force=True)
        self.assertEqual(len(made), 2)  # 7 fresh books in one series -> bundles of 5 and 2
        b = data["bundles"][made[0]]
        self.assertEqual(len(b["books"]), 5)
        self.assertNotIn("old", b["books"])
        prod = self.fake.products[b["product_id"]]
        self.assertEqual(prod["req"]["price"], 24900)
        self.assertEqual(prod["req"]["native_type"], "bundle")

    def test_series_books_fill_the_week_when_reels_need_none(self):
        data = books.load()
        b = books.next_to_write(data)
        if (store.CONFIG / "book_series.json").exists():
            self.assertTrue(b and b["source"] == "series")


class TestBundleTests(BooksTest):
    def test_test_bundle_uses_draft_books_and_stays_a_draft(self):
        data = books.load()
        now = datetime.now(timezone.utc)
        for i in range(2):
            data["books"][f"d{i}"] = {"key": f"d{i}", "title": f"Draft {i}: Guide", "series": f"S{i}",
                                      "status": "draft", "product_id": f"dp{i}", "drafted": now.isoformat(),
                                      "pages": 30, "design": pick_design(f"d{i}", [])}
        made = books.make_bundles(data, test=True)
        self.assertEqual(len(made), 1)
        b = data["bundles"][made[0]]
        self.assertEqual(sorted(b["books"]), ["d0", "d1"])
        self.assertEqual(b["status"], "draft")
        self.assertFalse(self.fake.products[b["product_id"]]["published"])
