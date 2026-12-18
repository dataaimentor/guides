"""Publisher: takes the oldest approved reel to a GitHub Release.

The existing Zapier zap triggers on a new Release and posts reel.mp4 with the
release notes as the caption, so nothing changes on the Zapier side.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from . import lead_magnet, memory, store
from .events import agent


def _gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=check)


def strand(item: dict, why: str) -> None:
    """An approved reel that could not be published: record it (the Flow Monitor raises it) and
    return the lesson to the backlog so it is produced again instead of silently disappearing."""
    store.write_json(store.STATE / "stranded" / f"{item['lesson_id']}.json",
                     {**item, "stranded": store.stamp(), "why": why})
    (store.STATE / "ready" / f"{item['lesson_id']}.json").unlink()


def ensure_asset(tag: str, reel: Path, run, attempts: int = 3) -> None:
    """Verify the release carries reel.mp4; re-upload if not. Raises (slot fails, reel stays ready) if it never does."""
    import time
    for i in range(attempts):
        got = _gh("release", "view", tag, "--json", "assets", "--jq", ".assets[] | [.name, .size] | @tsv", check=False)
        sizes = dict(line.split("\t") for line in got.stdout.splitlines() if "\t" in line)
        if int(sizes.get(reel.name, 0) or 0) == reel.stat().st_size:
            run.decide("release_asset", {"tag": tag, "verified": True, "attempt": i + 1})
            return
        run.log(f"release {tag} has no complete {reel.name} (attempt {i + 1}); uploading it again")
        _gh("release", "upload", tag, str(reel), "--clobber", check=False)
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"release {tag} still has no {reel.name} after {attempts} uploads; reel stays in the buffer")


def ensure_caption_cta(dest: Path, item: dict) -> str:
    """Rewrite the downloaded caption.txt with the per-reel comment CTA.

    Captions are generated at produce time, so buffered reels may carry a
    generic keyword (ROADMAP/SPARK/...) or none at all; both are replaced by
    this lesson's specific keyword as the first caption line. The per-reel
    PDF (docs/reel-<keyword>.pdf) is generated here if produce did not land
    it, and the keyword registered - both fail-soft: a PDF/registry problem
    must never block publishing (the DM poller falls back to the generic
    catalog until the PDF is live on Pages, and commit_state.sh commits
    docs/reel-*.pdf + state after the publish step).
    """
    lesson = {"title": lead_magnet.strip_lesson_label(item["title"]), "domain": item.get("domain"),
              "id": item["lesson_id"],
              "angle": (item.get("hook") or {}).get("spoken", "")}
    offer = item.get("lead_magnet") or lead_magnet.reel_offer(
        lesson, lead_magnet.load_registry(store.STATE))
    offer = {**offer, "lesson_id": item["lesson_id"]}
    try:
        offer = lead_magnet.register_offer(offer, lesson, store.STATE)
    except Exception:  # noqa: BLE001 - fail-soft, see docstring
        pass
    if offer.get("specific"):
        try:
            _path, offer["pages"] = lead_magnet.ensure_reel_pdf(store.ROOT, lesson, offer)
        except Exception:  # noqa: BLE001 - fail-soft, see docstring
            pass
    path = dest / "caption.txt"
    caption = lead_magnet.with_caption_cta(path.read_text(), lesson, offer)
    path.write_text(caption)
    return caption


def publish(dry_run: bool = False) -> dict | None:
    ready = sorted((store.read_json(p) for p in (store.STATE / "ready").glob("*.json")), key=lambda r: r["created"])
    with agent("publisher", "next slot") as run:
        if not ready:
            run.log("nothing approved in the buffer - skipping this slot")
            run.decide("published", None)
            raise RuntimeError("Buffer empty: no approved reel to publish")
        for item in ready:
            dest = store.OUT / "publish" / item["lesson_id"]
            dest.mkdir(parents=True, exist_ok=True)
            got = _gh("run", "download", str(item["run_id"]), "-n", item["artifact"], "-D", str(dest), check=False)
            reel = dest / "reel.mp4"
            if got.returncode != 0 or not reel.exists():
                run.log(f"artifact for {item['title']} unavailable ({got.stderr.strip()[:120]}); returning it to backlog")
                strand(item, "artifact unavailable: " + got.stderr.strip()[:160])
                continue
            sha = hashlib.sha256(reel.read_bytes()).hexdigest()
            qa = json.loads((dest / "qa_report.json").read_text())
            if sha != item["sha256"] or not qa.get("approved"):
                run.log(f"integrity check failed for {item['title']}; skipping it")
                strand(item, "integrity check failed (checksum or QA report)")
                continue
            date = store.now().strftime("%Y-%m-%d")
            tag = f"reel-{date}-{store.slugify(item['title'], 40)}"
            run.decide("release", {"tag": tag, "title": item["title"], "series": item.get("series_label")})
            if dry_run:
                run.log(f"dry run: would release {tag}")
                return item
            ensure_caption_cta(dest, item)
            exists = _gh("release", "view", tag, check=False).returncode == 0
            if not exists:
                _gh("release", "create", tag, str(reel), "--title", lead_magnet.strip_lesson_label(
                        f"{item.get('series_label', '')}: {item['title']}")[:120],
                    "--notes-file", str(dest / "caption.txt"))
            ensure_asset(tag, reel, run)  # Zapier needs reel.mp4 on the release; never mark posted without it
            archive = store.ROOT / "archive"
            archive.mkdir(exist_ok=True)
            shutil.copy(reel, archive / f"{tag}.mp4")
            if (dest / "cover.jpg").exists():
                shutil.copy(dest / "cover.jpg", archive / f"{tag}-cover.jpg")
            store.write_json(store.STATE / "posted" / f"{item['lesson_id']}.json",
                             {**item, "tag": tag, "posted": store.stamp(), "publish_run": store.run_id(),
                              "archive": f"archive/{tag}.mp4"})
            (store.STATE / "ready" / f"{item['lesson_id']}.json").unlink()
            hook = (item.get("hook") or {}).get("spoken", "")
            memory.remember("taught", f"Posted '{item['title']}'" + (f" with hook: {hook}" if hook else ""),
                            agent="publisher", subject=item["title"], pending=False,
                            lesson_id=item["lesson_id"], posted=store.stamp())
            run.output(f"archive/{tag}.mp4")
            run.log(f"released {tag} - Zapier posts it to Instagram; saved archive/{tag}.mp4")
            return item
        raise RuntimeError("No publishable reel: every buffered artifact failed its checks")
