"""Build a ~30-page lead-magnet PDF for a lesson topic with no existing guide.

Stdlib only. The PDF is written with plain ASCII text streams (no binary
marker, no compression) so it stays valid UTF-8 and can be pushed through
tooling that only carries text. Output goes to docs/, which GitHub Pages
serves at https://dataaimentor.github.io/guides/<file>.

Usage: python scripts/build_lead_magnet_pdf.py
Edit PAGES below (or copy this file) for the next topic that needs a guide,
then add the keyword/title/file to agents/lead_magnet.py GUIDES and to the
dataaimentor-content-platform catalog (config/lead_magnets.json).
"""

from pathlib import Path

TITLE = "Data Formats and Storage Guide"
SUBTITLE = "CSV, JSON, Parquet, Avro and the storage decisions behind fast, cheap pipelines"
OUT = Path(__file__).resolve().parents[1] / "docs" / "guide-2026-12-18-data-formats-storage.pdf"

# (heading, [paragraphs / "- bullet" lines]) -- one entry per page after cover+contents.
PAGES = [
 ("Why format choice is a cost decision", ["Every pipeline pays for its format three times: when data is written, when it is stored, and every time it is read. A format that is convenient at ingestion can quietly tax every query for years.", "- Read/write latency differs by an order of magnitude between row text and columnar binary formats.", "- Schema enforcement varies: some formats carry a schema, others leave it to guesswork downstream.", "- Compression decides storage cost and scan cost at the same time.", "Rule of thumb: optimise the format for the most frequent reader, not the first writer."]),
 ("The format landscape at a glance", ["Row-oriented text: CSV, JSON lines. Human readable, streamable, weak typing.", "Row-oriented binary: Avro, Protobuf. Compact, schema-first, built for events and RPC.", "Columnar binary: Parquet, ORC. Built for analytics scans over few columns and many rows.", "Table formats: Delta Lake, Iceberg, Hudi. A transaction log and metadata layer on top of Parquet files.", "Pick by access pattern first, ecosystem second, habit never."]),
 ("CSV: still everywhere, still dangerous", ["CSV has no types, no schema, no standard quoting, and no null representation. Every reader guesses.", "- Dates, leading zeros and large integers are silently mangled by inference.", "- Embedded commas and newlines break naive split-based parsers.", "- Use CSV only at system boundaries: exports, uploads, spreadsheets.", "If CSV must land in a lake, land it raw and convert to Parquet in the first transform."]),
 ("JSON and JSON Lines", ["JSON carries nested structure and self-describing keys, which makes it ideal for APIs and events.", "- Prefer JSON Lines (one object per line) for data: streamable, appendable, splittable.", "- A single giant JSON array cannot be streamed or parallelised.", "- Keys repeat on every record, so files are large; compress with gzip or zstd for transport.", "Validate inbound JSON against a JSON Schema at the edge and fail fast with a useful error."]),
 ("Reading CSV vs JSON with pandas", ["df = pd.read_csv('data.csv', dtype={'id': 'string'}, parse_dates=['event_date'])", "df = pd.read_json('data.jsonl', lines=True)", "- Always pass explicit dtypes; inference is a bug factory.", "- Specify orient='records' for array JSON, lines=True for JSON Lines.", "- Normalise missing values in one place so CSV blanks and JSON nulls mean the same thing.", "For anything beyond a few hundred MB, switch to Polars, DuckDB or Spark and read Parquet instead."]),
 ("Schema validation for JSON payloads", ["A contract at ingestion is cheaper than a cleanup job every week.", "- Publish a versioned JSON Schema per event type.", "- Validate in the ingestion function; reject or quarantine failures with the error detail.", "- Store validated payloads in a raw zone for audit and replay.", "- Treat additive optional fields as compatible; removing or retyping fields is a breaking change.", "Schema registries (Confluent, Glue) automate compatibility checks for Avro and JSON Schema."]),
 ("Parquet: the analytics default", ["Parquet stores columns separately, with statistics and dictionary encoding per column chunk.", "- Queries read only the columns they need: wide tables stop being expensive.", "- Min/max statistics let engines skip whole row groups (predicate pushdown).", "- Snappy compression is the usual default; zstd often wins on ratio for cold data.", "- Schema lives in the file footer; readers can evolve it within limits.", "If data is immutable and analytic-heavy, Parquet is the default answer."]),
 ("Avro: the streaming default", ["Avro is row-oriented binary with the schema stored alongside the data.", "- Whole-record reads are fast, which suits event consumers.", "- Schema evolution rules (defaults, aliases) are first-class and registry-friendly.", "- Splittable with sync markers, so batch jobs can parallelise it too.", "Use Avro on the wire and in Kafka; convert to Parquet for the lakehouse."]),
 ("Parquet vs Avro, head to head", ["Access pattern: Parquet for scans over subsets of columns; Avro for whole records.", "Schema: both embed it; Avro registries enforce compatibility, Parquet relies on reader discipline.", "Compression: Parquet wins on repeated column values; Avro is smaller than JSON but larger than Parquet for analytics.", "Ecosystem: Spark, DuckDB, BigQuery and Snowflake all read Parquet natively.", "Many production systems use both: Avro in streaming, Parquet at rest."]),
 ("Compression codecs that matter", ["Snappy: fast, moderate ratio. The Parquet default for hot data.", "zstd: better ratio at similar speed; great for cold and warm tiers.", "gzip: ubiquitous but slow and not splittable in plain form; avoid for lake files.", "LZ4: very fast, modest ratio; good for intermediate shuffle data.", "- Measure with your data: codec choice interacts with column cardinality.", "Never compress already-compressed payloads (images, encrypted blobs)."]),
 ("Partitioning: pruning before reading", ["Partitioning splits a dataset into directories by column values, e.g. event_date=2026-12-18/region=eu.", "- Partition on columns queries actually filter by, with moderate cardinality.", "- Date is the classic first partition; region or tenant can be second.", "- Too many partitions create the small-files problem and slow listing.", "df.write.partitionBy('event_date', 'region').parquet('s3://lake/fact/')", "Partition pruning only helps if queries filter on the partition columns."]),
 ("The small-files problem", ["Thousands of tiny files turn every scan into a metadata and listing exercise.", "- Causes: streaming micro-batches, over-partitioning, frequent appends.", "- Symptoms: slow query planning, driver memory pressure, high request costs.", "- Fixes: compaction jobs, OPTIMIZE / rewrite_data_files, larger write batches.", "Target file sizes around 128 MB to 1 GB for analytics datasets."]),
 ("Object storage vs columnar warehouse", ["Object stores (S3, GCS, ADLS) keep immutable files cheaply; warehouses add indexes, caching and governance.", "- Lakehouse table formats close much of the gap with ACID commits on object storage.", "- One schema change in raw S3 can break every downstream reader without a table format guardrail.", "- Warehouses still win on concurrency, point lookups and managed performance.", "Choose per workload; most estates end up with both."]),
 ("Table formats: Delta, Iceberg, Hudi", ["A table format adds a transaction log over Parquet files: atomic commits, time travel, schema evolution.", "- Delta MERGE upserts can run up to ten times faster than full-table overwrite.", "- Iceberg brings hidden partitioning and partition evolution.", "- Hudi specialises in incremental upserts and change capture.", "Any of the three beats hand-rolled file management once updates or deletes appear."]),
 ("Schema evolution without tears", ["Additive changes are safe: new nullable columns, new optional fields with defaults.", "- Renames and type widening need format support and reader upgrades first.", "- Never reuse a column name for a different meaning.", "- Version the contract, announce breaking changes, dual-write during migration.", "Test evolution in CI: write with the old schema, read with the new one, and vice versa."]),
 ("Data types that survive the trip", ["Timestamps: store UTC, keep the timezone explicit, beware second vs millisecond precision.", "- Decimals for money; floats for measurements. Never floats for currency.", "- Strings for IDs: leading zeros and plus signs are real.", "- Integers widen safely; narrowing silently overflows.", "Agree the type map between producer, format and warehouse before the first file lands."]),
 ("Nested data: structs, arrays, maps", ["JSON and Avro nest naturally; Parquet supports nested types but engines vary in ergonomics.", "- Flatten hot fields used in filters and joins.", "- Keep genuinely variable payloads as a JSON string column plus extracted typed columns.", "- Arrays of structs are powerful for line items; document the grain clearly.", "If every query explodes the same array, model it as its own table."]),
 ("Choosing format by use case", ["API payloads and webhooks: JSON, validated against a schema.", "- Kafka events: Avro or Protobuf with a registry.", "- Analytics lake: Parquet under Delta or Iceberg.", "- ML feature snapshots: Parquet, partitioned by date.", "- Human handoff: CSV or Excel, generated from the governed table, never the source of truth.", "Write the decision down with the workload it serves; revisit when the workload changes."]),
 ("Migrating CSV pipelines to JSON/Parquet", ["Map CSV columns to typed fields first; the type map is the real migration.", "- Introduce schema versioning from day one.", "- Update downstream parsers to tolerate optional fields.", "- Dual-run and reconcile row counts and checksums before cutover.", "- Benchmark I/O to verify no regressions in cost or latency.", "Keep the raw CSV landing zone during migration so you can replay."]),
 ("Broken schema incident playbook", ["Symptom: consumer throws MissingFieldException after a producer deploy.", "- Root cause is usually a required field added without registry compatibility.", "- Fix: register the new schema version, enable backward compatibility, redeploy consumers.", "- Prevention: CI compatibility checks and contract tests on producers.", "Quarantine bad records with the raw payload; never drop them silently."]),
 ("Performance checklist for scans", ["- Filter on partition columns; check the plan actually prunes.", "- Select only needed columns; columnar formats reward restraint.", "- Sort or cluster by frequent filter columns inside partitions.", "- Watch file sizes and counts per partition.", "- Cache only when the same data is scanned repeatedly in one job.", "Measure bytes scanned, not just seconds: bytes are the bill."]),
 ("Cost checklist for storage", ["- Compress cold data with zstd; lifecycle-tier to infrequent access or archive.", "- Expire raw landing data on a schedule once curated tables exist.", "- Deduplicate before storage, not after.", "- Track cost per dataset and per team; untagged buckets grow forever.", "The cheapest byte is the one you never wrote."]),
 ("Governance: catalogues and contracts", ["A catalogue entry per dataset: owner, schema, freshness, retention, classification.", "- Data contracts make producer changes visible before they break consumers.", "- Lineage from format conversion jobs explains where numbers came from.", "- PII in raw JSON needs masking before it reaches analytics zones.", "Governance is a format decision too: untyped files cannot carry policy."]),
 ("Worked example: events to lakehouse", ["1. Webhook receives JSON, validates against schema v3, lands raw JSON Lines in S3.", "2. Streaming job reads Avro from Kafka, deduplicates on event_id.", "3. Hourly compaction writes Parquet partitioned by event_date into a Delta table.", "4. dbt models build curated marts; BI queries prune by date and read 3 of 60 columns.", "Result: replayable raw data, cheap scans, and schema changes that fail in CI, not in production."]),
 ("Interview questions on formats", ["Why is Parquet faster than CSV for analytics? Column pruning, statistics, compression.", "When would you choose Avro over Parquet? Whole-record streaming with registry-enforced evolution.", "What breaks when a producer adds a required field? Old consumers; fix with defaults and compatibility modes.", "How do you fix small files? Compaction, larger batches, fewer partitions.", "Prepare one production story per answer; specifics beat definitions."]),
 ("Common mistakes to avoid", ["- Storing the only copy of data as CSV exports.", "- Partitioning by a high-cardinality ID.", "- Letting schema inference decide types in production jobs.", "- Compressing with gzip and wondering why scans cannot parallelise.", "- Mixing timezones inside one timestamp column.", "Each of these is cheap to prevent and expensive to unwind."]),
 ("Decision matrix", ["Immutable + analytic-heavy -> Parquet (Delta/Iceberg).", "Streaming events + evolving schema -> Avro/Protobuf + registry.", "External API + human debugging -> JSON with schema validation.", "Spreadsheet handoff -> CSV generated on demand.", "Point lookups + transactions -> relational database, not files.", "When unsure, prototype with Parquet for reads and JSON Lines for landing; both convert easily."]),
 ("Your 7-day practice plan", ["Day 1: convert a CSV dataset to Parquet and compare size and query time in DuckDB.", "Day 2: validate JSON payloads against a schema you write.", "Day 3: partition a dataset by date and prove pruning in the query plan.", "Day 4: simulate a schema change and make old and new readers both work.", "Day 5: compact small files and measure the difference.", "Day 6: build the events-to-lakehouse example end to end.", "Day 7: write your format decision matrix for your current project."]),
 ("Cheat sheet", ["CSV: boundary only. JSON Lines: landing and APIs. Avro: streaming. Parquet: analytics.", "Partition on filter columns, moderate cardinality, files 128 MB-1 GB.", "Snappy for hot, zstd for cold, avoid plain gzip in the lake.", "Additive schema changes only; version everything.", "Comment FORMATS on @dataaimentor reels to get this guide by DM."]),
]

def esc(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

def wrap(s, width=92):
    out, line = [], ""
    for word in s.split():
        if len(line) + len(word) + 1 > width:
            out.append(line); line = word
        else:
            line = f"{line} {word}".strip()
    if line: out.append(line)
    return out

def page_stream(title, lines, footer):
    parts = ["BT /F1 20 Tf 56 760 Td (%s) Tj ET" % esc(title)]
    y = 716
    for raw in lines:
        for ln in wrap(raw):
            parts.append("BT /F1 11.5 Tf 56 %d Td (%s) Tj ET" % (y, esc(ln)))
            y -= 17
        y -= 8
    parts.append("BT /F1 9 Tf 56 40 Td (%s) Tj ET" % esc(footer))
    return "\n".join(parts)

def build():
    pages = [(TITLE, [SUBTITLE, "", "Data AI Mentor - @dataaimentor", "",
                       "Comment FORMATS on any Data AI Mentor reel and this guide is sent to your DMs."]),
             ("Contents", [f"{i+3}. {h}" for i, (h, _) in enumerate(PAGES)])]
    pages += [(h, body) for h, body in PAGES]
    assert 28 <= len(pages) <= 32, len(pages)
    objects = []
    def add(body): objects.append(body); return len(objects)
    font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    for i, (title, lines) in enumerate(pages):
        stream = page_stream(title, lines, f"{TITLE} - page {i+1} of {len(pages)} - @dataaimentor")
        content = add(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        page_ids.append(add(f"<< /Type /Page /Parent PAGES /MediaBox [0 0 612 792] "
                            f"/Contents {content} 0 R /Resources << /Font << /F1 {font} 0 R >> >> >>"))
    kids = " ".join(f"{p} 0 R" for p in page_ids)
    pages_id = add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>")
    catalog = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")
    out = ["%PDF-1.4"]
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(sum(len(x) + 1 for x in out))
        out.append(f"{i} 0 obj\n{body.replace('PAGES', str(pages_id) + ' 0 R')}\nendobj")
    xref = sum(len(x) + 1 for x in out)
    out.append(f"xref\n0 {len(objects)+1}\n0000000000 65535 f ")
    out += [f"{o:010d} 00000 n " for o in offsets]
    out.append(f"trailer\n<< /Size {len(objects)+1} /Root {catalog} 0 R >>\nstartxref\n{xref}\n%%EOF")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out) + "\n", encoding="ascii")
    print(f"wrote {OUT} ({len(pages)} pages)")

if __name__ == "__main__":
    build()
