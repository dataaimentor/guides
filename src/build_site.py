"""Build the GitHub Pages mobile web reader for Data AI Mentor study guides.

Generates docs/index.html and copies the newest PDF to docs/latest.pdf so
Instagram DM recipients always have a single permanent, clean URL.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "archive"
DOCS = ROOT / "docs"
POSTS = ROOT / "posts"
HISTORY = ROOT / "history.json"
ASSETS = ROOT / "assets"


def build_site() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)

    # Copy logo
    if (ASSETS / "logo.png").exists():
        shutil.copy2(ASSETS / "logo.png", DOCS / "logo.png")

    # Find all PDFs in archive
    pdfs = sorted(ARCHIVE.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not pdfs:
        # Fallback to sample or output
        out_pdfs = list((ROOT / "output").glob("*.pdf"))
        if out_pdfs:
            pdfs = out_pdfs

    latest_pdf = pdfs[0] if pdfs else None
    if latest_pdf:
        shutil.copy2(latest_pdf, DOCS / "latest.pdf")

    # Read history / posted list
    posted = []
    if HISTORY.exists():
        try:
            posted = json.loads(HISTORY.read_text(encoding="utf-8")).get("posted", [])
        except Exception:
            posted = []

    latest_tag = latest_pdf.stem if latest_pdf else "guide"
    latest_title = latest_tag.replace("guide-", "").replace("-", " ").title()

    # Look up metadata from posts folder if available
    for pfile in POSTS.glob("*.json"):
        try:
            pdata = json.loads(pfile.read_text(encoding="utf-8"))
            if pdata.get("slug") and pdata.get("slug") in latest_tag:
                latest_title = pdata.get("title", latest_title)
                break
        except Exception:
            pass

    # Build guides list
    guides_html = []
    for pdf in pdfs:
        tag = pdf.stem
        shutil.copy2(pdf, DOCS / f"{tag}.pdf")
        name = tag.replace("guide-", "").replace("-", " ").title()
        size_mb = f"{pdf.stat().st_size / (1024 * 1024):.1f} MB"
        guides_html.append(f"""
          <div class="guide-item">
            <div class="guide-meta">
              <span class="guide-badge">20 PAGES</span>
              <h3 class="guide-name">{name}</h3>
              <span class="guide-size">{size_mb} · Full Architecture & Code</span>
            </div>
            <a href="./{tag}.pdf" download class="btn-download-sm">Download ↓</a>
          </div>
        """)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Data AI Mentor · Free 20-Page Study Guides</title>
  <meta name="description" content="Download production-grade Data & AI engineering study guides by @dataaimentor.">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg: #0D1117;
      --card-bg: #161B22;
      --card-border: #30363D;
      --ink: #F0F6FC;
      --muted: #8B949E;
      --accent: #58A6FF;
      --accent-glow: rgba(88, 166, 255, 0.22);
      --green: #3FB950;
      --green-glow: rgba(63, 185, 80, 0.25);
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Plus Jakarta Sans', -apple-system, sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.5;
      padding: 16px;
      display: flex;
      flex-direction: column;
      align-items: center;
      min-height: 100vh;
    }}
    .container {{
      width: 100%;
      max-width: 520px;
      display: flex;
      flex-direction: column;
      gap: 20px;
      padding: 12px 0 40px;
    }}
    .header {{
      display: flex;
      align-items: center;
      gap: 14px;
      padding-bottom: 8px;
    }}
    .logo {{
      width: 54px;
      height: 54px;
      border-radius: 50%;
      border: 2px solid var(--accent);
      background: #000;
    }}
    .brand-title {{
      font-size: 20px;
      font-weight: 800;
      letter-spacing: -0.02em;
    }}
    .brand-sub {{
      font-size: 13px;
      color: var(--muted);
      font-family: 'JetBrains Mono', monospace;
    }}
    .hero-card {{
      background: linear-gradient(180deg, #1C2333 0%, var(--card-bg) 100%);
      border: 1px solid var(--card-border);
      border-radius: 20px;
      padding: 26px 22px;
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      box-shadow: 0 16px 36px rgba(0, 0, 0, 0.35);
      position: relative;
      overflow: hidden;
    }}
    .hero-badge {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 12px;
      border-radius: 999px;
      background: var(--green-glow);
      color: var(--green);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.04em;
      margin-bottom: 14px;
    }}
    .hero-title {{
      font-size: 24px;
      font-weight: 800;
      line-height: 1.25;
      margin-bottom: 10px;
      color: #FFFFFF;
    }}
    .hero-desc {{
      font-size: 14px;
      color: var(--muted);
      margin-bottom: 22px;
    }}
    .btn-main {{
      width: 100%;
      background: #238636;
      color: #FFFFFF;
      font-size: 17px;
      font-weight: 700;
      padding: 16px 24px;
      border-radius: 14px;
      text-decoration: none;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      box-shadow: 0 8px 20px var(--green-glow);
      transition: transform 0.15s ease, background 0.15s ease;
    }}
    .btn-main:active {{
      transform: scale(0.98);
      background: #2EA043;
    }}
    .btn-secondary {{
      width: 100%;
      margin-top: 10px;
      background: transparent;
      color: var(--accent);
      border: 1px solid var(--card-border);
      font-size: 14px;
      font-weight: 600;
      padding: 12px;
      border-radius: 12px;
      text-decoration: none;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
    }}
    .section-title {{
      font-size: 16px;
      font-weight: 700;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin: 10px 0 4px;
    }}
    .guides-list {{
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}
    .guide-item {{
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      padding: 16px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
    }}
    .guide-meta {{
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}
    .guide-badge {{
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      color: var(--accent);
      font-weight: 700;
    }}
    .guide-name {{
      font-size: 15px;
      font-weight: 700;
      color: var(--ink);
    }}
    .guide-size {{
      font-size: 12px;
      color: var(--muted);
    }}
    .btn-download-sm {{
      background: var(--card-border);
      color: var(--ink);
      font-size: 13px;
      font-weight: 600;
      padding: 8px 14px;
      border-radius: 8px;
      text-decoration: none;
      white-space: nowrap;
    }}
    .footer {{
      text-align: center;
      font-size: 13px;
      color: var(--muted);
      margin-top: 20px;
      padding-top: 16px;
      border-top: 1px solid var(--card-border);
    }}
    .footer a {{
      color: var(--accent);
      text-decoration: none;
      font-weight: 600;
    }}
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
      <span class="hero-badge">⚡ LATEST RELEASE · 20 HIGH-YIELD PAGES</span>
      <h1 class="hero-title">{latest_title}</h1>
      <p class="hero-desc">Includes production architecture diagrams, clean Python implementations, and end-to-end best practices.</p>
      
      <a href="./latest.pdf" download class="btn-main">
        <span>📥</span>
        <span>Download 20-Page PDF</span>
      </a>
      <a href="./latest.pdf" target="_blank" class="btn-secondary">
        <span>👁️</span>
        <span>Preview Online in Browser</span>
      </a>
    </div>

    <div class="section-title">All Study Guides ({len(pdfs)})</div>
    <div class="guides-list">
      {''.join(guides_html)}
    </div>

    <div class="footer">
      Created with ❤️ by <a href="https://instagram.com/dataaimentor" target="_blank">@dataaimentor</a><br/>
      Follow on Instagram for daily production engineering guides.
    </div>
  </div>
</body>
</html>
"""
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    print(f"Generated docs/index.html with {len(pdfs)} study guides and docs/latest.pdf")


if __name__ == "__main__":
    build_site()
