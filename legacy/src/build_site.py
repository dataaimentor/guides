"""Build the GitHub Pages mobile web reader for Data AI Mentor study guides.

Generates:
1. docs/index.html (latest release + all guides, plus ?guide=<keyword> filter)
2. docs/<keyword>/index.html (dedicated single-PDF page per keyword, e.g. /guides/agent/)
3. docs/<slug>/index.html (dedicated single-PDF page per topic slug)
4. docs/latest.pdf
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "archive"
DOCS = ROOT / "docs"
POSTS = ROOT / "posts"
ASSETS = ROOT / "assets"


def _keyword_for_slug(slug: str) -> str:
    s = slug.lower()
    if "agent" in s:
        return "agent"
    if "data" in s or "pipeline" in s:
        return "data"
    if "rag" in s or "vector" in s:
        return "rag"
    if "sql" in s:
        return "sql"
    if "mcp" in s or "tool" in s:
        return "tools"
    if "llm" in s or "genai" in s or "generative" in s:
        return "ai"
    return "roadmap"


def _render_single_guide_html(title: str, pdf_rel: str, logo_rel: str, size_mb: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} · Data AI Mentor</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg: #0D1117; --card: #161B22; --border: #30363D;
      --ink: #F0F6FC; --muted: #8B949E; --accent: #58A6FF; --green: #3FB950;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Plus Jakarta Sans', -apple-system, sans-serif;
      background: var(--bg); color: var(--ink); padding: 16px;
      display: flex; justify-content: center; min-height: 100vh;
    }}
    .container {{ width: 100%; max-width: 520px; display: flex; flex-direction: column; gap: 20px; padding: 16px 0 40px; }}
    .header {{ display: flex; align-items: center; gap: 14px; }}
    .logo {{ width: 54px; height: 54px; border-radius: 50%; border: 2px solid var(--accent); }}
    .brand-title {{ font-size: 20px; font-weight: 800; }}
    .brand-sub {{ font-size: 13px; color: var(--muted); font-family: 'JetBrains Mono', monospace; }}
    .hero-card {{
      background: linear-gradient(180deg, #1C2333 0%, var(--card) 100%);
      border: 1px solid var(--border); border-radius: 22px; padding: 28px 22px;
      text-align: center; box-shadow: 0 16px 36px rgba(0, 0, 0, 0.35);
    }}
    .hero-badge {{
      display: inline-block; padding: 5px 14px; border-radius: 999px;
      background: rgba(63, 185, 80, 0.22); color: var(--green);
      font-size: 12px; font-weight: 700; margin-bottom: 14px;
    }}
    .hero-title {{ font-size: 25px; font-weight: 800; line-height: 1.25; margin-bottom: 10px; color: #FFF; }}
    .hero-desc {{ font-size: 14px; color: var(--muted); margin-bottom: 22px; }}
    .btn-main {{
      width: 100%; background: #238636; color: #FFF; font-size: 17px; font-weight: 700;
      padding: 16px 24px; border-radius: 14px; text-decoration: none;
      display: flex; align-items: center; justify-content: center; gap: 10px;
      box-shadow: 0 8px 20px rgba(63, 185, 80, 0.25);
    }}
    .btn-secondary {{
      width: 100%; margin-top: 10px; background: transparent; color: var(--accent);
      border: 1px solid var(--border); font-size: 14px; font-weight: 600;
      padding: 12px; border-radius: 12px; text-decoration: none;
      display: flex; align-items: center; justify-content: center; gap: 6px;
    }}
    .footer {{ text-align: center; font-size: 13px; color: var(--muted); margin-top: 14px; }}
    .footer a {{ color: var(--accent); text-decoration: none; font-weight: 600; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <img src="{logo_rel}" alt="Data AI Mentor" class="logo" />
      <div>
        <div class="brand-title">Data AI Mentor</div>
        <div class="brand-sub">@dataaimentor · Requested PDF Guide</div>
      </div>
    </div>
    <div class="hero-card">
      <span class="hero-badge">📥 20-PAGE PDF · {size_mb}</span>
      <h1 class="hero-title">{title}</h1>
      <p class="hero-desc">Your requested study guide with production architecture, clean Python code &amp; best practices.</p>
      <a href="{pdf_rel}" download class="btn-main">📥 Download 20-Page PDF</a>
      <a href="{pdf_rel}" target="_blank" class="btn-secondary">👁️ Preview Online in Browser</a>
    </div>
    <div class="footer">
      Follow <a href="https://instagram.com/dataaimentor" target="_blank">@dataaimentor</a> on Instagram for daily guides.
    </div>
  </div>
</body>
</html>
"""


def build_site() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    if (ASSETS / "logo.png").exists():
        shutil.copy2(ASSETS / "logo.png", DOCS / "logo.png")

    pdfs = sorted(ARCHIVE.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not pdfs:
        pdfs = list((ROOT / "output").glob("*.pdf"))

    latest_pdf = pdfs[0] if pdfs else None
    if latest_pdf:
        shutil.copy2(latest_pdf, DOCS / "latest.pdf")

    # Map posts/*.json metadata by slug
    title_by_slug: dict[str, str] = {}
    for pfile in POSTS.glob("*.json"):
        try:
            pdata = json.loads(pfile.read_text(encoding="utf-8"))
            if pdata.get("slug") and pdata.get("title"):
                title_by_slug[pdata["slug"]] = pdata["title"]
        except Exception:
            pass

    guides_data = []
    seen_keywords: set[str] = set()
    for pdf in pdfs:
        tag = pdf.stem
        shutil.copy2(pdf, DOCS / f"{tag}.pdf")
        slug = tag[len("guide-YYYY-MM-DD-"):] if len(tag) > 17 and tag.startswith("guide-") else tag
        title = title_by_slug.get(slug) or slug.replace("-", " ").title()
        keyword = _keyword_for_slug(slug)
        size_mb = f"{pdf.stat().st_size / (1024 * 1024):.1f} MB"

        # Dedicated subpage by slug: /guides/<slug>/
        slug_dir = DOCS / slug
        slug_dir.mkdir(parents=True, exist_ok=True)
        (slug_dir / "index.html").write_text(
            _render_single_guide_html(title, f"../{tag}.pdf", "../logo.png", size_mb),
            encoding="utf-8",
        )

        # Dedicated subpage by keyword (latest matching PDF): /guides/<keyword>/
        if keyword not in seen_keywords:
            seen_keywords.add(keyword)
            kw_dir = DOCS / keyword
            kw_dir.mkdir(parents=True, exist_ok=True)
            (kw_dir / "index.html").write_text(
                _render_single_guide_html(title, f"../{tag}.pdf", "../logo.png", size_mb),
                encoding="utf-8",
            )

        guides_data.append({"tag": tag, "slug": slug, "keyword": keyword, "title": title, "size_mb": size_mb})

    latest = guides_data[0] if guides_data else {"tag": "latest", "title": "Data & AI Roadmap", "size_mb": "3.8 MB"}
    guides_html = "\n".join(
        f"""<div class="guide-item" data-kw="{g['keyword']}" data-slug="{g['slug']}">
          <div class="guide-meta">
            <span class="guide-badge">20 PAGES · #{g['keyword'].upper()}</span>
            <h3 class="guide-name">{g['title']}</h3>
            <span class="guide-size">{g['size_mb']} · Full Architecture &amp; Code</span>
          </div>
          <a href="./{g['tag']}.pdf" download class="btn-download-sm">Download ↓</a>
        </div>"""
        for g in guides_data
    )

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Data AI Mentor · Free 20-Page Study Guides</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg: #0D1117; --card-bg: #161B22; --card-border: #30363D;
      --ink: #F0F6FC; --muted: #8B949E; --accent: #58A6FF; --green: #3FB950;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Plus Jakarta Sans', -apple-system, sans-serif;
      background: var(--bg); color: var(--ink); line-height: 1.5; padding: 16px;
      display: flex; flex-direction: column; align-items: center; min-height: 100vh;
    }}
    .container {{ width: 100%; max-width: 520px; display: flex; flex-direction: column; gap: 20px; padding: 12px 0 40px; }}
    .header {{ display: flex; align-items: center; gap: 14px; padding-bottom: 8px; }}
    .logo {{ width: 54px; height: 54px; border-radius: 50%; border: 2px solid var(--accent); background: #000; }}
    .brand-title {{ font-size: 20px; font-weight: 800; letter-spacing: -0.02em; }}
    .brand-sub {{ font-size: 13px; color: var(--muted); font-family: 'JetBrains Mono', monospace; }}
    .hero-card {{
      background: linear-gradient(180deg, #1C2333 0%, var(--card-bg) 100%);
      border: 1px solid var(--card-border); border-radius: 20px; padding: 26px 22px;
      display: flex; flex-direction: column; align-items: center; text-align: center;
      box-shadow: 0 16px 36px rgba(0, 0, 0, 0.35);
    }}
    .hero-badge {{
      display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px;
      border-radius: 999px; background: rgba(63, 185, 80, 0.25); color: var(--green);
      font-size: 12px; font-weight: 700; margin-bottom: 14px;
    }}
    .hero-title {{ font-size: 24px; font-weight: 800; line-height: 1.25; margin-bottom: 10px; color: #FFF; }}
    .hero-desc {{ font-size: 14px; color: var(--muted); margin-bottom: 22px; }}
    .btn-main {{
      width: 100%; background: #238636; color: #FFF; font-size: 17px; font-weight: 700;
      padding: 16px 24px; border-radius: 14px; text-decoration: none;
      display: flex; align-items: center; justify-content: center; gap: 10px;
      box-shadow: 0 8px 20px rgba(63, 185, 80, 0.25);
    }}
    .btn-secondary {{
      width: 100%; margin-top: 10px; background: transparent; color: var(--accent);
      border: 1px solid var(--card-border); font-size: 14px; font-weight: 600;
      padding: 12px; border-radius: 12px; text-decoration: none;
      display: flex; align-items: center; justify-content: center; gap: 6px;
    }}
    .section-title {{ font-size: 15px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; margin-top: 8px; }}
    .guides-list {{ display: flex; flex-direction: column; gap: 10px; }}
    .guide-item {{
      background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 14px;
      padding: 16px 18px; display: flex; align-items: center; justify-content: space-between; gap: 14px;
    }}
    .guide-meta {{ display: flex; flex-direction: column; gap: 4px; }}
    .guide-badge {{ font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--accent); font-weight: 700; }}
    .guide-name {{ font-size: 15px; font-weight: 700; color: var(--ink); }}
    .guide-size {{ font-size: 12px; color: var(--muted); }}
    .btn-download-sm {{
      background: var(--card-border); color: var(--ink); font-size: 13px; font-weight: 600;
      padding: 8px 14px; border-radius: 8px; text-decoration: none; white-space: nowrap;
    }}
    .footer {{ text-align: center; font-size: 13px; color: var(--muted); margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--card-border); }}
    .footer a {{ color: var(--accent); text-decoration: none; font-weight: 600; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <img src="./logo.png" alt="Data AI Mentor" class="logo" />
      <div>
        <div class="brand-title">Data AI Mentor</div>
        <div class="brand-sub">@dataaimentor · Free Study Vault</div>
      </div>
    </div>
    <div class="hero-card">
      <span class="hero-badge" id="heroBadge">⚡ LATEST RELEASE · 20 HIGH-YIELD PAGES</span>
      <h1 class="hero-title" id="heroTitle">{latest['title']}</h1>
      <p class="hero-desc">Includes production architecture diagrams, clean Python implementations &amp; best practices.</p>
      <a href="./latest.pdf" download class="btn-main" id="heroDownload">📥 Download 20-Page PDF</a>
      <a href="./latest.pdf" target="_blank" class="btn-secondary" id="heroPreview">👁️ Preview Online in Browser</a>
    </div>
    <div class="section-title" id="vaultHeading">All Study Guides ({len(guides_data)})</div>
    <div class="guides-list" id="guidesList">{guides_html}</div>
    <div class="footer">
      Created with ❤️ by <a href="https://instagram.com/dataaimentor" target="_blank">@dataaimentor</a>
    </div>
  </div>
  <script>
    const q = new URLSearchParams(window.location.search).get('guide');
    if (q) {{
      const kw = q.toLowerCase().trim();
      const guides = {json.dumps(guides_data)};
      const match = guides.find(g => g.keyword === kw || g.slug === kw);
      if (match) {{
        document.getElementById('heroBadge').textContent = '📥 REQUESTED PDF · 20 PAGES';
        document.getElementById('heroTitle').textContent = match.title;
        document.getElementById('heroDownload').href = './' + match.tag + '.pdf';
        document.getElementById('heroPreview').href = './' + match.tag + '.pdf';
        document.getElementById('vaultHeading').style.display = 'none';
        document.getElementById('guidesList').style.display = 'none';
      }}
    }}
  </script>
</body>
</html>
"""
    (DOCS / "index.html").write_text(index_html, encoding="utf-8")
    print(f"Generated docs/index.html + {len(seen_keywords)} keyword pages + {len(guides_data)} slug pages")


if __name__ == "__main__":
    build_site()
