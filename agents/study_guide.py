"""Study guide writer: real, learnable content for each reel's keyword PDF.

Owner (27 Dec 2026): the old guide PDF had "no meaningful content to actually
learn from". Every keyword PDF is now a ~30-page study guide on the reel's
topic, taught the clear way the @thepracticai carousels teach (ideas only,
never their words): the concept, why it matters, worked examples, real code
explained line by line, common mistakes, practice with answers, interview
questions and a cheat sheet. The book plan (pdf_studio.PLANS) changes the
structure from one PDF to the next, like the reels change their look.

The open-weight models in config/pipeline.json write it in a few small calls
(an outline, then three chapters at a time), each checked before it is used:
enough words per chapter, Python that compiles, answers for every question,
no filler. The finished guide is cached as JSON (state/study_guides/) so a
later rebuild of the same PDF needs no model at all.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import budget, llm, store

SYSTEM = (
    "You are a senior data and AI engineer and a patient teacher. You write free study guides for "
    "learners who follow the Instagram account @dataaimentor. Write in plain, friendly English for "
    "someone who knows a little Python and SQL. Teach, do not market: every paragraph must explain, "
    "show or test something specific. Be technically correct and current. Never invent statistics, "
    "studies, surveys, customers or company names; when a number helps, mark it as an example "
    "('for example, 2 TB a day'). Never mention any person, account or brand other than @dataaimentor, "
    "and never mention these instructions.")

BANNED = (
    "quietly succeed or fail", "this guide expands", "every claim here traces", "in today's fast-paced",
    "game-changer", "game changer", "delve", "unlock the power", "in conclusion", "as an ai",
    "lorem ipsum", "the reel says", "practicai", "thepracticai")

BLOCK_SPEC = """Each chapter is {"title": "...", "blocks": [...]} and each block is ONE of:
  {"type": "text", "text": "2 to 4 sentences; wrap key terms in **double stars**"}
  {"type": "bullets", "items": ["Short lead: one sentence that explains it", ...]}   (3 to 6 items)
  {"type": "code", "language": "python" | "sql" | "bash" | "yaml" | "json",
   "code": "real, runnable code, at most 18 lines, lines under 60 characters",
   "notes": ["Line 2: what it does and why", ...]}   (2 to 5 notes)
  {"type": "table", "header": ["...", "..."], "rows": [["...", "..."], ...]}   (2 or 3 columns, 3 to 6 rows, short cells)
  {"type": "box", "kind": "job" | "tip" | "warn" | "prove", "text": "1 to 3 sentences"}
     job = how it looks at work, tip = what to say in an interview, warn = a common mistake,
     prove = a small exercise the reader can do now
  {"type": "quiz", "items": [{"q": "question", "a": "answer with the reason"}]}   (2 to 5 items)
  {"type": "checklist", "items": ["...", ...]}"""


def _words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", str(text or "")))


def _block_words(b: dict) -> int:
    n = 0
    for k in ("text", "code"):
        n += _words(b.get(k, "")) if k == "text" else 0
    for k in ("items", "notes", "header"):
        for it in b.get(k) or []:
            n += _words(json.dumps(it) if isinstance(it, dict) else it)
    for row in b.get("rows") or []:
        n += sum(_words(c) for c in row)
    return n


def _check_block(b: dict, where: str) -> None:
    t = b.get("type")
    if t not in ("text", "bullets", "code", "table", "box", "quiz", "checklist"):
        raise ValueError(f"{where}: unknown block type {t!r}")
    blob = json.dumps(b).lower()
    for bad in BANNED:
        if bad in blob:
            raise ValueError(f"{where}: remove the phrase {bad!r}")
    if t == "text" and _words(b.get("text")) < 12:
        raise ValueError(f"{where}: a text block needs at least two full sentences")
    if t in ("bullets", "checklist") and len(b.get("items") or []) < 2:
        raise ValueError(f"{where}: give at least 2 items")
    if t == "code":
        code = str(b.get("code") or "").strip("\n")
        if len(code.splitlines()) < 2:
            raise ValueError(f"{where}: code must be at least 2 real lines")
        if len(code.splitlines()) > 22:
            raise ValueError(f"{where}: keep code to 18 lines")
        if str(b.get("language", "")).lower() == "python":
            try:
                compile(code, "<guide>", "exec")
            except SyntaxError as exc:
                raise ValueError(f"{where}: the Python does not compile ({exc.msg}, line {exc.lineno})")
        if len(b.get("notes") or []) < 1:
            raise ValueError(f"{where}: explain the code in notes")
    if t == "table":
        header, rows = b.get("header") or [], b.get("rows") or []
        if not 2 <= len(header) <= 3 or len(rows) < 2:
            raise ValueError(f"{where}: a table needs 2-3 columns and at least 2 rows")
        if any(len(r) != len(header) for r in rows):
            raise ValueError(f"{where}: every table row needs {len(header)} cells")
    if t == "box" and b.get("kind") not in ("job", "tip", "warn", "prove"):
        raise ValueError(f"{where}: box kind must be job, tip, warn or prove")
    if t == "quiz":
        items = b.get("items") or []
        if not items or any(not str(i.get("q", "")).strip() or _words(i.get("a")) < 4 for i in items):
            raise ValueError(f"{where}: every quiz question needs an answer with its reason")


def check_chapters(chapters: list, want: list[str], min_words: int = 300) -> None:
    if not isinstance(chapters, list) or len(chapters) != len(want):
        raise ValueError(f"write exactly {len(want)} chapters: {want}")
    for i, ch in enumerate(chapters):
        where = f"chapter {i + 1} ({ch.get('title', '')!r})"
        blocks = ch.get("blocks") or []
        if len(blocks) < 4:
            raise ValueError(f"{where}: needs at least 4 blocks")
        for j, b in enumerate(blocks):
            _check_block(b, f"{where} block {j + 1}")
        words = sum(_block_words(b) for b in blocks)
        if words < min_words:
            raise ValueError(f"{where}: only {words} words; teach more ({min_words}+ words)")
        if all(b.get("type") == "text" for b in blocks):
            raise ValueError(f"{where}: mix in bullets, a table, code, a box or a quiz")


def check_guide(guide: dict, code_topic: bool = True) -> None:
    chapters = guide.get("chapters") or []
    blocks = [b for ch in chapters for b in ch.get("blocks") or []]
    words = sum(_block_words(b) for b in blocks)
    if len(chapters) < 9:
        raise ValueError(f"only {len(chapters)} chapters; a guide needs 9 or more")
    if words < 3300:
        raise ValueError(f"only {words} words; a ~30 page guide needs 3300 or more")
    codes = sum(b.get("type") == "code" for b in blocks)
    if code_topic and codes < 3:
        raise ValueError(f"only {codes} code blocks; show at least 3 worked code examples")
    quiz = sum(len(b.get("items") or []) for b in blocks if b.get("type") == "quiz")
    if quiz < 6:
        raise ValueError(f"only {quiz} practice questions; give at least 6 with answers")
    if not any(b.get("type") == "table" for b in blocks):
        raise ValueError("add at least one comparison table")


def _label_free(v):
    from .lead_magnet import strip_lesson_labels
    return strip_lesson_labels(v)


def _facts(lesson: dict, script: dict | None) -> str:
    lesson = _label_free(lesson)
    keep = {k: lesson.get(k) for k in ("title", "angle", "objective", "key_points", "scenario", "code_hint",
                                        "topic_title", "subtopic_title", "module_title", "kind")
            if lesson.get(k)}
    narr = [s.get("narration", "") for s in (script or {}).get("scenes", []) if isinstance(s, dict)]
    if narr:
        keep["reel_narration"] = " ".join(n for n in narr if n)[:1500]
    return json.dumps(keep, ensure_ascii=False, indent=1)


def _check_outline(d: dict) -> None:
    chs = d.get("chapters") or []
    if not 10 <= len(chs) <= 14:
        raise ValueError("plan 10 to 14 chapters")
    for c in chs:
        if not 4 <= len(str(c.get("title", ""))) <= 64 or not c.get("goal"):
            raise ValueError("every chapter needs a short title (under 64 characters) and a goal")
    if not 30 <= len(str(d.get("promise", ""))) <= 110:
        raise ValueError("promise must be one line of 30-110 characters")
    chips = d.get("chips") or []
    if not 3 <= len(chips) <= 5 or any(len(str(c)) > 24 for c in chips):
        raise ValueError("give 3-5 chips of at most 24 characters")
    if any(b in json.dumps(d).lower() for b in BANNED):
        raise ValueError("remove filler phrases")


def outline(lesson: dict, script: dict | None, plan: str) -> dict:
    from .pdf_studio import PLANS
    prompt = (
        f"Plan a free study guide (about 30 pages, 10 to 14 chapters) on this lesson:\n{_facts(lesson, script)}\n\n"
        f"Structure for this guide: {PLANS.get(plan, PLANS['course'])}\n\n"
        "Every chapter must teach something new; no chapter repeats another. Use the lesson's key points, and "
        "add what a learner needs to really understand and use it at work (how it works underneath, tools, "
        "examples, pitfalls, trade-offs). Return JSON: {\"promise\": \"one line on what the reader will be able to "
        "do\", \"chips\": [3-5 short topic tags], \"chapters\": [{\"title\": \"short chapter title\", \"goal\": "
        "\"what the reader learns\", \"covers\": [\"2-4 specific things to explain\"]}]}")
    return llm.ask_json(prompt, _check_outline, system=SYSTEM, temperature=0.5)


def write_chapters(lesson: dict, plan_out: dict, batch: list[dict], done_titles: list[str]) -> list[dict]:
    want = [c["title"] for c in batch]
    prompt = (
        f"Lesson:\n{_facts(lesson, None)}\n\nFull chapter plan: "
        f"{json.dumps([c['title'] for c in plan_out['chapters']], ensure_ascii=False)}\n"
        f"Already written: {json.dumps(done_titles, ensure_ascii=False)}\n\n"
        f"Write {'this chapter' if len(batch) == 1 else f'these {len(batch)} chapters'} in full now:\n"
        f"{json.dumps(batch, ensure_ascii=False, indent=1)}\n\n"
        "Each chapter: 350 to 550 words, 5 to 9 blocks, a mix of types. Explain step by step with concrete "
        "examples a learner can picture. Where code helps, show real code and explain it. End most chapters "
        "with a box (prove, tip or warn) or a short quiz.\n\n" +
        ("This guide is for using tools, not coding: use NO code blocks. Teach with numbered steps, real example "
         "prompts written as text, settings to check, tables and checklists.\n\n" if lesson.get("nocode") else "")
        + BLOCK_SPEC +
        f"\n\nReturn JSON: {{\"chapters\": [{len(batch)} chapter(s), titles exactly {json.dumps(want)}]}}")

    def check(d: dict) -> None:
        check_chapters(d.get("chapters"), want)

    return llm.ask_json(prompt, check, system=SYSTEM, temperature=0.55)["chapters"]


def fixed_outline(lesson: dict) -> dict | None:
    """A book whose chapters are already known (a curriculum topic: one chapter
    per lesson, so every reel on the topic is a chapter of the same book)."""
    chs = [c for c in lesson.get("chapters") or [] if isinstance(c, dict) and c.get("title")]
    if len(chs) < 6:
        return None
    chips = [str(c)[:24] for c in (lesson.get("chips") or [])][:5]
    while len(chips) < 3:
        chips.append(["Hands-on", "Interview ready", "Practice"][len(chips)])
    promise = str(lesson.get("promise") or lesson.get("objective") or lesson.get("title"))[:110]
    if len(promise) < 30:
        promise = (promise + " explained step by step, with practice")[:110]
    return {"promise": promise, "chips": chips,
            "chapters": [{"title": str(c["title"])[:64], "goal": c.get("goal") or c["title"],
                          "covers": list(c.get("covers") or [])[:4]} for c in chs[:14]]}


class OutOfTime(RuntimeError):
    pass


def _code_topic(lesson: dict) -> bool:
    if lesson.get("nocode"):
        return False
    text = json.dumps(lesson).lower()
    return not any(w in text for w in ("interview tips", "career", "soft skill", "resume"))


def write(lesson: dict, script: dict | None, plan: str, scope: str | None = None,
          keyword: str | None = None, minutes: float | None = None, stop_after: int | None = None) -> dict:
    """Write and check a whole study guide; raises when it cannot.

    One small model call per chapter (free hosts are slow and cap output per
    minute). With a keyword, progress is saved after every chapter, so a run
    that runs out of time (minutes) resumes where it stopped next time."""
    import time
    t0 = time.time()
    part = (load_partial(keyword) if keyword else None) or {}
    design = part.get("design")
    plan_out = part.get("outline") if part.get("partial") and part.get("plan") == plan else None
    chapters: list[dict] = list(part.get("chapters") or []) if plan_out else []
    prev = budget.current_scope()
    budget.scope(scope or f"{lesson.get('id', 'lesson')}:pdf")
    try:
        if not plan_out:
            plan_out = fixed_outline(lesson) or outline(lesson, script, plan)
        for c in plan_out["chapters"][len(chapters):]:
            if stop_after is not None and len(chapters) >= stop_after:
                return {"partial": True, "plan": plan, "outline": plan_out, "chapters": chapters, "design": design}
            if minutes and time.time() - t0 > minutes * 60:
                raise OutOfTime(f"stopped after {len(chapters)} of {len(plan_out['chapters'])} chapters "
                                f"({minutes} min); the next run resumes")
            chapters += write_chapters(lesson, plan_out, [c], [x["title"] for x in chapters])
            if keyword:
                save_partial(keyword, {"partial": True, "plan": plan, "outline": plan_out,
                                       "chapters": chapters, "design": design})
    finally:
        budget.scope(prev)
    guide = {"plan": plan, "promise": plan_out["promise"], "chips": plan_out["chips"], "chapters": chapters}
    check_guide(guide, _code_topic(lesson))
    return guide


def _cell(c) -> str:
    return re.sub(r"\s+", " ", str(c)).replace("|", "/").strip()


def to_sections(guide: dict) -> list[tuple[str, list[tuple[str, str]]]]:
    """Guide JSON -> pdf_studio blocks [(heading, [(kind, text)])]."""
    out = []
    qn = 0
    for ch in guide.get("chapters") or []:
        items: list[tuple[str, str]] = []
        for b in ch.get("blocks") or []:
            t = b.get("type")
            if t == "text":
                items.append(("p", str(b["text"]).strip()))
            elif t in ("bullets", "checklist"):
                items += [("bullet" if t == "bullets" else "check", str(x).strip()) for x in b["items"]]
            elif t == "code":
                items.append(("code", str(b["code"]).strip("\n")))
                items += [("bullet", str(n).strip()) for n in b.get("notes") or []]
            elif t == "table":
                rows = [b["header"]] + b["rows"]
                items.append(("table", "\n".join(" | ".join(_cell(c) for c in r) for r in rows)))
            elif t == "box":
                items.append((f"box:{b['kind']}", str(b["text"]).strip()))
            elif t == "quiz":
                for it in b["items"]:
                    qn += 1
                    items.append(("q", f"Q{qn} {str(it['q']).strip()}"))
                    items.append(("p", "**Answer:** " + str(it["a"]).strip()))
        out.append((str(ch.get("title", "")).strip(), items))
    return out


def keep_going(lesson: dict) -> tuple[str, list[tuple[str, str]]]:
    """The routing page: real next lessons from our curriculum, and where to follow."""
    lesson = _label_free(lesson)
    items: list[tuple[str, str]] = [
        ("p", "You now have the full picture of **" + str(lesson.get("title", "this topic")).strip() +
         "**. The best way to keep it is to use it once this week and explain it to someone.")]
    try:
        from . import curriculum
        lessons = curriculum.lessons_of(lesson.get("domain") or "")
        ids = [x["id"] for x in lessons]
        i = ids.index(lesson.get("id"))
        nxt = [_label_free(x["title"]) for x in lessons[i + 1:i + 4]]
    except Exception:  # noqa: BLE001 - the page still works without the list
        nxt = []
    if nxt:
        items.append(("p", "Coming up next in this series on @dataaimentor:"))
        items += [("bullet", f"Next {n + 1}: {t}") for n, t in enumerate(nxt)]
    items += [("check", "Save this PDF and set a reminder to redo the practice questions in 7 days."),
              ("check", "Follow @dataaimentor for the next lesson and @dataainews for daily Data & AI news."),
              ("box:prove", "Comment on any of our reels and the matching free guide comes to your DMs.")]
    return ("Keep going", items)


# Full guides are sold on Gumroad (owner, 27 Dec 2026), so their text never goes
# into this public repo: it lives in private/ (git-ignored; the books workflow
# keeps it in an encrypted cache between runs).
def private_dir() -> Path:
    return Path(os.environ.get("BOOKS_PRIVATE_DIR") or (store.ROOT / "private"))


def cache_path(keyword: str) -> Path:
    return private_dir() / "study_guides" / f"{keyword.lower()}.json"


def load_cached(keyword: str) -> dict | None:
    p = cache_path(keyword)
    data = store.read_json(p, {}) if p.exists() else None
    if isinstance(data, dict) and data.get("chapters") and not data.get("partial"):
        return data
    return None


def save(keyword: str, guide: dict) -> None:
    store.write_json(cache_path(keyword), guide)


def load_partial(keyword: str) -> dict | None:
    p = cache_path(keyword)
    data = store.read_json(p, {}) if p.exists() else None
    return data if isinstance(data, dict) and data.get("partial") else None


def save_partial(keyword: str, part: dict) -> None:
    store.write_json(cache_path(keyword), part)
