import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents import lead_magnet

CATALOG_KEYWORDS = {"AGENTS", "AIDATA", "AIENG", "LLM", "ROADMAP", "MODEL", "MCP", "CLEAN",
                    "SQL", "SPARK", "LAKEHOUSE", "PYTHON", "AIRFLOW", "DBT", "KAFKA",
                    "MLOPS", "RAG", "VECTOR", "ML", "FORMATS"}


def test_topic_mapping():
    cases = [
        ({"title": "Delta Lake on S3 with PySpark"}, "SPARK"),
        ({"title": "Optimizing Spark job with Parquet partitioning"}, "SPARK"),
        ({"title": "COUNT Star vs COUNT Column in SQL"}, "SQL"),
        ({"title": "Reranking Retrieved Chunks with Cross-Encoders", "topic_title": "RAG"}, "RAG"),
        ({"title": "Parquet vs Avro: compression and schema"}, "FORMATS"),
        ({"title": "Object Storage vs Columnar Warehouse"}, "FORMATS"),
        ({"title": "Batch is cheaper? Think again.", "topic_title": "Data Lifecycle"}, "ROADMAP"),
    ]
    for lesson, keyword in cases:
        assert lead_magnet.guide_for_lesson(lesson)[0] == keyword, lesson


def test_caption_has_exactly_one_catalog_cta():
    caption = "Delta MERGE is 10x faster than overwrite\n\nBuilding a lakehouse on S3?\n\n#dataengineering #deltalake #pyspark"
    out = lead_magnet.with_caption_cta(caption, {"title": "Delta Lake on S3 with PySpark"})
    asks = re.findall(r"Comment ([A-Z][A-Z0-9]+) and I'll DM you the free \d+-page (.+?) PDF\.", out)
    assert asks == [("SPARK", "Apache Spark and PySpark")]
    assert asks[0][0] in CATALOG_KEYWORDS
    # CTA is the first line, visible without expanding the caption.
    assert out.splitlines()[0] == "📘 Comment SPARK and I'll DM you the free 20-page Apache Spark and PySpark PDF."
    assert out.splitlines()[1] == ""
    assert lead_magnet.with_caption_cta(out, {"title": "Delta Lake on S3 with PySpark"}) == out


def test_existing_cta_moved_to_first_line_not_duplicated():
    caption = "Hook\n\n📘 Comment SQL and I'll DM you the free 20-page SQL for Data Engineers PDF.\n\n#sql #data"
    out = lead_magnet.with_caption_cta(caption, {"title": "SQL joins"})
    assert out.splitlines()[0] == "📘 Comment SQL and I'll DM you the free 20-page SQL for Data Engineers PDF."
    assert out.count("Comment SQL") == 1
    assert "Hook" in out and "#sql #data" in out
    assert lead_magnet.with_caption_cta(out, {"title": "SQL joins"}) == out


def test_new_formats_pdf_exists():
    pdf = Path(__file__).resolve().parents[1] / "docs" / "guide-2026-12-18-data-formats-storage.pdf"
    data = pdf.read_bytes()
    assert data.startswith(b"%PDF-")
    assert 28 <= len(re.findall(rb"/Type /Page[^s]", data)) <= 32


def test_follow_gate_owned_by_content_platform():
    # Integration contract (COMMENT_TO_DM.md): guides sends no DMs; the
    # follow gate + delivery live in dataaimentor-content-platform.
    assert lead_magnet.FOLLOW_GATE_OWNER_REPO == "dataaimentor-content-platform"
    assert lead_magnet.FOLLOW_GATE_DEFAULT is True
    root = Path(__file__).resolve().parents[1]
    assert (root / "COMMENT_TO_DM.md").exists()
    for path in (root / "agents").glob("*.py"):
        src = path.read_text()
        assert "send_private_reply" not in src and "send_message(" not in src, path


def test_every_catalog_keyword_caption_first_line():
    for keyword, title, _pdf, _terms in lead_magnet.GUIDES:
        lesson = {"title": _terms[0]}
        out = lead_magnet.with_caption_cta("Hook line\n\n#data", lesson)
        assert out.splitlines()[0].startswith(f"📘 Comment {keyword} "), (keyword, out)
        assert title in out.splitlines()[0]
    out = lead_magnet.with_caption_cta("Hook", {"title": "Unmatched Topic XYZ"})
    assert out.splitlines()[0].startswith("📘 Comment ROADMAP ")


def test_produce_and_publish_paths_apply_caption_cta():
    # Both lesson paths must keep the keyword CTA: produce packages it,
    # publish re-applies it before the Release Zapier posts from.
    root = Path(__file__).resolve().parents[1]
    pipeline = (root / "agents" / "pipeline.py").read_text()
    assert "lead_magnet.with_caption_cta(caption" in pipeline
    publisher = (root / "agents" / "publisher.py").read_text()
    assert publisher.index("ensure_caption_cta(dest, item)") < publisher.index(
        '"release", "create"')
