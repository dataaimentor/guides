"""Full guides (books) sold on Gumroad, shared by every reel on their topic.

Owner, 27 Dec 2026:
  * a reel's free guide (agents/free_guide.py, max 5 pages) points to a full
    30-40 page guide sold on Gumroad at ₹79;
  * reels on a topic that already has a full guide reuse it: no new book;
  * still, at least 3 new full guides a week across both repos (this repo
    makes at least MIN_PER_WEEK), from our curriculum topics and the series in
    config/book_series.json;
  * once a week, books from the last 9 days that form a series become a
    bundle of up to 5 for ₹249;
  * the full PDFs never go into this public repo: their text and PDF live in
    private/ (git-ignored; the books workflow keeps it in an encrypted cache).

state/books.json is the public index: titles, chapter names, Gumroad ids and
links, never the guide's text. Covers (only the cover image) are public in
docs/covers/ so Gumroad can fetch them.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import gumroad, store

INDEX = "books.json"
MIN_PER_WEEK = 2               # this repo; content platform makes its share too
BUNDLE_LOOKBACK_DAYS = 9       # owner: a week plus a 2-3 day buffer
RAW_BASE = "https://raw.githubusercontent.com/dataaimentor/guides/main/"
COVER_DIR = "docs/covers"


def now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(d: datetime | None = None) -> str:
    return (d or now()).isoformat(timespec="seconds")


def slug(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")[:80]


def load() -> dict:
    data = store.read_json(store.STATE / INDEX, {}) if (store.STATE / INDEX).exists() else {}
    data.setdefault("books", {}); data.setdefault("bundles", {})
    return data


def save(data: dict) -> None:
    store.write_json(store.STATE / INDEX, data)


def private_pdf(key: str) -> Path:
    from .study_guide import private_dir
    return private_dir() / "books" / f"{slug(key)}.pdf"


# ------------------------------------------------------------------ planning
def topic_key(lesson: dict) -> str:
    lid = str(lesson.get("id") or "")
    return lid.rsplit("--", 1)[0] if lid.count("--") >= 2 else lid


def _topic_lessons(key: str) -> tuple[dict | None, list[dict]]:
    from . import curriculum
    dom, tid = key.split("--", 1) if "--" in key else ("", key)
    p = curriculum.topic_path(dom, tid)
    if not dom or not p.exists():
        return None, []
    tp = store.read_json(p)
    lessons = [l for s in tp.get("subtopics") or [] for l in s.get("lessons") or []]
    return tp, lessons


def plan_topic_book(lesson: dict) -> dict | None:
    """One book per curriculum topic: one chapter per lesson, so every reel on
    the topic is a chapter of the same book."""
    from . import curriculum
    from .lead_magnet import strip_lesson_label
    key = topic_key(lesson)
    tp, lessons = _topic_lessons(key)
    if not tp or len(lessons) < 6:
        return None
    dom = key.split("--")[0]
    course = curriculum.load_course(dom) or {}
    mod = next((m for m in course.get("modules") or [] if m["id"] == tp.get("module_id")), {})
    topic = next((t for t in mod.get("topics") or [] if t["id"] == tp.get("topic_id")), {})
    title = strip_lesson_label(tp.get("title") or topic.get("title") or key)
    return {
        "key": key, "source": "topic", "title": f"{title}: The Complete Guide",
        "series_key": f"{dom}--{tp.get('module_id', '')}",
        "series": strip_lesson_label(mod.get("title") or dom.replace("-", " ").title()),
        "domain": dom, "promise": strip_lesson_label(topic.get("goal") or title),
        "chips": [strip_lesson_label(s["title"])[:24] for s in tp.get("subtopics") or []][:5],
        "chapters": [strip_lesson_label(l["title"])[:64] for l in lessons][:14],
        "chapter_plan": [{"title": strip_lesson_label(l["title"])[:64], "goal": l.get("angle") or l["title"],
                          "covers": [strip_lesson_label(k) for k in l.get("key_points") or []]} for l in lessons][:14],
        "lessons": [l["id"] for l in lessons][:14], "nocode": False,
        "status": "planned", "planned": _iso(),
    }


def series_queue() -> list[dict]:
    cfg = store.read_json(store.CONFIG / "book_series.json", {"series": []}) \
        if (store.CONFIG / "book_series.json").exists() else {"series": []}
    out = []
    for s in cfg.get("series") or []:
        for b in s.get("books") or []:
            key = "series--" + slug(f"{s['key']}-{b['title']}")
            out.append({"key": key, "source": "series", "title": b["title"], "series_key": "series--" + s["key"],
                        "series": s["title"], "domain": s.get("domain", s["key"]), "promise": b.get("promise", ""),
                        "chips": b.get("chips") or [], "chapters": [], "lessons": [],
                        "nocode": bool(b.get("nocode", s.get("nocode"))), "status": "planned",
                        "planned": _iso(), "sources": b.get("sources") or []})
    return out


def book_for_lesson(lesson: dict, data: dict | None = None) -> dict | None:
    """The book this reel points to (planned on first sight; written later)."""
    data = data or load()
    key = topic_key(lesson)
    if key in data["books"]:
        return data["books"][key]
    plan = plan_topic_book(lesson)
    if plan:
        data["books"][key] = plan
        save(data)
    return plan


def bundle_for(book: dict, data: dict | None = None) -> dict | None:
    data = data or load()
    return next((b for b in data["bundles"].values() if book.get("key") in (b.get("books") or [])), None)


def written_last_week(data: dict) -> int:
    cut = now() - timedelta(days=7)
    n = 0
    for b in data["books"].values():
        try:
            if b.get("written") and datetime.fromisoformat(b["written"]) > cut:
                n += 1
        except ValueError:
            pass
    return n


def next_to_write(data: dict) -> dict | None:
    """Books that reels already point to come first; then, until this repo has
    MIN_PER_WEEK new books this week, the next one from the series list."""
    from . import curriculum
    want = []
    for stage in ("ready", "posted"):
        for p in sorted((store.STATE / stage).glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            lid = p.stem
            dom = lid.split("--")[0]
            lesson = next((x for x in curriculum.lessons_of(dom) if x["id"] == lid), None) if stage == "ready" else None
            key = lid.rsplit("--", 1)[0]
            if key not in data["books"] and lesson:
                plan = plan_topic_book(lesson)
                if plan:
                    data["books"][key] = plan
            if key in data["books"] and data["books"][key]["status"] in ("planned", "writing"):
                want.append(data["books"][key])
        if want:
            break
    if want:
        return want[0]
    if written_last_week(data) >= MIN_PER_WEEK:
        return None
    for b in series_queue():
        if b["key"] not in data["books"]:
            data["books"][b["key"]] = b
            return b
        if data["books"][b["key"]]["status"] in ("planned", "writing"):
            return data["books"][b["key"]]
    return None


# ------------------------------------------------------------------ writing
def _as_lesson(book: dict) -> dict:
    return {"id": book["key"], "title": book["title"], "objective": book.get("promise"),
            "key_points": book.get("chapters") or book.get("chips"), "topic_title": book["title"],
            "module_title": book.get("series"), "domain": book.get("domain"), "nocode": book.get("nocode"),
            "chapters": book.get("chapter_plan") or [], "promise": book.get("promise"),
            "chips": book.get("chips"), "kind": "book",
            "sources": book.get("sources") or []}


def _recent_designs(data: dict, n: int = 10) -> list[dict]:
    ds = [b.get("design") for b in sorted(data["books"].values(), key=lambda b: b.get("written") or "")
          if b.get("design")]
    return ds[-n:]


def write_book(book: dict, data: dict, minutes: float = 50) -> dict:
    """Write the guide's text (resumable) and draw the full PDF into private/."""
    from . import pdf_studio, study_guide
    from .lead_magnet import _category, brand_problems
    key = book["key"]
    guide = study_guide.load_cached(slug(key))
    design = book.get("design") or pdf_studio.pick_design(f"book|{key}", _recent_designs(data))
    book["design"] = design
    if not guide:
        book["status"] = "writing"; save(data)
        guide = study_guide.write(_as_lesson(book), None, design["plan"], scope=f"{key}:book",
                                  keyword=slug(key), minutes=minutes)
        study_guide.save(slug(key), guide)
    pdf = build_full_pdf(book, guide)
    assert not brand_problems(pdf), brand_problems(pdf)
    book.update(status="written" if not book.get("product_id") else book["status"],
                written=book.get("written") or _iso(), promise=guide.get("promise") or book.get("promise"),
                chips=guide.get("chips") or book.get("chips"),
                chapters=[c["title"] for c in guide["chapters"]], pages=_pages(pdf))
    draw_cover_images(book, guide)
    save(data)
    return book


def _pages(pdf: bytes) -> int:
    from .lead_magnet import pdf_page_count
    return pdf_page_count(pdf)


def build_full_pdf(book: dict, guide: dict) -> bytes:
    from . import pdf_studio, study_guide
    from .lead_magnet import _category
    pdf_studio.set_cover_mode("full")
    try:
        sections = study_guide.to_sections(guide)
        data = pdf_studio.build_study_pdf(book["title"], slug(book["key"]).upper()[:12], sections,
                                          dict(book["design"]), category=book.get("series") or
                                          _category({"domain": book.get("domain")}),
                                          chips=guide.get("chips"), promise=guide.get("promise", ""), shop=True)
    finally:
        pdf_studio.set_cover_mode("free")
    out = private_pdf(book["key"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return data


def draw_cover_images(book: dict, guide: dict | None, mode: str = "full") -> None:
    """docs/covers/<slug>.png (4:5) and <slug>-square.png: the only public part."""
    from PIL import Image
    from . import pdf_studio, study_guide
    pdf_studio.apply_design(dict(book["design"]))
    pdf_studio.set_cover_mode(mode)
    try:
        if guide:
            pdf_studio.set_cover_extra(study_guide.to_sections(guide))
        im = pdf_studio.cover(book["title"], slug(book["key"]).upper()[:12], book.get("series") or "Data & AI",
                              pdf_studio._short(book.get("promise") or "", 140), book.get("chips") or [],
                              book.get("pages") or 36, len(book.get("chapters") or []) or 12, False,
                              not book.get("nocode"))
    finally:
        pdf_studio.set_cover_mode("free")
    d = store.ROOT / COVER_DIR
    d.mkdir(parents=True, exist_ok=True)
    big = im.convert("RGB").resize((1080, 1350), Image.LANCZOS)
    big.save(d / f"{slug(book['key'])}.png", optimize=True)
    sq = Image.new("RGB", (1350, 1350), big.getpixel((5, 5)))
    sq.paste(big, (135, 0))
    sq.resize((1000, 1000), Image.LANCZOS).save(d / f"{slug(book['key'])}-square.png", optimize=True)
    book["cover"] = f"{COVER_DIR}/{slug(book['key'])}.png"


# ------------------------------------------------------------------ Gumroad
def _description(book: dict) -> str:
    chs = "".join(f"<li>{c}</li>" for c in book.get("chapters") or [])
    return (f"<p>{book.get('promise', '')}</p><p><strong>{book.get('pages', 36)}-page PDF</strong> from "
            f"Data AI Mentor (@dataaimentor on Instagram): every idea explained step by step, worked examples, "
            f"common mistakes, interview answers and practice questions with answers.</p>"
            f"<p>Inside:</p><ol>{chs}</ol>")


def ship(data: dict, raw_base: str = RAW_BASE) -> list[str]:
    """Put written books on Gumroad (draft), add their covers, and publish when
    GUMROAD_PUBLISH is on. Never publishes a product without its PDF."""
    from . import study_guide
    done = []
    if not gumroad.enabled():
        print("::notice::GUMROAD_ACCESS_TOKEN not set; books stay ready for Gumroad")
        return done
    for book in data["books"].values():
        if book.get("status") not in ("written", "draft"):
            continue
        try:
            if not book.get("product_id"):
                pdf = private_pdf(book["key"])
                if not pdf.exists():
                    guide = study_guide.load_cached(slug(book["key"]))
                    if not guide:
                        print(f"::warning::{book['key']}: text missing from the private cache; rewriting later")
                        book["status"] = "planned"; continue
                    build_full_pdf(book, guide)
                got = gumroad.create_guide(book["key"], book["title"], _description(book),
                                           book.get("promise", ""), pdf,
                                           ["data engineering" if "data" in book.get("domain", "") else "ai",
                                            "pdf guide", "interview prep"])
                book.update(product_id=got["id"], url=got.get("url") or "", status="draft", drafted=_iso())
                save(data)
            else:
                prod = gumroad.get_product(book["product_id"])
                if prod and not gumroad.has_file(prod):
                    pdf = private_pdf(book["key"])
                    if not pdf.exists():
                        guide = study_guide.load_cached(slug(book["key"]))
                        if guide:
                            build_full_pdf(book, guide)
                    if pdf.exists():
                        gumroad.attach_file(book["product_id"], pdf)
                        book["file_attached"] = _iso(); save(data)
                    else:
                        print(f"::warning::{book['key']}: PDF missing; can't attach it again yet")
                if prod and not book.get("images") and prod.get("covers"):
                    book["has_cover"] = True
            if not book.get("images") and book.get("cover"):
                c = book["cover"]
                gumroad.add_images(book["product_id"], raw_base + c, raw_base + c.replace(".png", "-square.png"),
                                   has_cover=bool(book.get("has_cover")))
                book["images"] = True; save(data)
            if gumroad.publishing() and book["status"] == "draft":
                got = gumroad.publish(book["product_id"], need_file=True)
                book.update(status="live", url=got.get("url") or book.get("url"), published=_iso())
                save(data)
            done.append(book["key"])
        except gumroad.GumroadError as exc:
            print(f"::warning::{book['key']}: Gumroad step failed ({exc}); next run retries")
    return done


def make_bundles(data: dict, raw_base: str = RAW_BASE, force: bool = False, test: bool = False) -> list[str]:
    """Weekly: live books from the last 9 days that share a series, 2 to 5 per
    bundle, ₹249 each. test=True (owner's review before going live): one draft
    bundle of the newest draft books, whatever their series."""
    made: list[str] = []
    if not gumroad.enabled() or not (force or test or now().weekday() == 6):
        return made
    cut = now() - timedelta(days=BUNDLE_LOOKBACK_DAYS)
    bundled = {k for b in data["bundles"].values() for k in b.get("books") or []}
    groups: dict[str, list[dict]] = {}
    for b in data["books"].values():
        when = b.get("drafted") if test else b.get("published")
        try:
            fresh = when and datetime.fromisoformat(when) > cut
        except ValueError:
            fresh = False
        ok = (b.get("product_id") and b.get("status") in ("draft", "live")) if test else b.get("status") == "live"
        if ok and fresh and b["key"] not in bundled:
            groups.setdefault("test" if test else (b.get("series_key") or b.get("domain") or "misc"), []).append(b)
    for skey, books in groups.items():
        books.sort(key=lambda b: b.get("published") or "")
        for i in range(0, len(books), gumroad.BUNDLE_MAX):
            chunk = books[i:i + gumroad.BUNDLE_MAX]
            if len(chunk) < 2:
                continue
            key = f"bundle--{skey}--{chunk[0]['key']}"
            series = "Data & AI Starter" if test else (chunk[0].get("series") or "Data & AI")
            title = f"{series}: {len(chunk)}-Guide Bundle"
            bundle = {"key": key, "title": title, "series": series, "books": [b["key"] for b in chunk],
                      "status": "planned", "planned": _iso(), "design": chunk[0].get("design"),
                      "chips": [b["title"].split(":")[0][:24] for b in chunk],
                      "chapters": [b["title"] for b in chunk], "promise":
                      f"All {len(chunk)} full guides of the {series} series in one download.",
                      "pages": sum(b.get("pages") or 0 for b in chunk)}
            try:
                draw_cover_images(bundle, None, mode="bundle")
                got = gumroad.create_bundle(key, title, _description(bundle), bundle["promise"],
                                            [b["product_id"] for b in chunk])
                bundle.update(product_id=got["id"], url=got.get("url") or "", status="draft")
                data["bundles"][key] = bundle; save(data)
                made.append(key)
            except gumroad.GumroadError as exc:
                print(f"::warning::bundle {title}: {exc}")
    return made


def ship_bundles(data: dict, raw_base: str = RAW_BASE) -> None:
    """Covers and publishing for bundles (after their covers are pushed)."""
    if not gumroad.enabled():
        return
    for b in data["bundles"].values():
        if not b.get("product_id"):
            continue
        try:
            if not b.get("images") and b.get("cover"):
                c = b["cover"]
                gumroad.add_images(b["product_id"], raw_base + c, raw_base + c.replace(".png", "-square.png"))
                b["images"] = True; save(data)
            if gumroad.publishing() and b.get("status") == "draft":
                got = gumroad.publish(b["product_id"], need_file=False)
                b.update(status="live", url=got.get("url") or b.get("url"), published=_iso()); save(data)
        except gumroad.GumroadError as exc:
            print(f"::warning::bundle {b['title']}: {exc}")


def run_write(minutes: float = 50) -> str | None:
    """One book per run at most (keeps model use and run time small)."""
    if not gumroad.enabled():
        # without the key the private cache cannot be locked, so a written
        # guide would be lost; wait for the owner's GUMROAD_ACCESS_TOKEN
        print("::notice::GUMROAD_ACCESS_TOKEN not set; no full guide written this run")
        return None
    data = load()
    book = next_to_write(data)
    save(data)
    if not book:
        print("books: nothing to write this run")
        return None
    t0 = time.time()
    write_book(book, data, minutes=minutes)
    print(f"books: {book['title']} written, {book.get('pages')} pages in {int(time.time() - t0)} s")
    return book["key"]
