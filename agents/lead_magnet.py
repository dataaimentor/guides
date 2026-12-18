"""Comment-keyword PDF offer for lesson reels.

Every lesson caption carries exactly one comment ask:

    📘 Comment SPARK and I'll DM you the free 20-page Apache Spark and PySpark PDF.

Delivery + follow gate live in dataaimentor-content-platform, NOT here:
this repo has no poller and sends no DMs. Its comment_to_pdf.yml poller
(every 15 min) scans recent @dataaimentor posts -- lesson Reels included --
for "Comment KEYWORD", resolves the PDF (per-Reel registry -> guides
reel-<keyword>.pdf pattern -> generic catalog matched by exact guide title
in config/lead_magnets.json), and with FOLLOW_GATE=true (the default there)
sends ONE private reply with a "Send me the access" quick reply and NO PDF
link. The tap opens the 24-hour messaging window + profile consent, the
poller checks is_user_follow_business, loops a follow prompt until the
commenter follows (fallback: ask once, then deliver if the profile field
is unavailable), and only then DMs the PDF. FOLLOW_GATE=false in that repo
is the only direct-PDF path. See COMMENT_TO_DM.md. The PDFs live in this
repo under docs/ and are served by GitHub Pages at
https://dataaimentor.github.io/guides/.

So the keyword + title pairs below MUST stay in sync with that catalog. When a
lesson topic has no matching guide, add one here, build its PDF with
scripts/build_lead_magnet_pdf.py (~30 pages), commit it under docs/, and add the
same keyword/title/file entry to the content-platform catalog.
"""

from __future__ import annotations

import re

# Follow-gate ownership (integration contract, see COMMENT_TO_DM.md): the
# gate + DM sending are implemented in dataaimentor-content-platform
# (comment_poller.py / comment_webhook.py, FOLLOW_GATE default true).
# Guides only guarantees the caption keyword CTA on every lesson path:
# produce (agents/pipeline.py with_caption_cta) and publish
# (agents/publisher.py ensure_caption_cta before the Release/Zapier post).
FOLLOW_GATE_OWNER_REPO = "dataaimentor-content-platform"
FOLLOW_GATE_DEFAULT = True

# (keyword, exact catalog title, pdf file in docs/, topic terms) — most specific first.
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

_CTA_RE = re.compile(r"(?i)\bcomment\s+['\"‘’“”]?[A-Z][A-Z0-9]{1,14}\b")


def guide_for_lesson(lesson: dict) -> tuple[str, str, str]:
    """(keyword, title, pdf file) offered for a lesson; Data Engineering Roadmap by default."""
    text = " ".join(str(lesson.get(k, "")) for k in
                    ("title", "topic_title", "topic", "domain", "id")).lower()
    for keyword, title, pdf, terms in GUIDES:
        if any(re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", text) for term in terms):
            return keyword, title, pdf
    return DEFAULT


def caption_cta(lesson: dict) -> str:
    keyword, title, _pdf = guide_for_lesson(lesson)
    pages = 31 if keyword == "FORMATS" else 20  # new guide is ~30 pages; catalog guides are 20
    return f"📘 Comment {keyword} and I'll DM you the free {pages}-page {title} PDF."


def with_caption_cta(caption: str, lesson: dict) -> str:
    """Put the single comment-keyword CTA on the caption's first line.

    First line = visible in the feed without expanding the caption. A caption
    that already carries a "Comment KEYWORD" ask keeps that exact line, moved
    to the top (never duplicated), so a reel never has two competing asks.
    Idempotent: applying it twice changes nothing.
    """
    lines = caption.strip().splitlines()
    cta_at = next((i for i, ln in enumerate(lines) if _CTA_RE.search(ln)), None)
    if cta_at is not None:
        cta = lines.pop(cta_at).strip()
    else:
        cta = caption_cta(lesson)
    body = "\n".join(lines).strip()
    # Collapse blank lines left behind by a relocated CTA.
    body = re.sub(r"\n{3,}", "\n\n", body)
    return f"{cta}\n\n{body}" if body else cta
