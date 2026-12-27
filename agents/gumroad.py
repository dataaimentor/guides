"""Gumroad shop: put each full guide on sale, and bundle a series.

Owner, 27 Dec 2026: the 30-40 page guide is sold on Gumroad at ₹79; a series of
up to 5 guides is a ₹249 bundle; the free guide sent by DM links to them.

Uses Gumroad's REST API v2 (https://api.gumroad.com/v2) with the repository
secret GUMROAD_ACCESS_TOKEN (scope edit_products). Nothing here prints the
token. Steps for one guide:

  1. upload the PDF: POST /files/presign -> PUT each part -> POST /files/complete
  2. create the product with that file attached, as a draft
  3. add the cover and the square thumbnail (public image URLs)
  4. publish (PUT /products/:id/enable) only when GUMROAD_PUBLISH=on and the
     product shows its file. A product is never published without its PDF.

Gumroad allows 10 new products a day per account; both repos share it, so each
repo keeps its own lower cap (MAX_NEW_PER_DAY) in state/gumroad_log.json.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import store

API = "https://api.gumroad.com/v2"
GUIDE_PRICE_INR = 79       # owner, 27 Dec 2026
BUNDLE_PRICE_INR = 249     # owner, 27 Dec 2026: max 5 guides
BUNDLE_MAX = 5
MAX_NEW_PER_DAY = 4        # this repo's share of Gumroad's 10 a day
LOG = "gumroad_log.json"


class GumroadError(RuntimeError):
    pass


# Tests replace this with a fake: (method, url, body bytes|None, headers) -> (status, bytes, headers)
def _http(method: str, url: str, body: bytes | None, headers: dict) -> tuple[int, bytes, dict]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers or {})


TRANSPORT = _http


def token() -> str:
    return os.environ.get("GUMROAD_ACCESS_TOKEN", "").strip()


def enabled() -> bool:
    return bool(token())


def publishing() -> bool:
    """Products go live only when the owner has turned this on (repo variable)."""
    return os.environ.get("GUMROAD_PUBLISH", "").strip().lower() in ("on", "1", "true", "yes")


def _call(method: str, path: str, data: dict | None = None) -> dict:
    tok = token()
    if not tok:
        raise GumroadError("GUMROAD_ACCESS_TOKEN is not set")
    url = path if path.startswith("http") else API + path
    body = json.dumps(data or {}).encode() if method != "GET" else None
    headers = {"Authorization": f"Bearer {tok}", "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    for attempt in range(3):
        status, raw, _ = TRANSPORT(method, url, body, headers)
        if status >= 500 and attempt < 2:
            time.sleep(3 * (attempt + 1)); continue
        break
    try:
        out = json.loads(raw.decode() or "{}")
    except ValueError:
        out = {"success": False, "message": raw[:200].decode("utf-8", "ignore")}
    if status >= 400 or out.get("success") is False:
        raise GumroadError(f"{method} {path.split('?')[0]} -> {status}: {str(out.get('message') or out.get('error'))[:200]}")
    return out


# ------------------------------------------------------------------ daily cap
def _log() -> dict:
    return store.read_json(store.STATE / LOG, {"created": []})


def created_last_day(now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    cut = now - timedelta(hours=24)
    n = 0
    for c in _log().get("created", []):
        try:
            if datetime.fromisoformat(c["at"]) > cut:
                n += 1
        except (KeyError, ValueError):
            pass
    return n


def room_today() -> int:
    return max(0, MAX_NEW_PER_DAY - created_last_day())


def _note_created(kind: str, key: str, pid: str) -> None:
    log = _log()
    log.setdefault("created", []).append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                          "kind": kind, "key": key, "id": pid})
    log["created"] = log["created"][-200:]
    store.write_json(store.STATE / LOG, log)


# ------------------------------------------------------------------ steps
def upload_file(path: Path) -> str:
    """Upload a file to Gumroad's storage; returns the file_url to attach."""
    data = Path(path).read_bytes()
    pre = _call("POST", "/files/presign", {"filename": Path(path).name, "file_size": len(data)})
    part_size = 100 * 1024 * 1024
    parts = []
    for p in pre["parts"]:
        n = int(p["part_number"])
        chunk = data[(n - 1) * part_size: n * part_size]
        status, _raw, headers = TRANSPORT("PUT", p["presigned_url"], chunk, {"Content-Type": "application/octet-stream"})
        if status >= 400:
            raise GumroadError(f"upload part {n} -> {status}")
        etag = next((v for k, v in headers.items() if k.lower() == "etag"), "")
        if not etag:
            raise GumroadError(f"upload part {n}: no ETag")
        parts.append({"part_number": n, "etag": etag})
    done = _call("POST", "/files/complete", {"upload_id": pre["upload_id"], "key": pre["key"], "parts": parts})
    return done.get("file_url") or pre["file_url"]


def _product(out: dict) -> dict:
    return out.get("product") or {}


def get_product(pid: str) -> dict:
    return _product(_call("GET", f"/products/{pid}"))


def has_file(prod: dict) -> bool:
    files = prod.get("files") or []
    info = prod.get("file_info") or {}
    return bool(files) or bool(info) or bool(prod.get("content_files_count"))


def create_guide(key: str, name: str, description: str, summary: str, pdf: Path, tags: list[str],
                 price_inr: int = GUIDE_PRICE_INR) -> dict:
    """Upload the PDF and create the product as a draft. Returns {id, url}."""
    if room_today() <= 0:
        raise GumroadError("daily product cap reached; trying again tomorrow")
    file_url = upload_file(pdf)
    out = _call("POST", "/products", {
        "name": name[:200], "description": description, "custom_summary": summary[:300],
        "price": int(price_inr * 100), "price_currency_type": "inr",
        "tags": tags[:5], "files": [{"url": file_url, "display_name": Path(pdf).stem}],
        "published": False, "draft": True,
    })
    prod = _product(out)
    pid = prod.get("id")
    if not pid:
        raise GumroadError("create returned no product id")
    _note_created("guide", key, pid)
    return {"id": pid, "url": prod.get("short_url", ""), "file_url": file_url}


def create_bundle(key: str, name: str, description: str, summary: str, product_ids: list[str],
                  price_inr: int = BUNDLE_PRICE_INR) -> dict:
    if not 2 <= len(product_ids) <= BUNDLE_MAX:
        raise GumroadError(f"a bundle holds 2 to {BUNDLE_MAX} guides")
    if room_today() <= 0:
        raise GumroadError("daily product cap reached; trying again tomorrow")
    out = _call("POST", "/products", {
        "name": name[:200], "description": description, "custom_summary": summary[:300],
        "native_type": "bundle", "price": int(price_inr * 100), "price_currency_type": "inr",
        "published": False, "draft": True,
    })
    prod = _product(out)
    pid = prod.get("id")
    if not pid:
        raise GumroadError("create bundle returned no product id")
    _note_created("bundle", key, pid)
    _call("PUT", f"/products/{pid}/bundle_contents",
          {"products": [{"product_id": x, "position": i} for i, x in enumerate(product_ids)]})
    return {"id": pid, "url": prod.get("short_url", "")}


def attach_file(pid: str, pdf: Path) -> str:
    """Upload the PDF again and attach it to an existing product (e.g. after it
    was removed in the editor)."""
    file_url = upload_file(pdf)
    _call("PUT", f"/products/{pid}", {"files": [{"url": file_url, "display_name": Path(pdf).stem}]})
    return file_url


def add_images(pid: str, cover_url: str, thumb_url: str, has_cover: bool = False) -> None:
    if cover_url and not has_cover:
        _call("POST", f"/products/{pid}/covers", {"url": cover_url})
    if thumb_url:
        _call("POST", f"/products/{pid}/thumbnail", {"url": thumb_url})


def publish(pid: str, need_file: bool = True) -> dict:
    """Publish only when allowed and (for a guide) the PDF is attached."""
    prod = get_product(pid)
    if need_file and not has_file(prod):
        raise GumroadError("product has no file attached; not publishing")
    _call("PUT", f"/products/{pid}/enable")
    prod = get_product(pid)
    if not prod.get("published"):
        raise GumroadError("product did not go live")
    return {"id": pid, "url": prod.get("short_url", ""), "published": True}
