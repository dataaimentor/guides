"""The free guide sent by DM: at most 5 pages (owner, 27 Dec 2026).

  1. cover (one of the ~50 styles, in a design no recent PDF used)
  2. what the reel showed, in full sentences, with its code and the question
     (2-3 pages only if the reel had a lot in it)
  3. inside the full guide: its chapters, which chapter this reel is, why it is
     worth getting, the price and a button to the Gumroad page (and the series
     bundle when there is one)
  4. the closing page: logo, clickable @dataaimentor and @dataainews, follow line

Nothing here calls a model, so the reel jobs can build it in seconds. The book
it points to comes from agents/books.py; until that book is live on Gumroad the
button goes to the shop page, and the books workflow rebuilds the free guide
once the book's own link exists.
"""

from __future__ import annotations

import re

MAX_PAGES = 5


def _clean(t) -> str:
    t = re.sub(r"[=~*_]{1,2}", "", str(t or ""))
    return re.sub(r"\s+", " ", t).strip()


def reel_sections(script: dict | None, lesson: dict) -> list[tuple[str, list[tuple[str, str]]]]:
    """The reel's scenes as study blocks, in order."""
    out: list[tuple[str, list[tuple[str, str]]]] = []
    for sc in (script or {}).get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        c = sc.get("content") or {}
        t = sc.get("type")
        head = _clean(c.get("headline") or c.get("label") or t.title())
        items: list[tuple[str, str]] = []
        if sc.get("narration"):
            items.append(("p", _clean(sc["narration"])))
        if t in ("points", "recap"):
            items += [("bullet", _clean(x)) for x in c.get("items") or [] if _clean(x)]
        elif t == "code" and c.get("lines"):
            items.append(("code", "\n".join(str(x) for x in c["lines"])))
            if c.get("note"):
                items.append(("box:tip", _clean(c["note"])))
        elif t == "terminal" and c.get("command"):
            items.append(("code", "$ " + str(c["command"]) + "\n" + "\n".join(str(x) for x in c.get("output") or [])))
        elif t == "scenario":
            items += [("bullet", f"**{k.title()}:** {_clean(c[k])}") for k in ("problem", "cause", "fix") if c.get(k)]
        elif t == "replace" and c.get("old") and c.get("new"):
            items.append(("box:warn", f"Stop: {_clean(c['old'])}. Use instead: {_clean(c['new'])}."))
        elif t == "compare":
            rows = [[_clean(c.get("left_label")), _clean(c.get("right_label"))]] + \
                   [[_clean(a), _clean(b)] for a, b in (c.get("rows") or []) if a or b]
            if len(rows) > 1:
                items.append(("table", "\n".join(" | ".join(r) for r in rows)))
        elif t == "flow" and c.get("nodes"):
            items.append(("p", " -> ".join(_clean(n) for n in c["nodes"])))
        if items:
            out.append((head, items))
    if not out:  # no script (a rebuild without the reel's files): the lesson's own points
        pts = [("bullet", _clean(k)) for k in lesson.get("key_points") or []]
        out.append((_clean(lesson.get("title") or "The idea"), [("p", _clean(lesson.get("angle") or ""))] + pts))
    q = _clean((script or {}).get("question"))
    if q:
        out.append(("Your turn", [("q", "Q1 " + q),
                                  ("p", "Answer it in the reel's comments. The full guide works through the "
                                        "answer step by step, with practice questions.")]))
    return out


def _offer_page(title: str, book: dict, link: str, bundle: dict | None, chapter_no: int | None, total: int):
    from . import gumroad
    from . import pdf_studio as P
    p = P.Page(P.PAPER)
    p.rect(0, 0, P.BASE_W, 120, P.NAVY)
    p.text(P.M, 60, "Want the whole topic?", "xbold", 34, (255, 255, 255), anchor="lm")
    y = 160
    btitle = P._short(book.get("title") or title, 70)
    p.text(P.M, y, "THE FULL GUIDE", "bold", 18, P.VIOLET)
    size = 44
    while size > 30 and len(P.wrap_plain(btitle, "xbold", size, P.BASE_W - 2 * P.M)) > 2:
        size -= 4
    for ln in P.wrap_plain(btitle, "xbold", size, P.BASE_W - 2 * P.M)[:3]:
        y += size * 1.18
        p.text(P.M, y, ln, "xbold", size, P.INK)
    y += 70
    pages = book.get("pages")
    facts = "  ·  ".join(x for x in (f"{pages} pages" if pages else "",
                                     f"{len(book.get('chapters') or [])} chapters" if book.get("chapters") else "",
                                     "practice with answers") if x)
    p.text(P.M, y, facts, "mono", 18, P.SLATE)
    y += 44
    chs = [P._short(c, 34) for c in (book.get("chapters") or [])][:14]
    half = (len(chs) + 1) // 2
    colw = (P.BASE_W - 2 * P.M) / 2
    for i, c in enumerate(chs):
        cx = P.M + (i // half) * colw
        cy = y + (i % half) * 40
        hi = chapter_no is not None and i == chapter_no - 1
        if hi:
            p.rect(cx - 10, cy - 6, colw - 12, 38, P.TINT, r=10)
        p.text(cx, cy, f"{i + 1:02d}", "mono", 18, P.VIOLET)
        p.text(cx + 44, cy - 2, c, "semi" if hi else "medium", 20, P.INK)
    y += half * 40 + 16
    if chapter_no:
        p.text(P.M, y, f"This reel is chapter {chapter_no:02d} (highlighted).", "medium", 20, P.SLATE)
        y += 44
    why = ["Every idea from the reels on this topic, explained properly, in one place.",
           "Worked examples you can follow, common mistakes, and interview answers.",
           "Practice questions with answers, so you know you really got it."]
    for w in why:
        p.rect(P.M, y + 8, 12, 12, P.VIOLET, r=3)
        for k, ln in enumerate(P.wrap_plain(w, "medium", 22, P.BASE_W - 2 * P.M - 30)[:2]):
            p.text(P.M + 30, y + k * 30, ln, "medium", 22, P.INK)
        y += 64
    y = max(y + 6, 980) if y < 980 else y + 6
    bh = 96
    p.rect(P.M, y, P.BASE_W - 2 * P.M, bh, P.VIOLET, r=26)
    live = bool(book.get("url")) and book.get("status") == "live"
    label = (f"Get the full guide for ₹{gumroad.GUIDE_PRICE_INR}" if live else "See our full guides")
    p.text(P.BASE_W / 2, y + bh / 2 - 12, label.replace("₹", "Rs "), "xbold", 32, (255, 255, 255), anchor="mm")
    p.text(P.BASE_W / 2, y + bh / 2 + 26, "Tap here: opens Gumroad", "medium", 18, P.PERI_SOFT, anchor="mm")
    p.link(P.M, y, P.BASE_W - 2 * P.M, bh, link)
    y += bh + 22
    if bundle and bundle.get("url") and bundle.get("status") == "live":
        txt = f"Or get the whole series: {len(bundle.get('books') or [])} guides for Rs {gumroad.BUNDLE_PRICE_INR}"
        p.text(P.BASE_W / 2, y + 10, txt, "semi", 22, P.VIOLET, anchor="ma")
        p.link(P.M, y, P.BASE_W - 2 * P.M, 44, bundle["url"])
    return p.im


def build(lesson: dict, offer: dict, script: dict | None, book: dict | None, bundle: dict | None,
          design: dict, category: str = "Data Engineering") -> bytes:
    from . import pdf_studio as P
    pages, title, tag = build_pages(lesson, offer, script, book, bundle, design, category)
    return P.write_pdf(pages, title, brand=True, tag=tag)


def build_pages(lesson: dict, offer: dict, script: dict | None, book: dict | None, bundle: dict | None,
                design: dict, category: str = "Data Engineering"):
    from . import pdf_studio as P
    book = dict(book or {})
    title = _clean(offer.get("title") or lesson.get("title"))
    keyword = offer["keyword"]
    link = book.get("url") if book.get("status") == "live" and book.get("url") else P.GUMROAD_URL
    design = P.apply_design({**design, "plan": design.get("plan", "course")})
    P.set_cover_mode("free")
    secs = [(P._clean(h), [(k, P._clean(t) if k != "code" else P.clean_code(t)) for k, t in items])
            for h, items in reel_sections(script, lesson) if items]
    chapter_no = None
    if book.get("lessons") and lesson.get("id") in book["lessons"]:
        chapter_no = book["lessons"].index(lesson["id"]) + 1
    # the reel's pages: at most 2, trimming the longest scenes first
    while True:
        body, _heads = P.flow_pages(title, secs, 2, MAX_PAGES)
        if len(body) <= 2 or not secs:
            break
        longest = max(range(len(secs)), key=lambda i: sum(len(t) for _, t in secs[i][1]))
        items = secs[longest][1]
        # drop a list line or a box first, so the reel's code and its words stay
        drop = next((i for i in range(len(items) - 1, -1, -1) if items[i][0] not in ("code", "p", "q")), None)
        if drop is None and len(items) > 1:
            drop = next((i for i in range(len(items) - 1, 0, -1) if items[i][0] == "p"), None)
        if drop is not None and len(items) > 1:
            secs[longest] = (secs[longest][0], items[:drop] + items[drop + 1:])
        else:
            secs.pop(longest)
    total = 1 + len(body) + 2
    body, _heads = P.flow_pages(title, secs, 2, total)
    has_code = any(k == "code" for _, items in secs for k, _ in items)
    P.set_cover_extra(secs)
    chips = [c for c in (lesson.get("chips") or [h for h, _ in secs])][:4]
    promise = P._short(f"What the reel showed, explained in full, and where to go deeper: "
                       f"{book.get('title') or title}.", 140)
    pages = [P.cover(title, keyword, category, promise, chips, total, len(secs), False, has_code)] + body + \
        [_offer_page(title, book, link, bundle, chapter_no, total),
         P.closing(keyword, total, "Now try it once, then teach it to someone.", shop=False)]
    assert len(pages) <= MAX_PAGES, len(pages)
    return pages, title, P.design_tag(design) + " FREEGUIDE"
