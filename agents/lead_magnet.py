"""Comment-keyword PDF offer for lesson reels.

Each lesson reel gets a SPECIFIC keyword derived from its own title/topic
(e.g. "ETL vs ELT Paradigm Shift" -> ETL) and a per-reel PDF built for that
lesson, hosted at https://dataaimentor.github.io/guides/reel-<keyword>.pdf
(docs/reel-<keyword>.pdf in this repo). The caption's first line is:

    Comment ETL and I'll DM you the free 30-page ETL vs ELT Paradigm Shift Guide PDF.
    (prefixed with the book emoji in the actual caption)

Delivery + follow gate live in dataaimentor-content-platform, NOT here:
this repo has no poller and sends no DMs. Its poller resolves
reel-<keyword>.pdf by that URL pattern (generic catalog guides below are
fallback only when the per-reel PDF is not yet live) and, with
FOLLOW_GATE=true (default there), sends an access-prompt private reply with
NO PDF link; the tap opens the messaging window + profile consent, follow
status is checked (not-following loops, unavailable falls back to
ask-once-then-deliver), and only then is this lesson's PDF DM'd.
FOLLOW_GATE=false there is the only direct-PDF path. See COMMENT_TO_DM.md.
The recap narration also speaks the CTA (spoken_cta below) with the same
keyword as the caption.
state/lead_magnets.json is the registry of issued keywords
(lesson_id -> offer); it keeps a lesson's keyword stable across
produce/publish and prevents collisions between lessons.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDLE = "@dataaimentor"
# Follow-gate ownership (COMMENT_TO_DM.md): gate + DM sending are in
# dataaimentor-content-platform (FOLLOW_GATE default true); guides only
# guarantees caption keyword line 1 + spoken recap CTA + the PDF file.
FOLLOW_GATE_OWNER_REPO = "dataaimentor-content-platform"
FOLLOW_GATE_DEFAULT = True
REEL_PAGES = 30  # cover + contents + 28 content pages; caption states this count
PAGES_URL = "https://dataaimentor.github.io/guides"

# Generic fallback catalog: (keyword, exact catalog title, pdf file in docs/, topic terms).
GUIDES: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("SPARK", "Apache Spark and PySpark", "guide-2026-12-02-apache-spark.pdf",
     ("spark", "pyspark", "shuffle", "repartition", "coalesce")),
    ("LAKEHOUSE", "Databricks Lakehouse Guide", "guide-2026-12-02-databricks-lakehouse.pdf",
     ("databricks", "delta", "lakehouse", "medallion", "unity catalog", "liquid clustering")),
    ("SQL", "SQL for Data Engineers", "guide-2026-12-01-sql.pdf",
     ("sql", "join", "row_number", "window function", "query plan", "index")),
    ("RAG", "RAG Engineering Masterclass", "guide-2026-12-04-rag.pdf",
     ("rag", "retrieval", "rerank", "chunking", "graphrag", "grounding")),
    ("VECTOR", "Vector Databases Guide", "guide-2026-12-04-vector-databases.pdf",
     ("vector", "embedding", "hnsw", "semantic search")),
    ("KAFKA", "Kafka and Real Time Streaming", "guide-2026-12-03-kafka-streaming.pdf",
     ("kafka", "streaming", "cdc", "change data capture", "debezium", "consumer lag")),
    ("AIRFLOW", "Apache Airflow Orchestration", "guide-2026-12-03-airflow.pdf",
     ("airflow", "dag", "orchestration", "scheduling")),
    ("DBT", "dbt Analytics Engineering", "guide-2026-12-03-dbt.pdf",
     ("dbt", "analytics engineering")),
    ("PYTHON", "Python for Data Engineers", "guide-2026-12-02-python-data.pdf",
     ("python", "pandas", "polars")),
    ("MCP", "MCP and Agent Tools Guide", "guide-2026-11-30-mcp-tools.pdf",
     ("mcp", "model context protocol", "function calling", "tool calling")),
    ("AGENTS", "Agentic AI Roadmap", "guide-2026-11-29-agentic-ai.pdf",
     ("agent", "agentic", "planner", "handoff")),
    ("LLM", "Generative AI and LLM Engineering", "guide-2026-11-29-generative-ai-llm.pdf",
     ("llm", "prompt", "token", "fine-tuning", "quantization", "hallucinate")),
    ("MLOPS", "MLOps and LLMOps Roadmap", "guide-2026-12-04-mlops-llmops.pdf",
     ("mlops", "llmops", "observability", "drift", "evals")),
    ("ML", "Machine Learning Roadmap", "guide-2026-12-05-machine-learning.pdf",
     ("machine learning", "model training", "overfitting")),
    ("MODEL", "Data Modelling Masterclass", "guide-2026-11-30-data-modelling.pdf",
     ("data modelling", "data modeling", "star schema", "snowflake schema", "dimension",
      "surrogate", "normalisation", "normalization", "relational vs nosql", "nosql")),
    ("CLEAN", "Data Preparation Playbook", "guide-2026-12-01-data-preparation.pdf",
     ("data quality", "data preparation", "cleaning", "deduplicate", "null handling")),
    # New guide built for the core-data-formats / data-storage-basics lessons, which
    # previously had no matching PDF. Needs a matching catalog entry in
    # dataaimentor-content-platform config/lead_magnets.json (keyword FORMATS).
    ("FORMATS", "Data Formats and Storage Guide", "guide-2026-12-18-data-formats-storage.pdf",
     ("data format", "parquet", "avro", "csv", "json", "columnar", "object storage",
      "storage basics", "file format", "compression", "partitioning", "small files")),
    ("AIDATA", "AI Data Engineering Roadmap", "guide-2026-11-29-ai-data-engineering.pdf",
     ("ai data engineering", "feature store")),
    ("AIENG", "AI Engineering Roadmap", "guide-2026-11-29-ai-engineering.pdf",
     ("ai engineer", "ai engineering")),
]

DEFAULT = ("ROADMAP", "Data Engineering Roadmap", "guide-2026-11-30-data-engineering.pdf")

RESERVED_KEYWORDS = {g[0] for g in GUIDES} | {DEFAULT[0]}

_CTA_RE = re.compile(r"(?i)\bcomment\s+['\"‘’“”]?([A-Z][A-Z0-9]{1,14})\b")

# Headings only, never "Lesson 21:" style labels in anything visible,
# spoken, captioned or printed. Internal lesson numbering stays internal.
_LESSON_OF_LINE_RE = re.compile(r"(?im)^[ \t]*lesson\s+#?\d+\s+of\s+.+?[.!]?[ \t]*$\n?")
_LESSON_LABEL_RE = re.compile(r"(?i)\blesson\s+#?\d+\s*(?:[:\-–—·|,]\s*)?")


def strip_lesson_label(text):
    """Remove 'Lesson 21:' / 'Lesson 21 of X' labels, keeping the heading.

    'Lesson 21: Data Engineering Overview' -> 'Data Engineering Overview'.
    Non-strings pass through unchanged so callers can apply it recursively.
    """
    if not isinstance(text, str):
        return text
    out = _LESSON_OF_LINE_RE.sub("", text)
    out = _LESSON_LABEL_RE.sub("", out)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r" +([,.;:!?])", r"\1", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    stripped = out.strip(" \t-–—·|")
    leading = re.match(r"[ \t]*", text).group(0)
    return leading + stripped if leading and stripped else stripped


def strip_lesson_labels(value):
    """strip_lesson_label over every string in a nested dict/list/tuple."""
    if isinstance(value, str):
        return strip_lesson_label(value)
    if isinstance(value, dict):
        return {k: strip_lesson_labels(v) for k, v in value.items()}
    if isinstance(value, list):
        return [strip_lesson_labels(v) for v in value]
    if isinstance(value, tuple):
        return tuple(strip_lesson_labels(v) for v in value)
    return value

# Words that say nothing specific about a lesson; stripped before deriving.
_STOP = {
    "the", "a", "an", "and", "or", "vs", "versus", "with", "without", "for", "to", "of", "in",
    "on", "at", "by", "from", "into", "your", "you", "youre", "why", "how", "what", "when",
    "is", "are", "be", "it", "its", "this", "that", "than", "then", "not", "no", "do", "does",
    "adding", "using", "use", "used", "wrong", "way", "ways", "think", "again", "paradigm",
    "shift", "introduction", "intro", "overview", "basics", "basic", "fundamentals",
    "fundamental", "guide", "masterclass", "roadmap", "lesson", "explained", "complete",
    "ultimate", "essential", "essentials", "modern", "best", "practices", "practice", "deep",
    "dive", "data", "engineering", "engineer", "engineers", "cheaper", "really", "just",
    "more", "most", "every", "all", "one", "two", "first", "new", "get", "getting", "make",
    "makes", "made", "vs.", "part", "step", "steps", "tips", "tricks", "secret", "secrets",
}


def guide_for_lesson(lesson: dict) -> tuple[str, str, str]:
    """Generic fallback (keyword, title, pdf file); Data Engineering Roadmap by default."""
    text = " ".join(str(lesson.get(k, "")) for k in
                    ("title", "topic_title", "topic", "domain", "id")).lower()
    for keyword, title, pdf, terms in GUIDES:
        if any(re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", text) for term in terms):
            return keyword, title, pdf
    return DEFAULT


def _tokens(text: str) -> list[tuple[str, bool]]:
    """(WORD, was_acronym) tokens from a title, stopwords/generic words removed."""
    out = []
    for raw in re.findall(r"[A-Za-z][A-Za-z0-9]*", str(text or "")):
        word = raw.upper()
        if raw.lower() in _STOP or len(word) < 3:
            continue
        out.append((word, raw.isupper() and 3 <= len(raw) <= 4))  # ETL/SQL/CDC, not COUNT
    return out


def derive_keyword(lesson: dict, used: set[str] | None = None) -> str | None:
    """Specific 3-12 char uppercase keyword for this lesson, or None.

    Deterministic from the title (then topic/subtopic): a leading acronym
    wins (ETL vs ELT -> ETL); otherwise the first distinctive word, combined
    with the next when that stays readable (Delta MERGE -> DELTAMERGE,
    Schema Evolution -> SCHEMA). Reserved generic keywords and keywords in
    ``used`` (already issued to other lessons) are avoided by combining with
    the next distinctive word, then by a digit suffix (ETL2).
    """
    used = {u.upper() for u in (used or set())} | RESERVED_KEYWORDS
    toks: list[tuple[str, bool]] = []
    for key in ("title", "topic_title", "subtopic_title", "topic"):
        toks = _tokens(strip_lesson_label(lesson.get(key, "")))
        if toks:
            break
    if not toks:
        return None
    words = [w for w, _ in toks]
    candidates: list[str] = []
    if toks[0][1]:  # leading acronym, e.g. ETL / SQL / CDC
        candidates.append(words[0])
        if len(words) > 1:
            candidates.append((words[0] + words[1])[:12])
    if len(words) > 1 and len(words[0]) <= 7 and len(words[0]) + len(words[1]) <= 12:
        candidates.append(words[0] + words[1])
    candidates.append(words[0][:12])
    if len(words) > 1:
        candidates.append(words[1][:12])  # e.g. SPARK (reserved) -> STRUCTURED
        if len(words[0]) + len(words[1]) <= 12:
            candidates.append(words[0] + words[1])
    seen: list[str] = []
    for cand in candidates:
        if 3 <= len(cand) <= 12 and cand not in seen:
            seen.append(cand)
    for cand in seen:
        if cand not in used:
            return cand
    base = seen[0][:11]
    for n in range(2, 100):
        if f"{base}{n}" not in used:
            return f"{base}{n}"
    return None


def _lesson_id(lesson: dict) -> str:
    return str(lesson.get("id") or lesson.get("lesson_id") or "")


def reel_offer(lesson: dict, registry: dict | None = None) -> dict:
    """The offer for a lesson: {keyword, title, pdf, pages, lesson_id, specific}.

    A registry entry for this lesson wins (stability across produce/publish);
    otherwise a specific keyword is derived avoiding reserved + registered
    keywords. Only when derivation fails does the generic catalog apply.
    """
    registry = registry or {}
    lid = _lesson_id(lesson)
    if lid and isinstance(registry.get(lid), dict) and registry[lid].get("keyword"):
        offer = dict(registry[lid])
        offer.setdefault("lesson_id", lid)
        offer.setdefault("specific", True)
        offer["title"] = strip_lesson_label(offer.get("title", ""))
        return offer
    used = {str(v.get("keyword", "")).upper() for k, v in registry.items()
            if k != lid and isinstance(v, dict)}
    keyword = derive_keyword(lesson, used)
    title = strip_lesson_label(str(lesson.get("title") or "").strip())
    if keyword and title:
        return {"keyword": keyword, "title": f"{title} Guide",
                "pdf": f"reel-{keyword.lower()}.pdf", "pages": REEL_PAGES,
                "lesson_id": lid, "specific": True}
    return generic_offer(lesson)


def generic_offer(lesson: dict) -> dict:
    """Generic catalog offer (keyword/title/PDF that already exists in docs/).

    Fallback when a specific per-reel PDF cannot be generated/verified:
    caption, DM keyword and PDF then all point at the catalog guide instead
    of silently promising a specific PDF that is not there.
    """
    kw, guide_title, pdf = guide_for_lesson(lesson)
    return {"keyword": kw, "title": guide_title, "pdf": pdf,
            "pages": 31 if kw == "FORMATS" else 20,
            "lesson_id": _lesson_id(lesson), "specific": False}


def caption_cta(lesson: dict, offer: dict | None = None) -> str:
    # Any comment gets the PDF (owner, 27 Dec 2026); the keyword stays so the DM poller knows which PDF.
    offer = offer or reel_offer(lesson)
    return (f"📘 Comment {offer['keyword']} (any word works) and I'll DM you the free "
            f"{offer['pages']}-page {strip_lesson_label(offer['title'])} PDF.")


def with_caption_cta(caption: str, lesson: dict, offer: dict | None = None) -> str:
    """Put the single comment-keyword CTA on the caption's first line.

    First line = visible in the feed without expanding the caption. An
    existing ask for this lesson's specific keyword is kept verbatim and
    moved to the top; a generic/stale ask (ROADMAP, SPARK, ...) is replaced
    by the specific one, so buffered reels pick up their per-reel keyword at
    publish time. Idempotent: applying it twice changes nothing.
    """
    offer = offer or reel_offer(lesson)
    lines = strip_lesson_label(caption).strip().splitlines()
    kept, existing = [], None
    for ln in lines:
        m = _CTA_RE.search(ln)
        if m:
            if existing is None and m.group(1).upper() == offer["keyword"].upper():
                existing = strip_lesson_label(ln.strip())
            continue  # drop every other/stale ask: exactly one CTA survives
        kept.append(ln)
    cta = existing or caption_cta(lesson, offer)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(kept).strip())
    return f"{cta}\n\n{body}" if body else cta


# --- spoken CTA (recap narration) ------------------------------------------

def spoken_cta(lesson: dict, offer: dict | None = None) -> str:
    """Exact recap sentence: any comment gets the free PDF (owner, 27 Dec 2026), + follow."""
    return f"Comment any word for the free PDF guide, and follow {HANDLE}."


def has_spoken_cta(text: str, lesson: dict, offer: dict | None = None) -> bool:
    t = str(text or "").lower()
    return bool(re.search(r"\bcomment any word\b", t) and "free pdf" in t and "follow" in t and HANDLE in t)


def ensure_spoken_cta(script: dict, lesson: dict,
                      offer: dict | None = None) -> bool:
    """Append the spoken CTA to the recap narration if missing/wrong keyword.

    Deterministic enforcement behind the scriptwriter prompt: every lesson
    reel ends by saying comment KEYWORD for the free PDF + follow handle,
    with the keyword matching that lesson's caption offer. Idempotent.
    Returns True when narration was changed.
    """
    scenes = script.get("scenes") or []
    recap = next((s for s in reversed(scenes)
                  if isinstance(s, dict) and s.get("type") == "recap"), None)
    if recap is None:
        return False
    narration = str(recap.get("narration") or "").strip()
    if has_spoken_cta(narration, lesson, offer):
        return False
    # Drop a stale/wrong-keyword comment ask sentence, keep the takeaways.
    kept = [sent.strip() for sent in re.split(r"(?<=[.!?])\s+", narration)
            if sent.strip() and not re.search(r"(?i)\bcomment\s+[A-Z][A-Z0-9]{1,14}\b", sent)]
    recap["narration"] = " ".join([*kept, spoken_cta(lesson, offer)])
    return True


# --- keyword registry (state/lead_magnets.json) ---------------------------

def load_registry(state_dir: Path | None = None) -> dict:
    path = (Path(state_dir) if state_dir else ROOT / "state") / "lead_magnets.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def preview_register(offer: dict, lesson: dict | None = None,
                     state_dir: Path | None = None,
                     allow_rename: bool = True) -> dict:
    """The offer register_offer would return, without writing the registry.

    Collision handling: a specific keyword already issued to another lesson
    (parallel produce jobs can derive the same keyword) is renamed only when
    allow_rename. Once the spoken CTA is baked into a produced reel the
    keyword must never change, so collect/publish pass allow_rename=False
    for baked offers: the original keyword is kept (caption == spoken ==
    DM keyword) and the other lesson's registry entry is left untouched.
    """
    registry = load_registry(state_dir)
    lid = offer.get("lesson_id") or _lesson_id(lesson or {})
    if offer.get("specific") is False:
        return dict(offer)  # generic catalog offers are never registered
    if lid and isinstance(registry.get(lid), dict) and registry[lid].get("keyword"):
        entry = registry[lid]
        if allow_rename or entry["keyword"].upper() == str(offer.get("keyword", "")).upper():
            return {**entry, "lesson_id": lid, "specific": True}
        return dict(offer)  # baked keyword wins over a divergent registry entry
    used = {str(v.get("keyword", "")).upper() for k, v in registry.items()
            if k != lid and isinstance(v, dict)}
    offer = dict(offer)
    if offer.get("specific") and offer["keyword"].upper() in used | RESERVED_KEYWORDS:
        if not allow_rename:
            return offer
        alt = derive_keyword(lesson or {"title": offer.get("title", "")}, used)
        if alt:
            offer["keyword"] = alt
            offer["pdf"] = f"reel-{alt.lower()}.pdf"
    return offer


def register_offer(offer: dict, lesson: dict | None = None,
                   state_dir: Path | None = None,
                   allow_rename: bool = True) -> dict:
    """Record an offer in the registry (see preview_register for collision
    and baked-keyword rules). Returns the final offer; raises OSError if the
    registry cannot be written. A baked keyword that collides with another
    lesson's is kept but not registered, so it cannot steal that entry."""
    state = Path(state_dir) if state_dir else ROOT / "state"
    registry = load_registry(state)
    lid = offer.get("lesson_id") or _lesson_id(lesson or {})
    final = preview_register(offer, lesson, state, allow_rename=allow_rename)
    if final.get("specific") is False or not lid:
        return final
    owner = next((k for k, v in registry.items()
                  if isinstance(v, dict)
                  and str(v.get("keyword", "")).upper() == final["keyword"].upper()), None)
    if owner is not None and owner != lid:
        return final  # baked keyword kept; registry entry stays with its owner
    registry[lid] = {k: final[k] for k in ("keyword", "title", "pdf", "pages")
                     if k in final}
    state.mkdir(parents=True, exist_ok=True)
    (state / "lead_magnets.json").write_text(
        json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return final


# --- per-reel PDF ----------------------------------------------------------
# Stdlib-only plain-ASCII PDF (same approach as scripts/build_lead_magnet_pdf.py)
# so the file stays valid UTF-8 and can be pushed through text-only tooling.

def _ascii(text: str) -> str:
    text = str(text or "")
    for a, b in (("×", "x"), ("‑", "-"), ("–", "-"), ("—", "-"), ("‘", "'"),
                 ("’", "'"), ("“", '"'), ("”", '"'), ("…", "..."), ("→", "->"),
                 ("•", "-"), ("📘", ""), ("\u202f", " "), ("\xa0", " ")):
        text = text.replace(a, b)
    return text.encode("ascii", "ignore").decode("ascii").strip()


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(s: str, width: int = 92) -> list[str]:
    out, line = [], ""
    for word in s.split():
        if len(line) + len(word) + 1 > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        out.append(line)
    return out


def _page_stream(title: str, lines: list[str], footer: str, logo: bool = False) -> str:
    parts = ["BT /F1 19 Tf 56 760 Td (%s) Tj ET" % _esc(_ascii(title)[:64])]
    if logo:  # small logo top right and an accent rule under the heading
        parts += ["q 30 0 0 30 526 750 cm /Logo Do Q",
                  "0.557 0.471 1.0 rg 56 744 60 3 re f 0 0 0 rg"]
    y = 714
    for raw in lines:
        for ln in _wrap(_ascii(raw)):
            if y < 64:
                break
            parts.append("BT /F1 11.5 Tf 56 %d Td (%s) Tj ET" % (y, _esc(ln)))
            y -= 17
        y -= 8
    parts.append("BT /F1 9 Tf 56 40 Td (%s) Tj ET" % _esc(_ascii(footer)[:110]))
    return "\n".join(parts)


LOGO = ROOT / "assets" / "logo.png"
FOLLOW_ACCOUNTS = [  # owner (25 Dec 2026): every book links our accounts on its last page
    ("@dataaimentor", "Instagram, Facebook and Threads - tap to follow", "https://www.instagram.com/dataaimentor/"),
    ("@dataainews", "Daily Data & AI news on Instagram - tap to follow", "https://www.instagram.com/dataainews/"),
]
FOLLOW_LINE = "Follow our accounts"
BRAND_MARK = "BRAND logo-cover logo-closing"
NAVY, ACCENT = "0.106 0.090 0.247", "0.557 0.471 1.0"


def _logo_object() -> tuple[bytes, int] | None:
    """Our logo as an RGB image XObject (flattened on white), or None."""
    if not LOGO.exists():
        return None
    import zlib
    from PIL import Image
    im = Image.open(LOGO).convert("RGBA").resize((240, 240))
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bg.paste(im, mask=im.split()[3])
    data = zlib.compress(bg.tobytes(), 9)
    head = (f"<< /Type /XObject /Subtype /Image /Width 240 /Height 240 /ColorSpace /DeviceRGB "
            f"/BitsPerComponent 8 /Filter /FlateDecode /Length {len(data)} >>\nstream\n").encode()
    return head + data + b"\nendstream", 240


def _band(title: str) -> str:
    """Navy band with our logo and name across the top of a page."""
    return "\n".join([f"{NAVY} rg 0 712 612 80 re f",
                      "q 56 0 0 56 40 724 cm /Logo Do Q",
                      "1 1 1 rg BT /F2 18 Tf 108 752 Td (Data AI Mentor) Tj ET",
                      "0.8 0.8 1 rg BT /F1 10 Tf 108 734 Td (Data | AI | Cloud | Career) Tj ET",
                      "0 0 0 rg"])


def _cover_stream(title: str, lines: list[str]) -> str:
    parts = [_band(title), f"{ACCENT} rg 56 520 6 120 re f 0 0 0 rg"]
    y = 610
    for ln in _wrap(_ascii(title), 34)[:3]:
        parts.append("BT /F2 28 Tf 74 %d Td (%s) Tj ET" % (y, _esc(ln))); y -= 36
    y -= 16
    for raw in lines:
        for ln in _wrap(_ascii(raw), 70):
            parts.append("BT /F1 13 Tf 74 %d Td (%s) Tj ET" % (y, _esc(ln))); y -= 20
        y -= 6
    parts.append(f"{NAVY} rg 56 96 500 70 re f 1 1 1 rg")
    parts.append("BT /F2 11 Tf 76 144 Td (%s) Tj ET" % _esc(FOLLOW_LINE.upper()))
    parts.append("BT /F2 15 Tf 76 118 Td (@dataaimentor   @dataainews) Tj ET 0 0 0 rg")
    return "\n".join(parts)


def _closing_stream(title: str, lines: list[str], footer: str) -> str:
    parts = [f"{NAVY} rg 0 0 612 792 re f", "q 150 0 0 150 231 560 cm /Logo Do Q",
             "1 1 1 rg BT /F2 24 Tf 56 510 Td (%s) Tj ET" % _esc(_ascii(title)[:40])]
    y = 478
    for raw in lines:
        for ln in _wrap(_ascii(raw), 80):
            if y < 300:
                break
            parts.append("0.85 0.85 1 rg BT /F1 11 Tf 56 %d Td (%s) Tj ET" % (y, _esc(ln))); y -= 16
        y -= 4
    parts.append(f"0.18 0.16 0.38 rg 56 96 500 180 re f")
    parts.append(f"{ACCENT} rg BT /F2 12 Tf 76 250 Td (%s) Tj ET" % _esc(FOLLOW_LINE.upper()))
    for i, (handle, where, _) in enumerate(FOLLOW_ACCOUNTS):
        yy = 212 - i * 60
        parts.append("1 1 1 rg BT /F2 20 Tf 76 %d Td (%s) Tj ET" % (yy, _esc(handle)))
        parts.append("0.8 0.8 1 rg BT /F1 11 Tf 76 %d Td (%s) Tj ET" % (yy - 18, _esc(_ascii(where))))
    parts.append("0.8 0.8 1 rg BT /F1 9 Tf 56 40 Td (%s) Tj ET 0 0 0 rg" % _esc(_ascii(footer)[:110]))
    return "\n".join(parts)


def build_pdf(title: str, subtitle: str, content_pages: list[tuple[str, list[str]]],
              keyword: str) -> bytes:
    """Cover + contents + content_pages as a valid PDF (bytes).

    Owner's rule (25 Dec 2026) for every book: our logo on the cover, and on
    the last page our logo, clickable links to our Instagram accounts and a
    follow line. The last content page is drawn as that closing page."""
    cover_lines = [subtitle, "", f"Comment {keyword} on the Data AI Mentor reel and this "
                   "guide is sent to your DMs."]
    pages = [(title, cover_lines),
             ("Contents", [f"{i + 3}. {h}" for i, (h, _) in enumerate(content_pages)])]
    pages += [(h, list(body)) for h, body in content_pages]
    objects: list = []

    def add(body) -> int:
        objects.append(body)
        return len(objects)

    font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    bold = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    logo = _logo_object()
    logo_id = add(logo[0]) if logo else None
    xobj = f" /XObject << /Logo {logo_id} 0 R >>" if logo_id else ""
    page_ids = []
    last = len(pages) - 1
    for i, (page_title, lines) in enumerate(pages):
        footer = f"{title} - page {i + 1} of {len(pages)} - @dataaimentor"
        annots = ""
        if i == 0 and logo_id:
            stream = _cover_stream(page_title, lines)
            annots = f" /Annots [{add(_link(56, 96, 500, 70, FOLLOW_ACCOUNTS[0][2]))} 0 R]"
        elif i == last and logo_id:
            stream = _closing_stream(page_title, lines, footer)
            ids = [add(_link(56, 186 - n * 60, 500, 56, url)) for n, (_, _, url) in enumerate(FOLLOW_ACCOUNTS)]
            annots = " /Annots [" + " ".join(f"{a} 0 R" for a in ids) + "]"
        else:
            stream = _page_stream(page_title, lines, footer, logo=bool(logo_id))
        content = add(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        page_ids.append(add(
            f"<< /Type /Page /Parent PAGES /MediaBox [0 0 612 792] /Contents {content} 0 R{annots} "
            f"/Resources << /Font << /F1 {font} 0 R /F2 {bold} 0 R >>{xobj} >> >>"))
    kids = " ".join(f"{p} 0 R" for p in page_ids)
    pages_id = add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>")
    catalog = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")
    info = add(f"<< /Title (Data AI Mentor) /Keywords ({BRAND_MARK if logo_id else ''}) >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        if isinstance(body, bytes):
            out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
        else:
            out += f"{i} 0 obj\n{body.replace('PAGES', str(pages_id) + ' 0 R')}\nendobj\n".encode("ascii")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root {catalog} 0 R /Info {info} 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    return bytes(out)


def _link(x: float, y: float, w: float, h: float, url: str) -> str:
    return (f"<< /Type /Annot /Subtype /Link /Border [0 0 0] /Rect [{x} {y} {x + w} {y + h}] "
            f"/A << /S /URI /URI ({url}) >> >>")


def brand_problems(data: bytes) -> list[str]:
    """What a PDF misses of the owner's brand rule (empty when it has it all)."""
    probs = []
    for handle, _, url in FOLLOW_ACCOUNTS:
        if f"/URI ({url})".encode() not in data:
            probs.append(f"no clickable link to {handle}")
    if BRAND_MARK.encode() not in data:
        probs.append("logo missing on the cover or the last page")
    if FOLLOW_LINE.upper().encode() not in data:
        probs.append("no follow line")
    return probs


def pdf_page_count(data: bytes) -> int:
    return len(re.findall(rb"/Type /Page[^s]", data))


def reel_pdf_pages(lesson: dict, script: dict | None = None) -> list[tuple[str, list[str]]]:
    """28 structured content pages built from the lesson itself: its angle,
    key points, scenario/code hint and (when available) the reel script.
    Templates only frame that material - no invented statistics."""
    script = script or {}
    title = _ascii(strip_lesson_label(lesson.get("title") or "") or "Data Engineering")
    topic = _ascii(strip_lesson_label(lesson.get("topic_title") or lesson.get("topic") or "") or "Data Engineering")
    angle = _ascii(strip_lesson_label(lesson.get("angle") or lesson.get("objective") or "") or
                   f"Why {title} matters in production data systems")
    key_points = [_ascii(strip_lesson_label(k)) for k in (lesson.get("key_points") or []) if _ascii(k)]
    narration = [_ascii(strip_lesson_label(s.get("narration", ""))) for s in script.get("scenes", [])
                 if isinstance(s, dict) and _ascii(s.get("narration", ""))]
    caption = _ascii(strip_lesson_label(script.get("caption") or lesson.get("caption") or ""))
    scenario = _ascii(strip_lesson_label(lesson.get("scenario") or ""))
    code = [ln.rstrip() for ln in str(lesson.get("code_hint") or "").splitlines()
            if ln.strip() and ln.strip() != "python"]
    if not key_points:
        key_points = [angle, f"The core trade-offs behind {title}",
                      f"How {title} shows up in real pipelines"]
    kp = key_points + [f"Applying {title} end to end"] * max(0, 4 - len(key_points))

    pages: list[tuple[str, list[str]]] = [
        (f"Why {title} matters", [
            angle + ".",
            f"This guide expands the @dataaimentor reel on {title} ({topic}) into a "
            "working reference: the concept, a worked example, the mistakes that "
            "hurt in production, and the interview answers that show judgement.",
            "- Read it once for the mental model, then use the checklists at work.",
            "- Every claim here traces back to the lesson; test it on your own data.",
            "The goal is not memorising definitions. It is making the right call "
            "under real constraints: latency, cost, correctness and team size."]),
        ("The core idea in one page", [
            f"{title}, in short:"] + [f"- {k}" for k in key_points] + [
            "Hold those points together and the rest of this guide is detail: "
            "when each point bites, how to implement it, and how to prove it works."]),
    ]
    for i, point in enumerate(kp[:4]):
        pages.append((f"Key point {i + 1}: {point[:52]}", [
            point + ".",
            "Why it matters: this is where designs quietly succeed or fail. "
            "Small choices here compound into cost, latency and correctness "
            "differences that are expensive to reverse later.",
            "- State the assumption behind this point for your own system.",
            "- Find one place in your current pipeline where it applies.",
            "- Decide what you would measure to prove it is working.",
            "In interviews, name this point, give a concrete example, then state "
            "the trade-off. That order signals senior judgement."]))
    pages += [
        ("How it works, step by step", [
            f"A practical sequence for {title}:",
            "1. Define the input contract: source, schema, freshness and owner.",
            "2. Land or read the data in a form you can replay and audit.",
            "3. Apply the transformation with explicit, testable rules.",
            "4. Validate: row counts, key uniqueness, null and range checks.",
            "5. Publish to a governed table with lineage and a freshness SLA.",
            "6. Monitor volume, schema drift and cost per run; alert on change.",
            "Skipping step 2 or 4 is how silent data loss enters a platform."]),
        ("Worked example", [
            scenario or (f"Take a team hitting the limits that {title} addresses. "
                         "They map the current flow, find where copies, latency or "
                         "manual fixes accumulate, and redesign around the key "
                         "points in this guide."),
            "- Before: implicit rules, hard-to-replay steps, surprises downstream.",
            "- After: explicit contract, replayable inputs, checks before publish.",
            "- Result to aim for: fewer moving parts and failures that announce "
            "themselves instead of corrupting a dashboard.",
            "Reproduce this on a small dataset first; scale only after the "
            "checks pass on data you can inspect by hand."]),
        ("Code and query patterns", (
            ["From the lesson:"] + code[:14] if code else [
                f"Patterns that recur around {title}:",
                "- Make transforms idempotent: re-running a batch must not "
                "duplicate rows (merge/upsert on a stable key).",
                "- Parameterise dates and partitions; never hard-code a run day.",
                "- Keep raw inputs immutable; derive everything else.",
                "- Log rows in, rows out and rows rejected on every run.",
                "Idempotency plus replayability turns incidents into re-runs."]) + [
            "Review code for these properties before reviewing it for style."]),
        ("Architecture decisions", [
            f"Where {title} sits in the stack decides who owns it and what it costs.",
            "- Put compute next to the data it scans most; movement is the tax.",
            "- Separate raw, curated and serving layers; each has one job.",
            "- Prefer boring, managed services for undifferentiated work.",
            "- Design for the failure you will actually get: late files, schema "
            "drift, duplicate deliveries and partial writes.",
            "Write the decision and its rejected alternative down; future you "
            "will ask why."]),
        ("Trade-offs, honestly", [
            "Every option here trades latency, cost, complexity and correctness.",
            "- Faster usually means more compute, more copies or weaker checks.",
            "- Cheaper usually means batching, pruning and accepting delay.",
            "- Simpler usually means giving up a flexibility you may not need.",
            f"For {title}, state your priority order before choosing tools; "
            "the tools follow from it, not the other way round."]),
        ("Decision framework", [
            "Ask, in order:",
            "1. What freshness does the consumer actually need?",
            "2. What volume and growth rate must this survive?",
            "3. What breaks if a run is late, duplicated or wrong?",
            "4. Who owns the contract when the source changes?",
            "5. What does one run cost, and who sees that number?",
            "If you cannot answer 3 and 4, you are not ready to build it yet."]),
        ("Common mistakes", [
            "- Copying a pattern from a blog without its constraints.",
            "- Transforming data before landing it raw, so bugs cannot be replayed.",
            "- Letting schema inference decide types in production.",
            "- No idempotency: a retry silently doubles the data.",
            "- Optimising compute while ignoring storage copies and scan cost.",
            "- Shipping without a freshness check anyone actually watches.",
            "Each is cheap to prevent at design time and expensive to unwind."]),
        ("Production checklist", [
            "- Input contract documented and versioned.",
            "- Raw data landed immutably and replayable.",
            "- Transforms idempotent and parameterised by run date.",
            "- Data quality checks gate the publish step.",
            "- Lineage from source to serving table is visible.",
            "- Cost and volume per run are logged and reviewed.",
            "- Runbook covers late, duplicate and malformed inputs."]),
        ("Data quality and contracts", [
            "A contract is cheaper than a cleanup job every week.",
            "- Version the schema; additive optional fields are compatible, "
            "removals and retypes are breaking changes.",
            "- Validate at ingestion; quarantine failures with the raw payload.",
            "- Test uniqueness, referential integrity and freshness in CI/CD.",
            "- Announce breaking changes before producers ship them.",
            "Consumers should learn about changes from you, not from an error."]),
        ("Cost and performance", [
            "- Measure bytes scanned and copies stored, not just seconds.",
            "- Prune partitions and columns before reaching for bigger compute.",
            "- Compact small files; listing thousands of objects is a real cost.",
            "- Cache only what is re-read within the same job.",
            "- Tag datasets by owner so cost has a name attached.",
            "The cheapest byte is the one you never wrote or scanned."]),
        ("Security and governance", [
            "- Classify data at landing; PII needs masking before analytics zones.",
            "- Least-privilege access per layer: raw is not for everyone.",
            "- Retention and deletion must work per record where law requires it.",
            "- Audit who read what; lineage doubles as evidence.",
            "Governance designed in beats governance bolted on after an incident."]),
        ("Testing your pipeline", [
            "- Unit-test transforms on small, hand-checkable fixtures.",
            "- Contract-test producers: schema compatibility in CI.",
            "- Reconcile row counts and checksums against the source.",
            "- Test the retry path, not just the happy path.",
            "- Backfill a known day and diff against production output.",
            "If a backfill scares you, the pipeline is not finished."]),
        ("Monitoring and incident playbook", [
            "Watch: freshness, volume vs baseline, reject rate, schema changes, cost.",
            "- Symptom: dashboard stale. Check source arrival, then job status, "
            "then the quality gate - in that order.",
            "- Symptom: numbers doubled. Suspect a non-idempotent retry first.",
            "- Symptom: consumer errors after a deploy. Suspect schema change.",
            "- Quarantine bad records with payloads; never drop them silently.",
            "Write the playbook while calm; follow it while not."]),
        ("Interview questions, part 1", [
            f"Q: Explain {title} to a new engineer.",
            "A: Start from the problem, then the mechanism, then the trade-off. "
            "Use the key points on page 4 as your structure.",
            "Q: When would you NOT use this approach?",
            "A: Name the constraint that flips the decision - scale, latency, "
            "team size or compliance - and what you would do instead.",
            "Specifics from real systems beat textbook definitions every time."]),
        ("Interview questions, part 2", [
            "Q: How do you prove this pipeline is correct?",
            "A: Contracts, quality gates, reconciliation and replayable raw data.",
            "Q: What breaks first at 10x volume?",
            "A: Usually file counts, shuffle/scan cost or a single-threaded step; "
            "say how you would measure before optimising.",
            "Q: How do you handle a breaking source change?",
            "A: Versioned contract, compatibility checks, dual-run, then cut over."]),
        ("Scenario practice", [
            f"Scenario: your team must apply {title} under a deadline, with a "
            "source system that changes without notice.",
            "- Write the input contract and the failure modes first.",
            "- Prototype on one day of real data; inspect rejects by hand.",
            "- Add idempotency and a freshness alert before scaling volume.",
            "- Present the trade-off you chose and the one you rejected.",
            "Practising the explanation is part of practising the engineering."]),
        ("From the reel: narration recap", (
            [f"- {n}" for n in narration[:8]] if narration else
            [f"The reel's argument, condensed: {angle}."] +
            [f"- {k}" for k in key_points]) + [
            caption[:400] if caption else
            "Rewatch the reel after reading this guide; the hook will land "
            "differently once the trade-offs are familiar."]),
        ("Your 7-day practice plan", [
            "Day 1: map a pipeline you know against the core idea (page 4).",
            "Day 2: write the input contract for one source.",
            "Day 3: make one transform idempotent and prove it with a re-run.",
            "Day 4: add quality checks that gate publishing.",
            "Day 5: measure bytes scanned and copies stored; cut one of them.",
            "Day 6: rehearse the interview answers out loud, with examples.",
            "Day 7: write your decision framework for your current project."]),
        ("Glossary", [
            f"- {w}: a term from this lesson; define it in your own words and "
            "attach one example from your systems."
            for w in list(dict.fromkeys(
                re.findall(r"\b[A-Z][A-Za-z]{2,}\b", title + " " + " ".join(key_points))
            ))[:8]] or ["- Contract, lineage, idempotency, freshness: define each "
                       "in your own words with one example."]),
        ("Scaling considerations", [
            "- Find the first bottleneck by measurement: scan volume, file "
            "count, shuffle, or a serial step.",
            "- Partition and cluster by the columns consumers filter on.",
            "- Backpressure beats buffering without limits; shed or defer "
            "load explicitly instead of failing silently.",
            "- Revisit copies: every replica is storage, sync and governance.",
            f"Scale {title} by removing work per record before adding machines."]),
        ("Cheat sheet", [f"- {k}" for k in key_points] + [
            "- Raw first, replayable always; checks before publish.",
            "- State the trade-off before choosing the tool.",
            "- Measure bytes and copies, not just seconds."]),
        ("Recap and next steps", [
            f"You now have the mental model for {title}, a worked pattern, the "
            "mistakes to avoid and the answers interviewers probe for.",
            "- Apply the production checklist to one real pipeline this week.",
            "- Follow @dataaimentor for the next lesson in this series.",
            "- Share this guide with one engineer who is hitting this problem.",
            "Comment on the reel with your use case; the best questions become "
            "future lessons."]),
    ]
    assert len(pages) == REEL_PAGES - 2, len(pages)
    return pages


def read_design(data: bytes) -> dict | None:
    """The design a studio PDF records about itself (no Pillow needed, so the
    collect and publish jobs can check PDFs without installing it)."""
    m = re.search(rb"DESIGN ([a-z]+=[A-Za-z0-9_.-]+(?:;[a-z]+=[A-Za-z0-9_.-]+)*)", data or b"")
    return dict(kv.split("=", 1) for kv in m.group(1).decode().split(";")) if m else None


def _recent_designs(skip_pdf: str = "", n: int = 12) -> list[dict]:
    """Designs of the last n keyword PDFs (read from their own files), oldest first."""
    out = []
    for off in list(load_registry().values())[-(n + 1):]:
        name = (off or {}).get("pdf") or ""
        p = ROOT / "docs" / name
        if not name or name == skip_pdf or not p.exists():
            continue
        d = read_design(p.read_bytes())
        if d:
            out.append(d)
    return out[-n:]


def _category(lesson: dict) -> str:
    dom = str(lesson.get("domain") or "data-engineering").replace("-", " ").title()
    return dom.replace("Ai ", "AI ").replace(" Ai", " AI")


def legacy_reel_pdf(lesson: dict, offer: dict, script: dict | None = None) -> bytes:
    """The old template PDF, only as a stand-in until rebuild-pdfs writes the
    study guide (jobs without a model or Pillow, or a guide that ran out of time)."""
    subtitle = _ascii(strip_lesson_label(lesson.get("angle") or "") or
                      f"A practical guide to {strip_lesson_label(lesson.get('title', '')) or 'this topic'}")
    return build_pdf(strip_lesson_label(offer["title"]), subtitle, reel_pdf_pages(lesson, script), offer["keyword"])


def build_reel_pdf(lesson: dict, offer: dict, script: dict | None = None,
                   minutes: float | None = None, write: bool = True) -> bytes:
    """The keyword PDF: a real ~30 page study guide (study_guide) drawn in a
    design no recent PDF used (pdf_studio). Owner, 27 Dec 2026: like the
    reels, every PDF changes its design, structure, fonts and colours, and it
    must teach something real. Raises when the guide cannot be written; the
    callers then fall back and never promise a missing PDF."""
    from . import pdf_studio, study_guide
    keyword = offer["keyword"]
    title = strip_lesson_label(offer["title"])
    old = ROOT / "docs" / offer.get("pdf", "")
    design = read_design(old.read_bytes()) if offer.get("pdf") and old.exists() else None
    part = study_guide.load_partial(keyword)
    if not design and part and part.get("design"):  # the look the reel already showed
        design = dict(part["design"])
    if not design:  # a new PDF gets a fresh look; a rebuild keeps its own
        design = pdf_studio.pick_design(f"{keyword}|{title}", _recent_designs(offer.get("pdf", "")))
    guide = study_guide.load_cached(keyword)
    if guide or part:  # finish (or reuse) the guide in the plan it was started in
        design["plan"] = (guide or part).get("plan", design.get("plan"))
    if not guide and not write:  # no model in this job: stand-in until rebuild-pdfs
        return legacy_reel_pdf(lesson, offer, script)
    if not guide:
        guide = study_guide.write(lesson, script, design["plan"], scope=f"{lesson.get('id', keyword)}:pdf",
                                  keyword=keyword, minutes=minutes)
        study_guide.save(keyword, guide)
    sections = study_guide.to_sections(guide) + [study_guide.keep_going(lesson)]
    data = pdf_studio.build_study_pdf(title, keyword, sections, design, category=_category(lesson),
                                      chips=guide.get("chips"), promise=guide.get("promise", ""))
    assert not brand_problems(data), brand_problems(data)
    return data


def is_study_pdf(data: bytes) -> bool:
    """True for a PDF built by the study-guide studio (27 Dec 2026 on)."""
    return read_design(data) is not None


def pdf_is_valid(path: Path) -> bool:
    """True when path is a readable PDF with at least one page."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return False
    return data.startswith(b"%PDF-") and pdf_page_count(data) > 0


def ensure_reel_pdf(root: Path, lesson: dict, offer: dict,
                    script: dict | None = None, minutes: float | None = None) -> tuple[Path, int]:
    """Write docs/reel-<keyword>.pdf under root if missing/invalid; return (path, pages).

    A valid study-guide PDF is kept as-is and its actual page count is
    returned so captions stay truthful. With minutes (the produce job), the
    study guide is written within that time; otherwise (collect, publish: no
    model there) a cached guide is drawn, or an existing branded PDF is kept,
    or the old template PDF stands in until rebuild-pdfs replaces it. The
    written file is verified before returning - callers must not promise
    the PDF in a caption unless this returns successfully.
    """
    path = Path(root) / "docs" / offer["pdf"]
    ok_old = pdf_is_valid(path) and not brand_problems(path.read_bytes())
    if ok_old and is_study_pdf(path.read_bytes()):
        return path, pdf_page_count(path.read_bytes())
    # an older PDF without our logo pages and links is rebuilt (owner, 25 Dec 2026),
    # and so is an old template PDF with no real content (owner, 27 Dec 2026)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = build_reel_pdf(lesson, offer, script, minutes=minutes, write=minutes is not None)
    except Exception as exc:  # noqa: BLE001 - keep the reel moving; rebuild-pdfs finishes the guide
        print(f"::warning::study guide for {offer['pdf']} not written yet ({type(exc).__name__}: {exc}); "
              + ("keeping the existing PDF" if ok_old else "using the stand-in PDF until rebuild-pdfs runs"))
        if ok_old:
            return path, pdf_page_count(path.read_bytes())
        data = legacy_reel_pdf(lesson, offer, script)
    if ok_old and not is_study_pdf(data):
        return path, pdf_page_count(path.read_bytes())
    path.write_bytes(data)
    if not pdf_is_valid(path):
        raise OSError(f"generated PDF at {path} failed validation")
    return path, pdf_page_count(data)


def rebuild_pdfs(keywords: list[str] | None = None, minutes: float = 70) -> int:
    """Rewrite keyword PDFs as study guides (owner, 27 Dec 2026). With no
    keywords: the reels waiting in state/ready whose PDF is not a study guide
    yet. Stops starting new work after `minutes`; a half-written guide is
    saved chapter by chapter and resumes next run. Returns how many failed."""
    import time
    from . import curriculum, store
    t0 = time.time()
    reg = load_registry(store.STATE)
    forced = bool(keywords)
    if not keywords:
        keywords = [((store.read_json(p, {}) or {}).get("lead_magnet") or {}).get("keyword", "")
                    for p in sorted((store.STATE / "ready").glob("*.json"))]
    want = {k.strip().upper() for k in keywords if k and k.strip()}
    failed = 0
    for lid, off in reg.items():
        if off.get("keyword", "").upper() not in want:
            continue
        path = ROOT / "docs" / off["pdf"]
        if not forced and path.exists() and is_study_pdf(path.read_bytes()):
            continue
        left = minutes - (time.time() - t0) / 60
        if left < 3:
            print(f"::warning::{off['keyword']}: out of time this run; next run picks it up"); failed += 1
            continue
        dom = lid.split("--")[0]
        lesson = next((x for x in curriculum.lessons_of(dom) if x["id"] == lid), None)
        if not lesson:
            print(f"::warning::{off['keyword']}: lesson {lid} not found"); failed += 1
            continue
        try:
            data = build_reel_pdf(lesson, {**off, "specific": True}, minutes=left)
        except Exception as exc:  # noqa: BLE001 - report and go on with the next one
            print(f"::warning::{off['keyword']}: study guide failed ({type(exc).__name__}: {exc})"); failed += 1
            continue
        path.write_bytes(data)
        off["pages"] = pdf_page_count(data)
        print(f"{off['keyword']}: {path.name}, {off['pages']} pages, {len(data) // 1024} KB")
    store.write_json(store.STATE / "lead_magnets.json", reg)
    return failed


def peek_pages(lesson: dict, offer: dict, script: dict | None, out_dir: Path) -> list[str]:
    """Three real pages of this reel's free PDF (cover, contents, first chapter)
    for the reel's closing card (owner, 27 Dec 2026: show the reward). Writes
    the guide's outline and first chapter now, in the PDF's own design; the
    rest is finished by the PDF rebuild workflow with the same outline and look.
    Returns [] when it cannot (the card then shows the question alone)."""
    from . import pdf_studio, study_guide
    out_dir = Path(out_dir)
    files = [out_dir / f"pdf_page_{i}.jpg" for i in range(3)]
    if all(f.exists() for f in files):
        return [str(f) for f in files]
    keyword, title = offer["keyword"], strip_lesson_label(offer["title"])
    try:
        guide = study_guide.load_cached(keyword)
        part = guide or study_guide.load_partial(keyword) or {}
        design = dict(part.get("design") or {}) or pdf_studio.pick_design(
            f"{keyword}|{title}", _recent_designs(offer.get("pdf", "")))
        if not guide and len(part.get("chapters") or []) < 1:
            part = study_guide.write(lesson, script, design["plan"], scope=f"{lesson.get('id', keyword)}:pdf",
                                     keyword=keyword, stop_after=1)
            part["design"] = design
            study_guide.save_partial(keyword, part)
        chapters = part["chapters"]
        n_all = len((part.get("outline") or {}).get("chapters") or chapters)
        design = pdf_studio.apply_design(design)
        secs = study_guide.to_sections({"chapters": chapters[:1]})
        has_code = any(k == "code" for _, items in secs for k, _ in items)
        total = 3 + round(2.3 * n_all) + 1
        heads = [(c["title"], 3 + int(i * 2.3)) for i, c in
                 enumerate((part.get("outline") or {}).get("chapters") or chapters)]
        promise = (part.get("outline") or part).get("promise", "")
        chips = (part.get("outline") or part).get("chips", [])
        imgs = [pdf_studio.cover(title, keyword, _category(lesson), pdf_studio._short(promise, 120),
                                 chips, total, n_all, False, has_code),
                pdf_studio.contents(title, heads, total, False),
                pdf_studio.flow_pages(title, secs, 3, total)[0][0]]
        out_dir.mkdir(parents=True, exist_ok=True)
        for im, f in zip(imgs, files):
            im.convert("RGB").resize((720, 900)).save(f, quality=88)
        return [str(f) for f in files]
    except Exception as exc:  # noqa: BLE001 - the reel goes on; the card shows the question alone
        print(f"::warning::PDF pages for the reel's closing card failed ({type(exc).__name__}: {exc})")
        return []
