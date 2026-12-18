import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents import lead_magnet

ROOT = Path(__file__).resolve().parents[1]
GENERIC_KEYWORDS = {"AGENTS", "AIDATA", "AIENG", "LLM", "ROADMAP", "MODEL", "MCP", "CLEAN",
                    "SQL", "SPARK", "LAKEHOUSE", "PYTHON", "AIRFLOW", "DBT", "KAFKA",
                    "MLOPS", "RAG", "VECTOR", "ML", "FORMATS"}


def test_specific_keyword_derivation():
    cases = [
        ({"title": "ETL vs ELT Paradigm Shift"}, "ETL"),
        ({"title": "Delta Lake on S3 with PySpark"}, "DELTALAKE"),
        ({"title": "Delta MERGE upserts"}, "DELTAMERGE"),
        ({"title": "Schema Evolution & Partition Pruning Performance"}, "SCHEMA"),
        ({"title": "COUNT Star vs COUNT Column in SQL"}, "COUNTSTAR"),
        ({"title": "SQL joins"}, "SQLJOINS"),
        ({"title": "Parquet vs Avro: compression and schema"}, "PARQUETAVRO"),
        ({"title": "You're adding columns the wrong way"}, "COLUMNS"),
    ]
    for lesson, keyword in cases:
        got = lead_magnet.derive_keyword(lesson)
        assert got == keyword, (lesson, got)
        assert got not in GENERIC_KEYWORDS
        assert re.fullmatch(r"[A-Z0-9]{3,12}", got)


def test_keyword_collision_avoidance():
    lesson = {"title": "ETL vs ELT Paradigm Shift"}
    assert lead_magnet.derive_keyword(lesson, used={"ETL"}) == "ETLELT"
    assert lead_magnet.derive_keyword(lesson, used={"ETL", "ETLELT"}) == "ELT"
    assert lead_magnet.derive_keyword(lesson, used={"ETL", "ETLELT", "ELT"}) == "ETL2"
    # Reserved generic keywords are never issued as specific keywords.
    assert lead_magnet.derive_keyword({"title": "Spark"}) != "SPARK"


def test_generic_fallback_only_when_derivation_fails():
    offer = lead_magnet.reel_offer({"title": "Data Engineering Roadmap"})
    assert offer["specific"] is False and offer["keyword"] == "ROADMAP"
    # The generic mapping itself is unchanged (poller fallback catalog).
    assert lead_magnet.guide_for_lesson({"title": "Delta Lake on S3 with PySpark"})[0] == "SPARK"
    assert lead_magnet.guide_for_lesson({"title": "Parquet vs Avro"})[0] == "FORMATS"


def test_caption_first_line_specific_cta():
    lesson = {"title": "ETL vs ELT Paradigm Shift",
              "id": "data-engineering--m01-t02-data-lifecycle--07"}
    caption = "5x fewer copies with ELT\n\nRaw data lands first.\n\n#etl #elt"
    out = lead_magnet.with_caption_cta(caption, lesson)
    assert out.splitlines()[0] == ("📘 Comment ETL and I'll DM you the free 30-page "
                                   "ETL vs ELT Paradigm Shift Guide PDF.")
    assert out.splitlines()[1] == ""
    assert lead_magnet.with_caption_cta(out, lesson) == out


def test_generic_cta_replaced_by_specific_not_duplicated():
    lesson = {"title": "Delta Lake on S3 with PySpark"}
    caption = ("Hook\n\n📘 Comment SPARK and I'll DM you the free 20-page "
               "Apache Spark and PySpark PDF.\n\n#spark #data")
    out = lead_magnet.with_caption_cta(caption, lesson)
    assert out.splitlines()[0].startswith("📘 Comment DELTALAKE ")
    assert out.count("Comment ") == 1 and "Comment SPARK" not in out
    assert "Hook" in out and "#spark #data" in out
    assert lead_magnet.with_caption_cta(out, lesson) == out


def test_registry_keeps_keyword_stable(tmp_path=None):
    import tempfile
    state = Path(tempfile.mkdtemp())
    lesson = {"title": "ETL vs ELT Paradigm Shift", "id": "lesson--07"}
    offer = lead_magnet.register_offer(lead_magnet.reel_offer(lesson), lesson, state)
    assert offer["keyword"] == "ETL"
    registry = lead_magnet.load_registry(state)
    assert lead_magnet.reel_offer(lesson, registry)["keyword"] == "ETL"
    # Another lesson deriving ETL is suffixed instead of colliding.
    other = {"title": "ETL pipelines at scale", "id": "lesson--99"}
    offer2 = lead_magnet.register_offer(
        lead_magnet.reel_offer(other, registry), other, state)
    assert offer2["keyword"] != "ETL" and offer2["pdf"] == f"reel-{offer2['keyword'].lower()}.pdf"


def test_reel_pdf_builder_page_count():
    lesson = {"title": "ETL vs ELT Paradigm Shift", "topic_title": "Data Lifecycle",
              "angle": "Why moving transformations downstream matters",
              "key_points": ["ETL transforms before loading",
                             "ELT loads raw data first",
                             "ELT reduces duplication"]}
    offer = lead_magnet.reel_offer(lesson)
    data = lead_magnet.build_reel_pdf(lesson, offer)
    assert data.startswith(b"%PDF-")
    assert lead_magnet.pdf_page_count(data) == offer["pages"] == 30
    assert b"ETL vs ELT Paradigm Shift Guide" in data


def test_lesson20_pdf_and_registry_committed():
    pdf = ROOT / "docs" / "reel-etl.pdf"
    data = pdf.read_bytes()
    assert data.startswith(b"%PDF-")
    assert lead_magnet.pdf_page_count(data) == 30
    registry = json.loads((ROOT / "state" / "lead_magnets.json").read_text())
    entry = registry["data-engineering--m01-t02-data-lifecycle--07"]
    assert entry == {"keyword": "ETL", "title": "ETL vs ELT Paradigm Shift Guide",
                     "pdf": "reel-etl.pdf", "pages": 30}


def test_new_formats_pdf_exists():
    pdf = ROOT / "docs" / "guide-2026-12-18-data-formats-storage.pdf"
    data = pdf.read_bytes()
    assert data.startswith(b"%PDF-")
    assert 28 <= len(re.findall(rb"/Type /Page[^s]", data)) <= 32
