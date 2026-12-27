"""PDF studio: every keyword guide PDF gets its own design (owner, 27 Dec 2026).

The page system follows the @thepracticai cheatsheet carousels he named as
the bar (teardown: claude.ai/artifact/KzHrRvPh2uoGSj1tvUUCn2): carousel-shaped
4:5 pages, a running header and page counter, a big section marker beside the
title, short paragraphs, tinted meaning boxes, dark code blocks, dark-header
tables. We take the system, never their words, art or box labels.

His rule: like the reels, each PDF changes its design, structure, fonts and
colours. pick_design() chooses a palette, font pair, cover layout, heading
style, paper tone, box labels, bullet and code styles, cover diagram,
backdrop and a book plan (the order the content is taught in), and avoids
whatever the last few PDFs used. Every PDF keeps his brand rule: our logo on
the cover and on the last page, clickable @dataaimentor and @dataainews links
and a follow line.

Pages are drawn with Pillow (free OFL fonts from fonts/) and saved as one PDF.
"""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont

ROOT = next((d for d in Path(__file__).resolve().parents if (d / "assets" / "logo.png").exists()),
            Path(__file__).resolve().parents[1])
FONT_DIRS = [ROOT / "fonts" / "design", ROOT / "fonts", ROOT / "fonts" / "guides" / "design",
             ROOT / "fonts" / "guides"]
LOGO = ROOT / "assets" / "logo.png"

BASE_W, BASE_H = 1080, 1350          # Instagram 4:5, same shape as a carousel slide
SCALE = 1.5                          # draw at 1620 x 2025 for crisp zoom
M = 72                               # outer margin (base px)

NAVY = (28, 23, 63)
NAVY_2 = (38, 33, 82)
PERI = (139, 147, 216)               # muted periwinkle accent
PERI_SOFT = (201, 196, 240)
VIOLET = (74, 31, 224)
INK = (15, 13, 31)
SLATE = (91, 100, 120)
PAPER = (255, 255, 255)
TINT = (243, 242, 253)
CODE_BG = (22, 19, 48)
CODE_FG = (226, 228, 245)
GRID = (34, 29, 72)
LINE_DARK = (70, 66, 120)
MUTED_DARK = (150, 150, 200)
TEXT_SOFT = (214, 216, 240)
BAND = (20, 16, 46)
NUM = PERI            # big section numbers on white pages
HERO = "pipeline"
BACKDROP = "grid"

# Every PDF gets its own look (25 Dec 2026): palette + hero + backdrop,
# picked from the keyword so the same guide always looks the same.
# name, dark ground, accent on dark, soft accent, deep accent for white pages
THEMES = [
    ("slate-periwinkle", (28, 23, 63), (139, 147, 216), (201, 196, 240), (74, 31, 224)),
    ("ink-amber", (20, 22, 28), (245, 166, 35), (255, 221, 160), (184, 104, 0)),
    ("forest-mint", (12, 40, 34), (94, 207, 160), (190, 240, 215), (10, 128, 88)),
    ("oxblood-coral", (48, 16, 24), (255, 128, 104), (255, 205, 190), (190, 50, 38)),
    ("midnight-cyan", (10, 24, 46), (64, 196, 232), (180, 232, 248), (0, 112, 160)),
    ("plum-gold", (44, 20, 52), (232, 190, 90), (245, 226, 170), (140, 56, 162)),
    ("charcoal-lime", (26, 28, 30), (180, 220, 60), (225, 245, 170), (78, 128, 14)),
    ("navy-rose", (18, 26, 58), (240, 120, 170), (250, 200, 222), (190, 36, 104)),
    ("teal-sand", (8, 44, 50), (232, 200, 140), (246, 230, 200), (0, 118, 122)),
    ("graphite-orange", (30, 30, 36), (255, 140, 60), (255, 210, 170), (204, 84, 0)),
    ("indigo-sky", (24, 22, 72), (120, 190, 255), (200, 228, 255), (40, 90, 200)),
    ("espresso-peach", (40, 26, 20), (255, 176, 130), (255, 220, 196), (176, 80, 40)),
]
HEROES = ("pipeline", "cards", "stack")
BACKDROPS = ("grid", "dots", "diagonal")
# (name, heading font, body font, mono font); a pair is used only when its files exist
FONT_PAIRS = [
    ("manrope-inter", "Manrope.ttf", "Inter.ttf", "JetBrainsMono-Regular.ttf"),
    ("sora-dmsans", "Sora.ttf", "DMSans.ttf", "IBMPlexMono.ttf"),
    ("outfit-inter", "Outfit.ttf", "Inter.ttf", "FiraCode.ttf"),
    ("grotesk-plex", "SpaceGrotesk.ttf", "IBMPlexSans.ttf", "IBMPlexMono.ttf"),
    ("fraunces-dmsans", "Fraunces.ttf", "DMSans.ttf", "IBMPlexMono.ttf"),
    ("syne-inter", "Syne.ttf", "Inter.ttf", "FiraCode.ttf"),
    ("unbounded-dmsans", "Unbounded.ttf", "DMSans.ttf", "JetBrainsMono-Regular.ttf"),
    ("archivo-plex", "Archivo.ttf", "IBMPlexSans.ttf", "FiraCode.ttf"),
    ("anton-inter", "Anton.ttf", "Inter.ttf", "JetBrainsMono-Regular.ttf"),
]
COVERS = ("hero", "split", "poster", "paper", "photo-top", "photo-frame", "photo-full", "sidebar", "mosaic",
          "bignumber", "terminal", "magazine", "ticket", "orbit", "stripes", "blueprint", "checklist",
          "shelf", "seal", "type", "vflow", "bars")
HEADINGS = ("number", "rail", "band")
PAPERS = {"white": (255, 255, 255), "warm": (252, 249, 242), "cool": (245, 247, 252)}
BOX_SETS = {  # our own labels, never PracticAI's
    "work": {"job": "On the job", "tip": "Interview tip", "prove": "Try it yourself", "warn": "Watch out"},
    "field": {"job": "In production", "tip": "Say this in an interview", "prove": "Quick check",
              "warn": "Common trap"},
    "mentor": {"job": "Real-world picture", "tip": "Mentor note", "prove": "Your turn", "warn": "Easy to miss"},
}
BULLETS = ("dot", "square", "arrow")
CODE_STYLES = ("window", "rail")
# Book plans change the structure: the order a topic is taught in.
PLANS = {
    "course": "Teach it like a short course: big picture, an everyday analogy, the core ideas one by one, "
              "a worked example step by step, a code walk-through, common mistakes, trade-offs, practice "
              "exercises with answers, interview questions and a one-page cheat sheet.",
    "casebook": "Open with a realistic incident at a data team (no real company names), find the root cause, "
                "then teach the concept that prevents it, show the fix with code, add a prevention checklist, "
                "two variations of the incident, drills with answers, interview questions and a cheat sheet.",
    "field-guide": "Start with a one-page cheat sheet, then a decision guide (when to use what), then a deep dive "
                   "on each key idea with code, hands-on labs with answers, a self-check quiz, interview "
                   "questions and a glossary of the terms used.",
    "drill": "Build it around 12 to 15 practice questions that get harder: each with the question, the answer, "
             "why it is the answer and a short code or query where it helps; open with a two-page primer and "
             "close with interview questions and a cheat sheet.",
}
FONT_PAIR = FONT_PAIRS[0]
COVER, HEADING, BULLET, CODE_STYLE, PLAN = "hero", "number", "dot", "window", "course"
TABLE_HEAD = None


def _mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def _font_file(name: str) -> Path | None:
    for d in FONT_DIRS:
        if (d / name).exists():
            return d / name
    return None


def available_font_pairs() -> list[tuple]:
    return [fp for fp in FONT_PAIRS if all(_font_file(f) for f in fp[1:])]


AXES = {
    "palette": lambda: [t[0] for t in THEMES],
    "fonts": lambda: [fp[0] for fp in available_font_pairs()] or [FONT_PAIRS[0][0]],
    "cover": lambda: [c for c in COVERS if not c.startswith("photo") or ART_DIR.exists()],
    "heading": lambda: list(HEADINGS),
    "paper": lambda: list(PAPERS),
    "boxes": lambda: list(BOX_SETS),
    "bullet": lambda: list(BULLETS),
    "code": lambda: list(CODE_STYLES),
    "hero": lambda: list(HEROES),
    "backdrop": lambda: list(BACKDROPS),
    "plan": lambda: list(PLANS),
}


def pick_design(key: str, recent: list[dict] | None = None, avoid: int = 3) -> dict:
    """A fresh design for this PDF: every axis avoids the values the last
    `avoid` PDFs used (when the axis has enough options), and the choice is
    seeded by key so the same PDF rebuilt later keeps its look."""
    import hashlib
    import random
    rng = random.Random(int(hashlib.sha256(str(key).encode()).hexdigest()[:16], 16))
    recent = [r for r in (recent or []) if isinstance(r, dict)]
    design = {}
    for axis, options in AXES.items():
        opts = options()
        # covers: with ~20 of them, none of the last 10 comes back (owner, 27 Dec 2026)
        n = {"cover": 10, "palette": 6}.get(axis, avoid)
        used = {r.get(axis) for r in recent[-n:]} if n else set()
        fresh = [o for o in opts if o not in used] or opts
        design[axis] = rng.choice(fresh)
    return design


def apply_design(design: dict) -> dict:
    """Set the module's drawing state from a design (see pick_design)."""
    g = globals()
    name = design.get("palette")
    t = next((x for x in THEMES if x[0] == name), THEMES[0])
    apply_theme({"name": t[0], "dark": t[1], "accent": t[2], "soft": t[3], "deep": t[4],
                 "hero": design.get("hero", "pipeline"), "backdrop": design.get("backdrop", "grid")})
    pairs = available_font_pairs() or FONT_PAIRS[:1]
    fp = next((x for x in pairs if x[0] == design.get("fonts")), pairs[0])
    paper = PAPERS.get(design.get("paper"), PAPERS["white"])
    labels = BOX_SETS.get(design.get("boxes"), BOX_SETS["work"])
    g.update(FONT_PAIR=fp, COVER=design.get("cover", "hero"), HEADING=design.get("heading", "number"),
             BULLET=design.get("bullet", "dot"), CODE_STYLE=design.get("code", "window"),
             PLAN=design.get("plan", "course"), PAPER=paper,
             TINT=_mix(g["VIOLET"], paper, 0.92),
             TABLE_HEAD=g["NAVY"] if (sum(map(ord, str(name))) % 2) else g["VIOLET"])
    for k, (bg, fg, _old) in list(BOXES.items()):
        BOXES[k] = (BOXES[k][0], BOXES[k][1], labels[k])
    BOXES["job"] = (g["TINT"], g["VIOLET"], labels["job"])
    _FONT_CACHE.clear()
    return {**design, "fonts": fp[0]}


def design_tag(design: dict) -> str:
    """Compact text stored in the PDF so later builds can avoid this look."""
    return "DESIGN " + ";".join(f"{k}={design[k]}" for k in sorted(design))


def read_design(pdf: bytes) -> dict | None:
    m = re.search(rb"DESIGN ([a-z]+=[A-Za-z0-9_.-]+(?:;[a-z]+=[A-Za-z0-9_.-]+)*)", pdf or b"")
    if not m:
        return None
    return dict(kv.split("=", 1) for kv in m.group(1).decode().split(";"))


def pick_theme(key: str) -> dict:
    import hashlib
    h = int(hashlib.sha256(str(key).encode()).hexdigest()[:12], 16)
    name, dark, acc, soft, deep = THEMES[h % len(THEMES)]
    return {"name": name, "dark": dark, "accent": acc, "soft": soft, "deep": deep,
            "hero": HEROES[(h // 8) % len(HEROES)],
            "backdrop": BACKDROPS[(h // 24) % len(BACKDROPS)]}


def apply_theme(t: dict) -> None:
    g = globals()
    dark, acc, soft, deep = t["dark"], t["accent"], t["soft"], t["deep"]
    g.update(NAVY=dark, NAVY_2=_mix(dark, (255, 255, 255), 0.07), PERI=acc, PERI_SOFT=soft,
             VIOLET=deep, NUM=deep, TINT=_mix(deep, (255, 255, 255), 0.93),
             CODE_BG=_mix(dark, (0, 0, 0), 0.25), GRID=_mix(dark, (255, 255, 255), 0.04),
             LINE_DARK=_mix(dark, acc, 0.35), MUTED_DARK=_mix(acc, (255, 255, 255), 0.35),
             TEXT_SOFT=_mix(soft, (255, 255, 255), 0.4), BAND=_mix(dark, (0, 0, 0), 0.3),
             HERO=t["hero"], BACKDROP=t["backdrop"])
    BOXES["job"] = (TINT, deep, "On the job")
BOXES = {  # meaning colours only inside meaning boxes
    "tip": ((255, 246, 222), (181, 71, 8), "Interview tip"),
    "job": ((236, 234, 252), (74, 31, 224), "On the job"),
    "prove": ((231, 246, 236), (31, 122, 63), "Prove it"),
    "warn": ((253, 236, 236), (180, 35, 24), "Watch out"),
}
INSTAGRAM_URL = "https://www.instagram.com/dataaimentor/"
NEWS_URL = "https://www.instagram.com/dataainews/"
GUMROAD_URL = "https://dataaimentor.gumroad.com/"
FOLLOW_ACCOUNTS = [  # (handle, where, clickable link); owner: every account clickable
    ("@dataaimentor", "Instagram · Facebook · Threads  ·  tap to follow", INSTAGRAM_URL),
    ("@dataainews", "Daily Data & AI news on Instagram  ·  tap to follow", NEWS_URL),
]
FOLLOW_LINE = "FOLLOW OUR ACCOUNTS"


def brand_problems(pdf: bytes) -> list[str]:
    """Owner's standing rule (25 Dec 2026) for every book and guide PDF: a
    cover with our small logo, a last page with our logo, clickable links to
    our Instagram accounts and a follow line. Returns what's missing."""
    import re
    probs = []
    uris = set(re.findall(rb"/URI\s*\(([^)]*)\)", pdf))
    for handle, _, url in FOLLOW_ACCOUNTS:
        if url.encode() not in uris:
            probs.append(f"no clickable link to {handle}")
    if b"BRAND logo-cover logo-closing" not in pdf:
        probs.append("logo missing on the cover or the last page")
    text = pdf.upper()
    if b"FOLLOW" not in text:
        probs.append("no follow line")
    return probs


def _s(v: float) -> int:
    return int(round(v * SCALE))


_FONT_CACHE: dict[tuple, ImageFont.FreeTypeFont] = {}


def font(kind: str, size: float) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    px = _s(size)
    _name, head, body, mono = FONT_PAIR
    if kind == "mono":
        f = ImageFont.truetype(str(_font_file(mono)), px)
    else:
        f = ImageFont.truetype(str(_font_file(head if kind == "xbold" else body)), px)
        wanted = {"xbold": ["ExtraBold", "Black", "Bold"], "bold": ["Bold", "SemiBold", "ExtraBold"],
                  "semi": ["SemiBold", "Medium", "Bold"], "medium": ["Medium", "Regular"],
                  "regular": ["Regular"]}[kind]
        try:
            names = [n.decode() if isinstance(n, bytes) else n for n in f.get_variation_names()]
            for w in wanted:
                if w in names:
                    f.set_variation_by_name(w)
                    break
        except Exception:  # static font file: keep its own weight
            pass
    _FONT_CACHE[key] = f
    return f


# ---------------------------------------------------------------- text utils
def _runs(text: str, bold_lead: bool) -> list[tuple[str, bool]]:
    """Split 'Lead: rest' into a bold lead run and a regular run; **words**
    anywhere are bold too."""
    if "**" in text:
        parts = re.split(r"\*\*(.+?)\*\*", text)
        runs = [(t, i % 2 == 1) for i, t in enumerate(parts) if t]
        return [(t.replace("**", ""), b) for t, b in runs]
    if bold_lead:
        m = re.match(r"^([^:]{2,48}:)(\s.*)$", text)
        if m:
            return [(m.group(1), True), (m.group(2), False)]
    return [(text, False)]


def wrap_runs(runs: list[tuple[str, bool]], width: float, size: float,
              reg: str = "regular", bold: str = "bold") -> list[list[tuple[str, bool]]]:
    """Greedy word wrap of styled runs into lines that fit width (base px)."""
    words: list[tuple[str, bool]] = []
    for text, b in runs:
        for i, w in enumerate(re.split(r"(\s+)", text)):
            if w and not w.isspace():
                words.append((w, b))
    lines: list[list[tuple[str, bool]]] = [[]]
    cur = 0.0
    space = font(reg, size).getlength(" ") / SCALE
    for w, b in words:
        wl = font(bold if b else reg, size).getlength(w) / SCALE
        add = wl if not lines[-1] else space + wl
        if lines[-1] and cur + add > width:
            lines.append([(w, b)]); cur = wl
        else:
            lines[-1].append((w, b)); cur += add
    return [ln for ln in lines if ln]


def draw_runs(d: ImageDraw.ImageDraw, x: float, y: float, line, size, col,
              reg="regular", bold="bold", bold_col=None) -> None:
    cx = x
    space = font(reg, size).getlength(" ") / SCALE
    for i, (w, b) in enumerate(line):
        if i:
            cx += space
        f = font(bold if b else reg, size)
        d.text((_s(cx), _s(y)), w, font=f, fill=(bold_col or col) if b else col)
        cx += f.getlength(w) / SCALE


def wrap_plain(text: str, kind: str, size: float, width: float) -> list[str]:
    return [" ".join(w for w, _ in ln) for ln in wrap_runs([(text, False)], width, size, kind, kind)]


# ---------------------------------------------------------------- blocks
_GLYPHS = {"✓": "", "✗": "", "✔": "", "✘": "", "❌": "", "✅": "", "→": "->",
           # dashes and spaces many fonts draw as empty boxes
           "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": " - ", "\u2212": "-",
           "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u200b": ""}


def clean_code(text: str) -> str:
    for k in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2212"):
        text = text.replace(k, "-")
    return text.replace("\u2014", "--").replace("\u00a0", " ").replace("\u202f", " ").replace("\u200b", "")


def _clean(text: str) -> str:
    """Drop symbols Manrope has no glyph for (they print as empty boxes)."""
    for k, v in _GLYPHS.items():
        text = text.replace(k, v)
    return re.sub(r"\s{2,}", " ", text).replace("- ->", "->").strip() if text.strip() else text


def blocks(sections: Iterable[tuple[str, list[str]]]):
    """(heading, [(kind, text)]) per section; kinds mirror per_reel._blocks."""
    for heading, lines in sections:
        out, code = [], []
        for raw in lines:
            raw = str(raw).rstrip()
            if raw.startswith("    ") and raw.strip():
                code.append(raw[4:]); continue
            if code:
                out.append(("code", "\n".join(code))); code = []
            if not raw.strip():
                continue
            t = _clean(raw.strip())
            if t.startswith("- [ ]"):
                out.append(("check", t[5:].strip()))
            elif t.startswith("- "):
                out.append(("bullet", t[2:].strip()))
            elif t.startswith("Q:"):
                out.append(("box:tip", t[2:].strip()))
            elif t.startswith("Prove it:"):
                out.append(("box:prove", t[9:].strip()))
            elif t.startswith("Expected output:"):
                out.append(("box:job", t))
            elif "|" in t and t.count("|") >= 2:
                out.append(("table", t))
            else:
                out.append(("p", t))
        if code:
            out.append(("code", "\n".join(code)))
        # consecutive table rows become one table
        merged = []
        for kind, text in out:
            if kind == "table" and merged and merged[-1][0] == "table":
                merged[-1] = ("table", merged[-1][1] + "\n" + text)
            else:
                merged.append((kind, text))
        yield heading, merged


# ---------------------------------------------------------------- pages
class Page:
    def __init__(self, bg=None):
        bg = PAPER if bg is None else bg
        self.im = Image.new("RGB", (_s(BASE_W), _s(BASE_H)), bg)
        self.d = ImageDraw.Draw(self.im)
        # invisible text layer (x, y, size, text) so the PDF is searchable
        # and code can be copied, like a scanned book with OCR text
        self.texts: list[tuple[float, float, float, str]] = []
        self.im.info["texts"] = self.texts
        self.links: list[tuple[float, float, float, float, str]] = []
        self.im.info["links"] = self.links

    def runs(self, x, y, line, size, col, reg="regular", bold="bold", bold_col=None):
        draw_runs(self.d, x, y, line, size, col, reg, bold, bold_col)
        self.texts.append((x, y, size, " ".join(w for w, _ in line)))

    def rect(self, x, y, w, h, fill, r=0, outline=None, width=1):
        box = [_s(x), _s(y), _s(x + w), _s(y + h)]
        if r:
            self.d.rounded_rectangle(box, radius=_s(r), fill=fill, outline=outline,
                                     width=_s(width) if outline else 0)
        else:
            self.d.rectangle(box, fill=fill, outline=outline)

    def text(self, x, y, s, kind, size, col, anchor="la"):
        self.d.text((_s(x), _s(y)), s, font=font(kind, size), fill=col, anchor=anchor)
        w = font(kind, size).getlength(s) / SCALE
        tx = x - w if anchor[0] == "r" else x - w / 2 if anchor[0] == "m" else x
        ty = y - size / 2 if anchor[1] == "m" else y
        self.texts.append((tx, ty, size, s))

    def tracked(self, x, y, s, kind, size, col, track=0.25):
        cx = x
        f = font(kind, size)
        self.texts.append((x, y, size, s))
        for ch in s:
            self.d.text((_s(cx), _s(y)), ch, font=f, fill=col)
            cx += f.getlength(ch) / SCALE + size * track
        return cx

    def logo(self, x, y, size):
        if not LOGO.exists():
            raise FileNotFoundError(f"logo missing: {LOGO}")  # owner: every book carries our logo
        lg = Image.open(LOGO).convert("RGBA")
        lg = lg.resize((_s(size), _s(size)), Image.LANCZOS)
        self.im.paste(lg, (_s(x), _s(y)), lg)

    def link(self, x, y, w, h, url):
        """Clickable area (base px) that opens url."""
        self.links.append((x, y, w, h, url))

    def backdrop(self):
        if BACKDROP == "dots":
            for gx in range(27, BASE_W, 54):
                for gy in range(27, BASE_H, 54):
                    self.d.ellipse([_s(gx - 1.6), _s(gy - 1.6), _s(gx + 1.6), _s(gy + 1.6)],
                                   fill=_mix(GRID, (255, 255, 255), 0.06))
        elif BACKDROP == "diagonal":
            for k in range(-BASE_H, BASE_W, 46):
                self.d.line([(_s(k), _s(BASE_H)), (_s(k + BASE_H * 0.35), 0)], fill=GRID, width=1)
        else:
            self.grid(GRID)

    def grid(self, col, step=54):
        for gx in range(0, BASE_W, step):
            self.d.line([(_s(gx), 0), (_s(gx), _s(BASE_H))], fill=col, width=1)
        for gy in range(0, BASE_H, step):
            self.d.line([(0, _s(gy)), (_s(BASE_W), _s(gy))], fill=col, width=1)


def _short(text: str, n: int) -> str:
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def _hero(p: Page, nodes: list[str], y0: float) -> None:
    nodes = [_short(_clean(n), 24) for n in nodes][:4] or ["Source", "Bronze", "Silver", "Gold"]
    {"cards": _hero_cards, "stack": _hero_stack}.get(HERO, _hero_pipeline)(p, nodes, y0)


def _hero_cards(p: Page, nodes: list[str], y0: float) -> None:
    """2 x 2 concept cards, first one highlighted, with a check mark rail."""
    nodes = (nodes + ["Test", "Prove", "Ship", "Repeat"])[:4]
    w = (BASE_W - 2 * M - 24) / 2
    for i, label in enumerate(nodes):
        x = M + (i % 2) * (w + 24); y = y0 + (i // 2) * 92
        hi = i == 0
        p.rect(x, y, w, 78, PERI if hi else NAVY_2, r=16)
        p.text(x + 22, y + 39, f"{i + 1:02d}", "mono", 18, NAVY if hi else PERI, anchor="lm")
        p.text(x + 70, y + 39, label, "bold", 24, NAVY if hi else PAPER, anchor="lm")


def _hero_stack(p: Page, nodes: list[str], y0: float) -> None:
    """Layered bars, like a data stack, widest at the bottom."""
    nodes = (nodes + ["Storage", "Compute"])[:4]
    n = len(nodes)
    for i, label in enumerate(nodes):
        w = (BASE_W - 2 * M) * (0.55 + 0.45 * (i + 1) / n)
        x = M; y = y0 + i * 46
        hi = i == 0
        p.rect(x, y, w, 38, PERI if hi else NAVY_2, r=10)
        p.text(x + 20, y + 19, label, "bold", 20, NAVY if hi else PAPER, anchor="lm")
        p.text(x + w - 20, y + 19, f"L{n - i}", "mono", 16, NAVY if hi else PERI, anchor="rm")


def _hero_pipeline(p: Page, nodes: list[str], y0: float) -> None:
    """Our signature hero: a data pipeline, last stage highlighted."""
    while len(nodes) < 3:
        nodes.append(["Check", "Ship"][len(nodes) - 1] if len(nodes) else "Source")
    n = len(nodes)
    gap = 28
    w = (BASE_W - 2 * M - gap * (n - 1)) / n
    h = 120
    for i, label in enumerate(nodes):
        x = M + i * (w + gap)
        last = i == n - 1
        p.rect(x, y0, w, h, PERI if last else NAVY_2, r=18,
               outline=None if last else LINE_DARK, width=2)
        p.text(x + 18, y0 + 18, f"{i + 1:02d}", "mono", 18, NAVY if last else PERI)
        size = 24
        while size > 15 and (len(wrap_plain(label, "bold", size, w - 36)) > 2 or any(
                font("bold", size).getlength(wd) / SCALE > w - 36 for wd in label.split())):
            size -= 1
        for j, ln in enumerate(wrap_plain(label, "bold", size, w - 36)[:2]):
            p.text(x + 18, y0 + 50 + j * (size + 6), ln, "bold", size, NAVY if last else (255, 255, 255))
        if not last:
            ax = x + w + 4
            p.d.line([(_s(ax), _s(y0 + h / 2)), (_s(ax + gap - 8), _s(y0 + h / 2))],
                     fill=PERI, width=_s(3))
            p.d.polygon([(_s(ax + gap - 6), _s(y0 + h / 2)),
                         (_s(ax + gap - 16), _s(y0 + h / 2 - 7)),
                         (_s(ax + gap - 16), _s(y0 + h / 2 + 7))], fill=PERI)
    # rows-in / rows-out rail under the pipeline
    ry = y0 + h + 40
    p.d.line([(_s(M), _s(ry)), (_s(BASE_W - M), _s(ry))], fill=LINE_DARK, width=_s(2))
    p.text(M, ry + 14, "rows in", "mono", 16, MUTED_DARK)
    p.text(BASE_W - M, ry + 14, "rows out, checked", "mono", 16, PERI, anchor="ra")


def cover(title: str, keyword: str, category: str, promise: str, chips: list[str],
          n_pages: int, n_sections: int, action: bool = False, has_code: bool = True) -> Image.Image:
    fn = globals().get("_cover_" + COVER.replace("-", "_"), _cover_hero)
    return fn(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code)


# What the cover says the book is (owner, 27 Dec 2026): the DMed guide is
# free; the 30-40 page book and the series bundle are sold on Gumroad.
COVER_MODE = "free"            # free | full | bundle
_MODE_LABEL = {"free": "FREE GUIDE", "full": "FULL GUIDE", "bundle": "SERIES BUNDLE"}


def label() -> str:
    return _MODE_LABEL.get(COVER_MODE, "FREE GUIDE")


def set_cover_mode(mode: str) -> None:
    global COVER_MODE
    COVER_MODE = mode if mode in _MODE_LABEL else "free"


def _bottom_line(keyword: str) -> str:
    if COVER_MODE == "full":
        return "The complete guide  ·  Data AI Mentor"
    if COVER_MODE == "bundle":
        return "The full series in one bundle"
    return f"Your free guide: {keyword}. Keep this one."


def _pill(category: str) -> str:
    full = f"{label()} · {category.upper()}"
    return full if len(full) <= 30 else label()


def _proof(n_pages: int, n_sections: int, action: bool, has_code: bool) -> str:
    if action:
        return f"{n_pages} pages  ·  checklist first  ·  step by step" + ("  ·  code you can run" if has_code else "")
    return f"{n_pages} pages  ·  {n_sections} sections" + ("  ·  code you can run" if has_code else "") \
        + "  ·  practice with answers"


def _follow_strip(p: Page, fy: float, dark: bool = True) -> None:
    p.rect(M, fy, BASE_W - 2 * M, 88, NAVY_2 if dark else NAVY, r=20)
    p.tracked(M + 30, fy + 18, "FOLLOW OUR ACCOUNTS", "bold", 15, PERI, 0.25)
    handles, tap = "@dataaimentor  ·  @dataainews", "Tap to follow on Instagram"
    room = BASE_W - 2 * M - 60 - font("medium", 17).getlength(tap) / SCALE - 24
    size = 26
    while size > 16 and font("xbold", size).getlength(handles) / SCALE > room:
        size -= 1
    p.text(M + 30, fy + 46, handles, "xbold", size, (255, 255, 255))
    p.text(BASE_W - M - 30, fy + 58, tap, "medium", 17, PERI_SOFT, anchor="ra")
    p.link(M, fy, BASE_W - 2 * M, 88, INSTAGRAM_URL)


def _brand_row(p: Page, y: float, on_dark: bool = True, size: float = 112) -> None:
    p.logo(M, y, size)
    p.text(M + size + 16, y + size * 0.25, "Data AI Mentor", "xbold", 30, (255, 255, 255) if on_dark else INK)
    p.text(M + size + 16, y + size * 0.6, "Data | AI | Cloud | Career", "medium", 19,
           PERI_SOFT if on_dark else SLATE)


def _chips(p: Page, chips: list[str], y: float, fill, col) -> None:
    if y + 44 > BASE_H - 230:  # never under the follow strip
        return
    cx = M
    for c in [_short(c, 22) for c in chips[:5]]:
        cw = font("semi", 19).getlength(c) / SCALE + 34
        if cx + cw > BASE_W - M:
            break
        p.rect(cx, y, cw, 44, fill, r=22)
        p.text(cx + cw / 2, y + 22, c, "semi", 19, col, anchor="mm")
        cx += cw + 12


def _title_lines(title: str, start: float, width: float, cap: int = 4) -> tuple[list[str], float]:
    t = re.sub(r"\s+Guide$", "", title).strip()
    size = start
    while size > 54:
        lines = wrap_plain(t, "xbold", size, width)
        if len(lines) <= 3:
            break
        size -= 8
    return wrap_plain(t, "xbold", size, width)[:cap], size


def _cover_bottom(p: Page, keyword: str) -> None:
    p.rect(0, BASE_H - 92, BASE_W, 92, BAND)
    p.text(M, BASE_H - 46, "@dataaimentor", "bold", 22, (255, 255, 255), anchor="lm")
    p.link(M, BASE_H - 72, 220, 52, INSTAGRAM_URL)
    p.text(BASE_W - M, BASE_H - 46, _bottom_line(keyword), "medium", 19,
           PERI_SOFT, anchor="rm")


def _cover_split(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    """Top block in the accent colour with the title in the dark ground."""
    p = Page(NAVY)
    p.backdrop()
    top = 700
    p.rect(0, 0, BASE_W, top, PERI)
    _brand_row(p, 56, on_dark=False, size=96)
    p.tracked(M, 220, category.upper()[:30], "bold", 20, NAVY, 0.3)
    lines, size = _title_lines(title, 112, BASE_W - 2 * M)
    y = 270
    for ln in lines:
        p.text(M, y, ln, "xbold", size, NAVY); y += size * 1.05
    p.rect(M, min(y + 20, top - 40), 140, 10, NAVY)
    y = top + 50
    for ln in wrap_plain(promise, "semi", 34, BASE_W - 2 * M)[:3]:
        p.text(M, y, ln, "semi", 34, TEXT_SOFT); y += 48
    y += 20
    p.text(M, y, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI); y += 50
    _chips(p, chips, y, NAVY_2, (255, 255, 255))
    _follow_strip(p, BASE_H - 210)
    _cover_bottom(p, keyword)
    return p.im


def _cover_poster(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    """The keyword set huge like a poster, the title under it."""
    p = Page(NAVY)
    p.backdrop()
    _brand_row(p, 64)
    word = keyword.upper()[:12]
    size = 260
    while size > 90 and font("xbold", size).getlength(word) / SCALE > BASE_W - 2 * M:
        size -= 10
    p.text(M, 250, word, "xbold", size, PERI)
    y = 250 + size * 1.1
    p.rect(M, y, BASE_W - 2 * M, 3, LINE_DARK)
    y += 34
    lines, tsize = _title_lines(title, 64, BASE_W - 2 * M, cap=3)
    for ln in lines:
        p.text(M, y, ln, "xbold", tsize, (255, 255, 255)); y += tsize * 1.1
    y += 18
    for ln in wrap_plain(promise, "medium", 30, BASE_W - 2 * M)[:3]:
        p.text(M, y, ln, "medium", 30, TEXT_SOFT); y += 42
    y += 20
    p.text(M, y, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI); y += 50
    if y < BASE_H - 420:
        _hero(p, chips, max(y + 10, BASE_H - 520))
    _follow_strip(p, BASE_H - 210)
    _cover_bottom(p, keyword)
    return p.im


def _cover_paper(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    """A light paper cover with a dark diagram card."""
    p = Page(PAPER)
    _brand_row(p, 64, on_dark=False)
    pill = _pill(category)
    pw = font("bold", 18).getlength(pill) / SCALE + 44
    p.rect(BASE_W - M - pw, 88, pw, 46, VIOLET, r=23)
    p.text(BASE_W - M - pw / 2, 111, pill, "bold", 18, (255, 255, 255), anchor="mm")
    p.rect(M - 24, 220, BASE_W - 2 * M + 48, 300, NAVY, r=28)
    _hero(p, chips, 262)
    y = 580
    lines, size = _title_lines(title, 96, BASE_W - 2 * M)
    for i, ln in enumerate(lines):
        p.text(M, y, ln, "xbold", size, VIOLET if i == len(lines) - 1 and len(lines) > 1 else INK)
        y += size * 1.08
    p.rect(M, y + 8, 120, 8, VIOLET)
    y += 50
    for ln in wrap_plain(promise, "medium", 32, BASE_W - 2 * M)[:3]:
        p.text(M, y, ln, "medium", 32, SLATE); y += 44
    y += 16
    p.text(M, y, _proof(n_pages, n_sections, action, has_code), "mono", 18, VIOLET); y += 48
    if y < BASE_H - 290:
        _chips(p, chips, y, TINT, INK)
    _follow_strip(p, BASE_H - 210, dark=False)
    _cover_bottom(p, keyword)
    return p.im


def _cover_hero(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    p.backdrop()
    p.logo(M, 64, 112)
    p.text(M + 128, 92, "Data AI Mentor", "xbold", 30, PAPER)
    p.text(M + 128, 132, "Data | AI | Cloud | Career", "medium", 19, PERI_SOFT)
    pill = _pill(category)
    pw = font("bold", 18).getlength(pill) / SCALE + 44
    p.rect(BASE_W - M - pw, 88, pw, 46, None, r=23, outline=PERI, width=2)
    p.text(BASE_W - M - pw / 2, 111, pill, "bold", 18, PERI_SOFT, anchor="mm")
    _hero(p, chips, 236)
    y = 500
    p.tracked(M, y, "A GUIDE YOU CAN USE TODAY" if action else "FIELD GUIDE FOR DATA ENGINEERS",
              "bold", 20, PERI, 0.28)
    y += 52
    t = re.sub(r"\s+Guide$", "", title).strip()
    lines = wrap_plain(t, "xbold", 100, BASE_W - 2 * M)
    size = 100 if len(lines) <= 3 else 74
    lines = wrap_plain(t, "xbold", size, BASE_W - 2 * M)[:4]
    for i, ln in enumerate(lines):
        p.text(M, y, ln, "xbold", size, PERI_SOFT if i == len(lines) - 1 and len(lines) > 1 else PAPER)
        y += size * 1.08
    y += 30
    for ln in wrap_plain(promise, "semi", 32, BASE_W - 2 * M)[:4]:
        p.text(M, y, ln, "semi", 32, TEXT_SOFT); y += 44
    y += 24
    proof = _proof(n_pages, n_sections, action, has_code)
    p.text(M, y, proof, "mono", 18, PERI); y += 50
    cx = M
    for c in [_short(c, 22) for c in chips[:5]] if y + 44 < BASE_H - 230 else []:
        cw = font("semi", 19).getlength(c) / SCALE + 34
        if cx + cw > BASE_W - M:
            break
        p.rect(cx, y, cw, 44, NAVY_2, r=22)
        p.text(cx + cw / 2, y + 22, c, "semi", 19, PAPER, anchor="mm")
        cx += cw + 12
    fy = BASE_H - 210
    p.rect(M, fy, BASE_W - 2 * M, 88, NAVY_2, r=20)
    p.tracked(M + 30, fy + 18, "FOLLOW OUR ACCOUNTS", "bold", 15, PERI, 0.25)
    p.text(M + 30, fy + 46, "@dataaimentor  ·  @dataainews", "xbold", 26, PAPER)
    p.text(BASE_W - M - 30, fy + 58, "Tap to follow on Instagram", "medium", 17, PERI_SOFT, anchor="ra")
    p.link(M, fy, BASE_W - 2 * M, 88, INSTAGRAM_URL)
    p.rect(0, BASE_H - 92, BASE_W, 92, BAND)
    p.text(M, BASE_H - 46, "@dataaimentor", "bold", 22, PAPER, anchor="lm")
    p.link(M, BASE_H - 72, 220, 52, INSTAGRAM_URL)
    p.text(BASE_W - M, BASE_H - 46, _bottom_line(keyword), "medium", 19,
           PERI_SOFT, anchor="rm")
    return p.im


def contents(title: str, heads: list[tuple[str, int]], total: int, action: bool = False) -> Image.Image:
    p = Page()
    _running_header(p, title, "Contents", 2, total)
    p.text(M, 170, "What's inside", "xbold", 58, INK)
    y = 268
    col_w = (BASE_W - 2 * M - 40) / 2
    per_col = (len(heads) + 1) // 2
    for i, (h, pg) in enumerate(heads):
        col = 0 if i < per_col else 1
        x = M + col * (col_w + 40)
        yy = y + (i if col == 0 else i - per_col) * 52
        p.text(x, yy, f"{i + 1:02d}", "mono", 20, VIOLET)
        p.text(x + 46, yy, _short(h, 30), "semi", 21, INK)
        p.text(x + col_w, yy, str(pg), "mono", 18, SLATE, anchor="ra")
        p.d.line([(_s(x), _s(yy + 38)), (_s(x + col_w), _s(yy + 38))], fill=(228, 228, 240), width=1)
    by = max(y + per_col * 52 + 40, BASE_H - 330)
    p.rect(M, by, BASE_W - 2 * M, 220, TINT, r=20)
    p.rect(M, by, 8, 220, VIOLET)
    p.text(M + 34, by + 28, "How to use this guide", "xbold", 28, NAVY)
    tips = (["Do the checklist first. It fits in one sitting.",
             "Read the steps when you get stuck on one item.",
             "Come back in 7 days and tick off what you did."] if action else
            ["Read one section a day. Each one fits on a page.",
             "Run every code block and change one input before you move on.",
             "Answer the interview tips out loud, with a real story from your work."])
    for i, t in enumerate(tips):
        p.text(M + 34, by + 82 + i * 42, f"{i + 1}", "mono", 20, VIOLET)
        p.text(M + 66, by + 80 + i * 42, t, "medium", 21, INK)
    _footer(p, 2, total)
    return p.im


def _running_header(p: Page, title: str, section: str, page_no: int, total: int) -> None:
    p.logo(M, 46, 44)
    p.text(M + 56, 54, "Data AI Mentor", "bold", 17, NAVY)
    p.text(M + 56, 76, _short(re.sub(r"\s+Guide$", "", title), 46), "medium", 15, SLATE)
    p.text(BASE_W - M, 54, f"{page_no:02d} / {total:02d}", "mono", 17, VIOLET, anchor="ra")
    p.text(BASE_W - M, 78, _short(section, 34), "medium", 15, SLATE, anchor="ra")
    p.rect(M, 112, BASE_W - 2 * M, 2, (230, 230, 242))


def _footer(p: Page, page_no: int, total: int) -> None:
    p.text(M, BASE_H - 58, "@dataaimentor", "semi", 16, SLATE)
    p.link(M, BASE_H - 66, 160, 36, INSTAGRAM_URL)
    p.text(BASE_W - M, BASE_H - 58, "Save it. Share it with one engineer.", "medium", 16,
           SLATE, anchor="ra")


BODY = 25
LINE = 37
TOP = 150
BOTTOM = BASE_H - 96


def _measure(kind: str, text: str) -> float:
    w = BASE_W - 2 * M
    if kind == "p":
        return len(wrap_runs(_runs(text, True), w, BODY)) * LINE + 16
    if kind in ("bullet", "check"):
        return len(wrap_runs(_runs(text, True), w - 40, BODY)) * LINE + 12
    if kind == "q":
        return len(wrap_runs([(text, True)], w - 64, BODY)) * LINE + 14
    if kind.startswith("box:"):
        return len(wrap_runs(_runs(text, False), w - 68, 23)) * 34 + 86
    if kind == "code":
        lines = text.split("\n")
        n = sum(max(1, len(ln) // 52 + 1) for ln in lines)
        return n * 31 + 70
    if kind == "table":
        return sum(h for h in _table_heights(text)) + 22
    return LINE


def _table_rows(text: str) -> list[list[str]]:
    rows = [[c.strip() for c in r.split("|")] for r in text.split("\n") if r.strip()]
    ncol = max(len(r) for r in rows)
    return [r + [""] * (ncol - len(r)) for r in rows]


def _table_heights(text: str) -> list[float]:
    rows = _table_rows(text)
    cw = (BASE_W - 2 * M) / len(rows[0])
    return [max(1, max(len(wrap_plain(c, "bold" if ri == 0 else "medium", 18, cw - 30)[:4]) for c in r)) * 26 + 32
            for ri, r in enumerate(rows)]


def _draw_block(p: Page, kind: str, text: str, y: float) -> float:
    w = BASE_W - 2 * M
    if kind == "p":
        for ln in wrap_runs(_runs(text, True), w, BODY):
            p.runs(M, y, ln, BODY, INK, bold_col=NAVY); y += LINE
        return y + 16
    if kind in ("bullet", "check"):
        if kind == "bullet" and BULLET == "square":
            p.rect(M + 4, y + 12, 12, 12, VIOLET, r=2)
        elif kind == "bullet" and BULLET == "arrow":
            p.text(M, y + 1, "->", "mono", 22, VIOLET)
        elif kind == "bullet":
            p.d.ellipse([_s(M + 4), _s(y + 12), _s(M + 16), _s(y + 24)], fill=VIOLET)
        else:
            p.rect(M, y + 6, 22, 22, None, r=5, outline=VIOLET, width=2)
        for ln in wrap_runs(_runs(text, True), w - 40, BODY):
            p.runs(M + 40, y, ln, BODY, INK, bold_col=NAVY); y += LINE
        return y + 12
    if kind == "q":
        num, _, rest = text.partition(" ")
        p.rect(M, y + 2, 50, 34, VIOLET, r=8)
        p.text(M + 25, y + 19, num[:3], "bold", 17, (255, 255, 255), anchor="mm")
        for ln in wrap_runs([(rest, True)], w - 64, BODY):
            p.runs(M + 64, y, ln, BODY, INK, bold_col=INK); y += LINE
        return y + 14
    if kind.startswith("box:"):
        bg, fg, label = BOXES[kind[4:]]
        lines = wrap_runs(_runs(text, False), w - 68, 23)
        h = len(lines) * 34 + 72
        p.rect(M, y, w, h, bg, r=18)
        p.rect(M, y, 8, h, fg)
        p.tracked(M + 34, y + 20, label.upper(), "bold", 16, fg, 0.18)
        yy = y + 52
        for ln in lines:
            p.runs(M + 34, yy, ln, 23, INK); yy += 34
        return y + h + 14
    if kind == "code":
        raw = text.split("\n")
        lines: list[str] = []
        for ln in raw:
            while len(ln) > 52:
                lines.append(ln[:52]); ln = "  " + ln[52:]
            lines.append(ln)
        h = len(lines) * 31 + 56
        p.rect(M, y, w, h, CODE_BG, r=18)
        if CODE_STYLE == "rail":
            p.rect(M, y, 8, h, PERI)
            p.text(BASE_W - M - 22, y + 14, "CODE", "mono", 14, PERI, anchor="ra")
        else:
            for i, c in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
                p.d.ellipse([_s(M + 22 + i * 22), _s(y + 16), _s(M + 34 + i * 22), _s(y + 28)], fill=c)
        yy = y + 42
        for ln in lines:
            p.text(M + 26, yy, ln, "mono", 20, CODE_FG); yy += 31
        return y + h + 16
    if kind == "table":
        rows = _table_rows(text)
        cw = w / len(rows[0])
        yy = y
        for ri, (r, rh) in enumerate(zip(rows, _table_heights(text))):
            bg = (TABLE_HEAD or NAVY) if ri == 0 else (TINT if ri % 2 == 0 else PAPER)
            p.rect(M, yy, w, rh, bg, r=10 if ri == 0 else 0)
            for ci, cell in enumerate(r):
                kind_ = "bold" if ri == 0 else "medium"
                for li, ln in enumerate(wrap_plain(cell, kind_, 18, cw - 30)[:4]):
                    p.text(M + ci * cw + 16, yy + 16 + li * 26, ln, kind_, 18,
                           (255, 255, 255) if ri == 0 else INK)
            yy += rh
        p.rect(M, yy - 1, w, 2, _mix(VIOLET, PAPER, 0.6))
        return yy + 22
    return y + LINE


def _heading_height(heading: str, x0: float) -> float:
    if HEADING == "rail":
        return 44 + len(wrap_plain(heading, "xbold", 44, BASE_W - 2 * M - 30)[:2]) * 52 + 40
    if HEADING == "band":
        return 30 + len(wrap_plain(heading, "xbold", 40, BASE_W - 2 * M - 120)[:2]) * 48 + 70
    hl = wrap_plain(heading, "xbold", 44, BASE_W - M - x0)[:2]
    return max(100, 20 + len(hl) * 50) + 40


def _draw_heading(p: Page, num: str, heading: str, y: float, nx: float) -> float:
    if HEADING == "rail":
        p.tracked(M + 30, y, f"SECTION {num}", "mono", 17, VIOLET, 0.2)
        hl = wrap_plain(heading, "xbold", 44, BASE_W - 2 * M - 30)[:2]
        p.rect(M, y - 4, 8, 44 + len(hl) * 52, VIOLET)
        for i, ln in enumerate(hl):
            p.text(M + 30, y + 36 + i * 52, ln, "xbold", 44, INK)
        return y + 44 + len(hl) * 52 + 34
    if HEADING == "band":
        hl = wrap_plain(heading, "xbold", 40, BASE_W - 2 * M - 120)[:2]
        h = 30 + len(hl) * 48
        p.rect(M, y, BASE_W - 2 * M, h, TINT, r=20)
        p.d.ellipse([_s(M + 22), _s(y + h / 2 - 32), _s(M + 86), _s(y + h / 2 + 32)], fill=VIOLET)
        p.text(M + 54, y + h / 2, num, "bold", 24, (255, 255, 255), anchor="mm")
        for i, ln in enumerate(hl):
            p.text(M + 110, y + 16 + i * 48, ln, "xbold", 40, INK)
        return y + h + 34
    p.text(M, y - 6, num, "xbold", 76, NUM)
    hl = wrap_plain(heading, "xbold", 44, BASE_W - M - nx)[:2]
    for i, ln in enumerate(hl):
        p.text(nx, y + 6 + i * 50, ln, "xbold", 44, INK)
    y += max(100, 20 + len(hl) * 50) + 18
    p.rect(M, y - 14, 64, 6, VIOLET)
    return y + 22


def flow_pages(title: str, secs, start_no: int, total: int):
    """Lay sections out continuously, like a dense cheatsheet page.

    A section starts on a new page only when its heading and first block do
    not fit; a long section continues on the next page. Returns
    (images, [(heading, page_no)])."""
    pages: list[tuple[Page, str]] = []
    heads: list[tuple[str, int]] = []

    def new_page(label):
        pg = Page(); pages.append((pg, label)); return pg

    p = None
    y = BOTTOM
    for idx, (heading, items) in enumerate(secs, 1):
        num = f"{idx:02d}"
        nx = M + font("xbold", 76).getlength(num) / SCALE + 22
        need = _heading_height(heading, nx) + (_measure(*items[0]) if items else 0)
        if p is None or y + 40 + need > BOTTOM:
            p = new_page(heading); y = TOP
        elif y > TOP:
            y += 40
            p.rect(M, y - 22, BASE_W - 2 * M, 2, (236, 236, 246))
        heads.append((heading, start_no + len(pages) - 1))
        y = _draw_heading(p, num, heading, y, nx)
        for kind, text in items:
            h = _measure(kind, text)
            if y + h > BOTTOM:
                p = new_page(heading); y = TOP
                p.text(M, y, f"{num}  {_short(heading, 40)} (continued)", "bold", 24, SLATE)
                y += 56
            y = _draw_block(p, kind, text, y)
    for i, (pg, label) in enumerate(pages):
        _running_header(pg, title, label, start_no + i, total)
        _footer(pg, start_no + i, total)
    return [pg.im for pg, _ in pages], heads


def closing(keyword: str, total: int, line: str = "Now run the code once, then teach it to someone.",
            shop: bool = True) -> Image.Image:
    p = Page(NAVY)
    p.backdrop()
    p.logo(BASE_W / 2 - 150, 150, 300)
    p.text(BASE_W / 2, 520, "You made it to the end.", "xbold", 54, (255, 255, 255), anchor="ma")
    p.text(BASE_W / 2, 592, line, "medium", 25,
           PERI_SOFT, anchor="ma")
    y = 690
    p.rect(M, y, BASE_W - 2 * M, 330, NAVY_2, r=24)
    p.tracked(M + 40, y + 34, FOLLOW_LINE, "bold", 20, PERI, 0.28)
    for i, (handle, where, url) in enumerate(FOLLOW_ACCOUNTS):
        yy = y + 96 + i * 104
        p.text(M + 40, yy, handle, "xbold", 40, (255, 255, 255))
        p.text(M + 40, yy + 52, where, "medium", 22, PERI_SOFT)
        if url:
            p.link(M + 20, yy - 10, BASE_W - 2 * M - 40, 96, url)
    y += 370
    chip = "More free guides: comment on any of our reels"
    p.text(BASE_W / 2, y, chip, "semi", 22, TEXT_SOFT, anchor="ma")
    p.text(BASE_W / 2, y + 46, f"This one was {keyword}.", "mono", 20, PERI, anchor="ma")
    if shop:
        p.text(BASE_W / 2, BASE_H - 70, "dataaimentor.gumroad.com  ·  books and interview guides",
               "medium", 18, PERI_SOFT, anchor="ma")
        p.link(M, BASE_H - 82, BASE_W - 2 * M, 44, GUMROAD_URL)
    return p.im


def build_premium_pdf(title: str, keyword: str, sections: list[tuple[str, list[str]]],
                      category: str = "Data Engineering", chips: list[str] | None = None,
                      promise: str | None = None) -> bytes:
    apply_theme(pick_theme(f"{keyword}|{title}"))
    secs = [(h, items) for h, items in blocks(sections) if items]
    concepts = [_clean(c) for c in (chips or []) if 1 < len(_clean(c)) <= 26][:5]
    action = bool(secs) and secs[0][0].lower().startswith("do this today")
    has_code = any(kind == "code" for _, items in secs for kind, _ in items)
    promise = promise or ""
    for h, items in secs:
        for kind, text in items:
            if not promise and kind == "p" and not text.lstrip().startswith("[ ]") \
                    and not h.lower().startswith("do this today"):
                promise = text
            if kind == "bullet" and len(concepts) < 5 and not chips:
                lead = text.split(":")[0]
                if 2 < len(lead) <= 26:
                    concepts.append(lead)
    promise = _short(promise or f"Everything you need to use {title} at work.", 120)

    body, heads = flow_pages(title, secs, 3, 99)
    total = 3 + len(body)
    body, heads = flow_pages(title, secs, 3, total)
    end_line = ("Now do step 1 today, then come back for step 2." if action and not has_code
                else "Now run the code once, then teach it to someone.")
    pages = [cover(title, keyword, category, promise, concepts, total, len(secs), action, has_code),
             contents(title, heads, total, action)] + body + [closing(keyword, total, end_line)]
    return write_pdf(pages, title, brand=True)


def write_pdf(images: list[Image.Image], title: str = "", brand: bool = False, tag: str = "") -> bytes:
    """Minimal PDF writer: each page is one Flate-compressed indexed image.

    Flat-colour pages quantised to a 128-colour palette stay crisp (no JPEG
    ringing on text) at about 50-80 KB a page, small enough for a DM link."""
    import zlib
    w_pt, h_pt = BASE_W * 0.6, BASE_H * 0.6      # 648 x 810 pt page
    objs: list[bytes] = []

    def add(b: bytes) -> int:
        objs.append(b); return len(objs)

    page_ids = []
    pages_id_placeholder = b"/Parent 0 0 R"
    f1 = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    for im in images:
        q = im.convert("RGB").quantize(colors=128, method=Image.Quantize.MEDIANCUT)
        pal = bytes(q.getpalette()[: 128 * 3]).ljust(128 * 3, b"\0")
        data = zlib.compress(q.tobytes(), 9)
        iw, ih = q.size
        img = add(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d "
                  b"/ColorSpace [/Indexed /DeviceRGB 127 <%s>] /BitsPerComponent 8 "
                  b"/Filter /FlateDecode /Length %d >>\nstream\n" % (iw, ih, pal.hex().encode(), len(data))
                  + data + b"\nendstream")
        content = b"q %.2f 0 0 %.2f 0 0 cm /Im0 Do Q" % (w_pt, h_pt)
        layer = []
        for (tx, ty, size, txt) in im.info.get("texts", []):
            t = txt.encode("latin-1", "ignore").replace(b"\\", b"\\\\") \
                .replace(b"(", b"\\(").replace(b")", b"\\)")
            if not t.strip():
                continue
            fs = size * 0.6
            layer.append(b"BT 3 Tr /F1 %.1f Tf %.1f %.1f Td (%s) Tj ET"
                         % (fs, tx * 0.6, h_pt - (ty + size * 0.85) * 0.6, t))
        if layer:
            content += b"\n" + b"\n".join(layer)
        cid = add(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
        annots = []
        for (lx, ly, lw, lh, url) in im.info.get("links", []):
            safe = url.encode("ascii", "ignore").replace(b"(", b"").replace(b")", b"")
            annots.append(add(b"<< /Type /Annot /Subtype /Link /Border [0 0 0] "
                              b"/Rect [%.1f %.1f %.1f %.1f] /A << /S /URI /URI (%s) >> >>"
                              % (lx * 0.6, h_pt - (ly + lh) * 0.6, (lx + lw) * 0.6,
                                 h_pt - ly * 0.6, safe)))
        annot_ref = (b" /Annots [" + b" ".join(b"%d 0 R" % a for a in annots) + b"]") if annots else b""
        page_ids.append(add(b"<< /Type /Page " + pages_id_placeholder + annot_ref +
                            b" /MediaBox [0 0 %.2f %.2f] /Resources << /XObject << /Im0 %d 0 R >>"
                            b" /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>" % (w_pt, h_pt, img, f1, cid)))
    kids = b" ".join(b"%d 0 R" % i for i in page_ids)
    pages_id = add(b"<< /Type /Pages /Kids [" + kids + b"] /Count %d >>" % len(page_ids))
    objs = [o.replace(pages_id_placeholder, b"/Parent %d 0 R" % pages_id) for o in objs]
    safe_title = re.sub(r"[()\\\r\n]", " ", title).encode("latin-1", "ignore")
    # brand=True: cover() and closing() drew the logo (they raise without it)
    kwtext = " ".join(x for x in ("BRAND logo-cover logo-closing" if brand else "", tag) if x)
    kw = b" /Keywords (" + re.sub(r"[()\\\r\n]", " ", kwtext).encode("latin-1", "ignore") + b")" if kwtext else b""
    info = add(b"<< /Title (" + safe_title + b") /Author (Data AI Mentor)" + kw + b" >>")
    catalog = add(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id)
    out = bytearray(b"%PDF-1.4\n"); offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out)); out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += (b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objs) + 1, catalog, info, xref))
    return bytes(out)


def build_study_pdf(title: str, keyword: str, sections: list[tuple[str, list[tuple[str, str]]]],
                    design: dict, category: str = "Data Engineering", chips: list[str] | None = None,
                    promise: str = "", shop: bool = False) -> bytes:
    """A study guide PDF from ready blocks [(heading, [(kind, text)])] in the
    given design (pick_design). kinds: p, bullet, check, q, code, table,
    box:job, box:tip, box:prove, box:warn."""
    design = apply_design(design)
    secs = [(_clean(h), [(k, _clean(t) if k != "code" else clean_code(t)) for k, t in items])
            for h, items in sections if items]
    has_code = any(k == "code" for _, items in secs for k, _ in items)
    chips = [_clean(c) for c in (chips or []) if 1 < len(_clean(c)) <= 26][:5]
    promise = _short(promise or f"Everything you need to use {title} at work.", 140)
    body, heads = flow_pages(title, secs, 3, 99)
    total = 3 + len(body)
    body, heads = flow_pages(title, secs, 3, total)
    set_cover_extra(secs)
    pages = [cover(title, keyword, category, promise, chips, total, len(secs), False, has_code),
             contents(title, heads, total, False)] + body + \
        [closing(keyword, total, "Now run the code once, then teach it to someone." if has_code
                 else "Now try one idea at work, then teach it to someone.", shop=shop)]
    return write_pdf(pages, title, brand=True, tag=design_tag(design))


# ---------------------------------------------------------------- more covers
# Owner, 27 Dec 2026: "don't we have multiple cover pages? ... add around 20".
# Each one is its own composition (layout, graphic, where the title sits),
# not a recolour. pick_design avoids the last few covers like every axis.
W = (255, 255, 255)
COVER_EXTRA: dict = {}   # set per PDF: first code lines and chapter titles
ART_DIR = ROOT / "assets" / "art" / "library"
ART_INDEX = ROOT / "config" / "art_library.json"


def set_cover_extra(sections) -> None:
    code, heads = [], []
    for h, items in sections or []:
        heads.append(_clean(h))
        for k, t in items:
            if k == "code" and not code:
                code = [ln for ln in str(t).splitlines() if ln.strip()][:7]
    COVER_EXTRA.clear()
    COVER_EXTRA.update(code=code, chapters=heads)


def _art_for(text: str, seed: str):
    """A picture from our own library (assets/art/library), matched by tags."""
    import hashlib
    import json as _json
    if not ART_DIR.exists():
        return None
    files = sorted(ART_DIR.glob("*.jpg"))
    if not files:
        return None
    words = set(re.findall(r"[a-z]+", text.lower()))
    best = []
    try:
        for it in _json.loads(ART_INDEX.read_text()).get("items", []):
            score = len(words & {t.lower() for t in it.get("tags", [])})
            for f in files:
                if f.stem.startswith(it["name"]):
                    best.append((score, f))
    except Exception:  # noqa: BLE001 - no index: any picture
        best = [(0, f) for f in files]
    if not best:
        best = [(0, f) for f in files]
    top = max(s for s, _ in best)
    pool = [f for s, f in best if s == top]
    h = int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16)
    return Image.open(pool[h % len(pool)]).convert("RGB")


def _paste_art(p: Page, im, x, y, w, h, r=0, dim=0.0) -> None:
    from PIL import ImageOps
    im = ImageOps.fit(im, (_s(w), _s(h)), Image.LANCZOS)
    if dim:
        im = Image.blend(im, Image.new("RGB", im.size, NAVY), dim)
    mask = None
    if r:
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.size[0] - 1, im.size[1] - 1], radius=_s(r), fill=255)
    p.im.paste(im, (_s(x), _s(y)), mask)


def _fade(p: Page, y0, y1, col) -> None:
    """Vertical fade from transparent (y0) to col (y1) over whatever is drawn."""
    for i in range(int(y1 - y0)):
        a = i / max(1, (y1 - y0))
        band = Image.new("RGB", (_s(BASE_W), max(1, _s(1))), col)
        region = p.im.crop((0, _s(y0 + i), _s(BASE_W), _s(y0 + i) + max(1, _s(1))))
        p.im.paste(Image.blend(region, band, a), (0, _s(y0 + i)))


def _title_block(p: Page, title, y, col, accent, size=96, width=None, last_accent=True) -> float:
    lines, sz = _title_lines(title, size, width or BASE_W - 2 * M)
    for i, ln in enumerate(lines):
        p.text(M, y, ln, "xbold", sz, accent if last_accent and i == len(lines) - 1 and len(lines) > 1 else col)
        y += sz * 1.07
    return y


def _promise_block(p: Page, promise, y, col, size=30, lines=3, x=M, width=None) -> float:
    for ln in wrap_plain(promise, "medium", size, width or BASE_W - 2 * M)[:lines]:
        p.text(x, y, ln, "medium", size, col); y += size * 1.38
    return y


def _std_bottom(p: Page, keyword, dark=True) -> None:
    _follow_strip(p, BASE_H - 210, dark=dark)
    _cover_bottom(p, keyword)


def _cover_photo_top(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    art = _art_for(title + " " + " ".join(chips), keyword)
    if art:
        _paste_art(p, art, 0, 0, BASE_W, 760)
        _fade(p, 420, 760, NAVY)
    _brand_row(p, 56)
    y = _title_block(p, title, 640, W, PERI, 92)
    y = _promise_block(p, promise, y + 18, TEXT_SOFT)
    p.text(M, y + 12, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_photo_frame(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    _brand_row(p, 56, on_dark=False)
    y = _title_block(p, title, 210, INK, VIOLET, 78)
    art = _art_for(title + " " + " ".join(chips), keyword)
    fy = y + 30
    if art:
        p.rect(M + 14, fy + 14, BASE_W - 2 * M, 430, _mix(VIOLET, PAPER, 0.75), r=30)
        _paste_art(p, art, M, fy, BASE_W - 2 * M, 430, r=30)
    else:
        p.rect(M, fy, BASE_W - 2 * M, 430, NAVY, r=30); _hero(p, chips, fy + 60)
    y = _promise_block(p, promise, fy + 470, SLATE, 28, 2)
    p.text(M, y + 6, _proof(n_pages, n_sections, action, has_code), "mono", 18, VIOLET)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_photo_full(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    art = _art_for(title + " " + " ".join(chips), keyword)
    if art:
        _paste_art(p, art, 0, 0, BASE_W, BASE_H, dim=0.35)
    _fade(p, 500, BASE_H - 200, NAVY)
    _brand_row(p, 56)
    p.rect(M, 520, 90, 10, PERI)
    y = _title_block(p, title, 560, W, PERI, 100)
    y = _promise_block(p, promise, y + 16, TEXT_SOFT, 30, 3)
    p.text(M, y + 10, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_sidebar(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    bw = 300
    p.rect(0, 0, bw, BASE_H, NAVY)
    word = keyword.upper()[:12]
    size = 150
    while size > 50 and (font("xbold", size).getlength(word) / SCALE > BASE_H - 560 or size * 1.3 > bw - 40):
        size -= 6
    tw = int(font("xbold", size).getlength(word)) + 20
    th = int(size * SCALE * 1.3)
    tmp = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(tmp).text((10, 0), word, font=font("xbold", size), fill=PERI)
    tmp = tmp.rotate(90, expand=True)
    p.im.paste(tmp, (_s(bw / 2) - tmp.size[0] // 2, _s(BASE_H - 300) - tmp.size[1]), tmp)
    p.logo(bw / 2 - 60, 60, 120)
    x0 = bw + 56
    p.tracked(x0, 120, category.upper()[:22], "bold", 18, VIOLET, 0.28)
    lines, sz = _title_lines(title, 84, BASE_W - x0 - 56)
    y = 170
    for ln in lines:
        p.text(x0, y, ln, "xbold", sz, INK); y += sz * 1.08
    p.rect(x0, y + 14, 110, 8, VIOLET)
    y = _promise_block(p, promise, y + 50, SLATE, 28, 4, x=x0, width=BASE_W - x0 - 56)
    p.text(x0, y + 10, f"{n_pages} pages", "mono", 20, VIOLET)
    p.text(x0, y + 44, f"{n_sections} sections", "mono", 20, VIOLET)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_mosaic(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    labels = [_short(re.sub(r"^[^:]{0,20}:\s*", "", c), 30) for c in (chips + COVER_EXTRA.get("chapters", []))][:9]
    cols, gap = 3, 14
    cw = (BASE_W - 2 * M - gap * 2) / cols
    for i in range(9):
        x = M + (i % cols) * (cw + gap); y = 210 + (i // cols) * 128
        hi = i == 4
        p.rect(x, y, cw, 114, PERI if hi else _mix(NAVY_2, PERI, 0.12 * (i % 3)), r=16)
        if i < len(labels):
            fs = 20
            while fs > 14 and (len(wrap_plain(labels[i], "bold", fs, cw - 28)) > 3 or any(
                    font("bold", fs).getlength(wd) / SCALE > cw - 28 for wd in labels[i].split())):
                fs -= 1
            for j, ln in enumerate(wrap_plain(labels[i], "bold", fs, cw - 28)[:3]):
                p.text(x + 16, y + 18 + j * (fs + 6), ln, "bold", fs, NAVY if hi else W)
    y = _title_block(p, title, 640, W, PERI, 88)
    y = _promise_block(p, promise, y + 14, TEXT_SOFT, 28, 3)
    p.text(M, y + 8, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_bignumber(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    p.backdrop()
    _brand_row(p, 56)
    num = str(n_pages)
    p.text(M - 10, 170, num, "xbold", 330, PERI)
    nw = font("xbold", 330).getlength(num) / SCALE
    p.text(M + nw + 10, 250, "PAGES", "bold", 40, W)
    p.text(M + nw + 10, 304, f"{n_sections} sections", "medium", 28, PERI_SOFT)
    p.text(M + nw + 10, 346, "practice with answers", "medium", 28, PERI_SOFT)
    y = _title_block(p, title, 600, W, PERI, 90)
    y = _promise_block(p, promise, y + 16, TEXT_SOFT, 28, 3)
    _chips(p, chips, y + 10, NAVY_2, W)
    _std_bottom(p, keyword)
    return p.im


def _cover_terminal(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    code = COVER_EXTRA.get("code") or [f"# {title}", f"guide = open('{keyword.lower()}.pdf')", "learn(guide)"]
    h = 70 + len(code) * 36
    p.rect(M, 210, BASE_W - 2 * M, h, CODE_BG, r=22)
    for i, c in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
        p.d.ellipse([_s(M + 26 + i * 24), _s(232), _s(M + 40 + i * 24), _s(246)], fill=c)
    p.text(BASE_W - M - 26, 228, f"{keyword.lower()}.py", "mono", 16, PERI, anchor="ra")
    for i, ln in enumerate(code):
        p.text(M + 30, 270 + i * 36, ln[:52], "mono", 22, CODE_FG if i else PERI)
    y = _title_block(p, title, 230 + h + 60, W, PERI, 84)
    y = _promise_block(p, promise, y + 12, TEXT_SOFT, 28, 3)
    p.text(M, y + 8, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_magazine(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(_mix(PAPER, (250, 240, 222), 0.7))
    p.tracked(M, 70, "DATA AI MENTOR", "xbold", 44, INK, 0.12)
    p.rect(M, 136, BASE_W - 2 * M, 4, INK)
    p.text(M, 152, f"{label().split()[0]} ISSUE  ·  {category.upper()[:24]}", "mono", 18, SLATE)
    p.text(BASE_W - M, 152, f"{n_pages} PAGES", "mono", 18, SLATE, anchor="ra")
    p.logo(BASE_W - M - 90, 40, 90)
    y = _title_block(p, title, 260, INK, VIOLET, 104)
    p.rect(M, y + 16, BASE_W - 2 * M, 2, INK)
    y += 50
    p.text(M, y, "“", "xbold", 90, VIOLET)
    y = _promise_block(p, promise, y + 20, INK, 34, 4, x=M + 70, width=BASE_W - 2 * M - 70)
    p.rect(M, y + 20, BASE_W - 2 * M, 2, INK)
    cx = M
    for c in chips[:4]:
        p.text(cx, y + 44, _short(c, 18).upper(), "mono", 16, VIOLET)
        cx += font("mono", 16).getlength(_short(c, 18).upper()) / SCALE + 34
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_ticket(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    p.backdrop()
    _brand_row(p, 56)
    x, y, w, h = M, 220, BASE_W - 2 * M, 760
    p.rect(x, y, w, h, PAPER, r=30)
    cut = y + 470
    for cxp in (x, x + w):
        p.d.ellipse([_s(cxp - 26), _s(cut - 26), _s(cxp + 26), _s(cut + 26)], fill=NAVY)
    for dx in range(int(x + 40), int(x + w - 40), 26):
        p.rect(dx, cut - 2, 14, 4, _mix(INK, PAPER, 0.7))
    p.tracked(x + 40, y + 40, f"ADMIT ONE  ·  {label()}", "bold", 18, VIOLET, 0.25)
    lines, sz = _title_lines(title, 76, w - 80)
    yy = y + 90
    for ln in lines:
        p.text(x + 40, yy, ln, "xbold", sz, INK); yy += sz * 1.06
    for i, (k, v) in enumerate((("PAGES", str(n_pages)), ("SECTIONS", str(n_sections)), ("CODE", keyword[:10]))):
        fx = x + 40 + i * (w - 80) / 3
        p.text(fx, cut + 40, k, "mono", 16, SLATE)
        vs = 40
        while vs > 18 and font("xbold", vs).getlength(v) / SCALE > (w - 80) / 3 - 16:
            vs -= 2
        p.text(fx, cut + 66, v, "xbold", vs, INK)
    _promise_block(p, promise, cut + 150, SLATE, 24, 3, x=x + 40, width=w - 80)
    _std_bottom(p, keyword)
    return p.im


def _cover_orbit(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    cx, cy, r = BASE_W / 2, 400, 240
    for k, rr in enumerate((r + 120, r + 60)):
        p.d.ellipse([_s(cx - rr), _s(cy - rr), _s(cx + rr), _s(cy + rr)], outline=LINE_DARK, width=_s(2))
    p.d.ellipse([_s(cx - r), _s(cy - r), _s(cx + r), _s(cy + r)], fill=PERI)
    p.logo(cx - 130, cy - 130, 260)
    import math
    for i, c in enumerate(chips[:4]):
        a = math.radians(200 + i * 45)
        px, py = cx + (r + 120) * math.cos(a), cy + (r + 120) * math.sin(a)
        lab = _short(c, 22)
        tw = font("semi", 18).getlength(lab) / SCALE + 28
        px = min(max(px, M + tw / 2), BASE_W - M - tw / 2)
        p.rect(px - tw / 2, py - 20, tw, 40, NAVY_2, r=20)
        p.text(px, py, lab, "semi", 18, W, anchor="mm")
    y = _title_block(p, title, 800, W, PERI, 80)
    _promise_block(p, promise, y + 10, TEXT_SOFT, 26, 2)
    _std_bottom(p, keyword)
    return p.im


def _cover_stripes(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    for k in range(-6, 14):
        x0 = k * 110
        p.d.polygon([(_s(x0), _s(0)), (_s(x0 + 50), 0), (_s(x0 + 50 - 400), _s(520)), (_s(x0 - 400), _s(520))],
                    fill=PERI if k % 3 == 0 else NAVY_2)
    p.rect(0, 520, BASE_W, BASE_H - 520, NAVY)
    p.rect(M - 20, 140, 560, 130, NAVY, r=18)
    _brand_row(p, 150, size=100)
    y = _title_block(p, title, 580, W, PERI, 96)
    y = _promise_block(p, promise, y + 16, TEXT_SOFT, 28, 3)
    p.text(M, y + 8, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_blueprint(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    bg = _mix(NAVY, (20, 60, 120), 0.5)
    p = Page(bg)
    for gx in range(0, BASE_W, 30):
        p.d.line([(_s(gx), 0), (_s(gx), _s(BASE_H))], fill=_mix(bg, W, 0.07 if gx % 150 else 0.16), width=1)
    for gy in range(0, BASE_H, 30):
        p.d.line([(0, _s(gy)), (_s(BASE_W), _s(gy))], fill=_mix(bg, W, 0.07 if gy % 150 else 0.16), width=1)
    _brand_row(p, 56)
    bx, by, bw, bh = M + 20, 260, BASE_W - 2 * M - 40, 420
    p.rect(bx, by, bw, bh, None, outline=W, width=3)
    for (x1, y1, x2, y2) in ((bx, by - 30, bx + bw, by - 30), (bx - 30, by, bx - 30, by + bh)):
        p.d.line([(_s(x1), _s(y1)), (_s(x2), _s(y2))], fill=PERI, width=_s(2))
    p.text(bx + bw / 2, by - 56, f"{n_pages} pages", "mono", 16, PERI, anchor="ma")
    lines, sz = _title_lines(title, 80, bw - 60)
    yy = by + 40
    for ln in lines:
        p.text(bx + 30, yy, ln, "xbold", sz, W); yy += sz * 1.06
    p.text(bx + 30, by + bh - 50, f"SPEC: {keyword}  ·  REV 1  ·  {category.upper()[:18]}", "mono", 16, PERI)
    _promise_block(p, promise, by + bh + 50, TEXT_SOFT, 28, 3)
    _std_bottom(p, keyword)
    return p.im


def _cover_checklist(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    _brand_row(p, 56, on_dark=False)
    y = _title_block(p, title, 210, INK, VIOLET, 80)
    items = (COVER_EXTRA.get("chapters") or chips)[:5]
    cy = y + 40
    p.rect(M, cy, BASE_W - 2 * M, 70 + len(items) * 76, TINT, r=26)
    p.tracked(M + 36, cy + 26, "INSIDE THIS GUIDE", "bold", 16, VIOLET, 0.2)
    for i, it in enumerate(items):
        yy = cy + 70 + i * 76
        p.rect(M + 36, yy + 6, 34, 34, VIOLET, r=8)
        p.text(M + 53, yy + 23, "✓" if False else "+", "bold", 22, W, anchor="mm")
        p.text(M + 92, yy + 8, _short(it, 40), "semi", 26, INK)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_shelf(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    spines = (COVER_EXTRA.get("chapters") or chips)[:7]
    x = M
    base = 640
    for i, s in enumerate(spines):
        w = 84 + (i % 3) * 14; h = 300 + (i * 37) % 120
        col = PERI if i == len(spines) // 2 else _mix(NAVY_2, PERI, 0.15 + 0.1 * (i % 3))
        p.rect(x, base - h, w, h, col, r=8)
        tmp = Image.new("RGBA", (_s(h - 30), _s(w - 20)), (0, 0, 0, 0))
        ImageDraw.Draw(tmp).text((0, _s(6)), _short(s, 26), font=font("bold", 17),
                                 fill=NAVY if col == PERI else W)
        tmp = tmp.rotate(90, expand=True)
        p.im.paste(tmp, (_s(x + 18), _s(base - h + 15)), tmp)
        x += w + 12
        if x > BASE_W - M - 100:
            break
    p.rect(M - 20, base, BASE_W - 2 * M + 40, 14, PERI_SOFT, r=6)
    y = _title_block(p, title, base + 60, W, PERI, 84)
    _promise_block(p, promise, y + 12, TEXT_SOFT, 26, 3)
    _std_bottom(p, keyword)
    return p.im


def _cover_seal(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    p.rect(0, 0, BASE_W, 120, NAVY)
    p.text(M, 60, "Data AI Mentor", "xbold", 30, W, anchor="lm")
    p.text(BASE_W - M, 60, "Data | AI | Cloud | Career", "medium", 19, PERI_SOFT, anchor="rm")
    cx, cy = BASE_W / 2, 430
    for rr, col in ((230, VIOLET), (214, PAPER), (200, VIOLET)):
        p.d.ellipse([_s(cx - rr), _s(cy - rr), _s(cx + rr), _s(cy + rr)], fill=col)
    p.logo(cx - 110, cy - 150, 220)
    p.text(cx, cy + 90, label(), "xbold", 32 if len(label()) < 12 else 26, W, anchor="mm")
    p.text(cx, cy + 132, f"{n_pages} PAGES", "mono", 20, W, anchor="mm")
    lines, sz = _title_lines(title, 80, BASE_W - 2 * M)
    y = 720
    for ln in lines:
        p.text(cx, y, ln, "xbold", sz, INK, anchor="ma"); y += sz * 1.06
    for ln in wrap_plain(promise, "medium", 26, BASE_W - 2 * M - 40)[:3]:
        p.text(cx, y + 14, ln, "medium", 26, SLATE, anchor="ma"); y += 36
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_type(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    t = re.sub(r"\s+Guide$", "", title).strip().upper()
    words = t.split()
    y, size = 220, 150
    while size > 70 and max(font("xbold", size).getlength(wd) / SCALE for wd in words) > BASE_W - 2 * M:
        size -= 8
    lines = wrap_plain(t, "xbold", size, BASE_W - 2 * M)
    while len(lines) * size * 0.98 > 720 and size > 60:
        size -= 8; lines = wrap_plain(t, "xbold", size, BASE_W - 2 * M)
    for i, ln in enumerate(lines):
        p.text(M, y, ln, "xbold", size, PERI if i % 2 else W); y += size * 0.98
    y = _promise_block(p, promise, y + 30, TEXT_SOFT, 28, 3)
    p.text(M, y + 8, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_vflow(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    p.backdrop()
    _brand_row(p, 56)
    nodes = [_short(c, 16) for c in (chips or ["Learn", "Practice", "Prove"])][:4]
    nx, nw = BASE_W - M - 300, 300
    for i, n in enumerate(nodes):
        y = 220 + i * 150
        last = i == len(nodes) - 1
        p.rect(nx, y, nw, 104, PERI if last else NAVY_2, r=18, outline=None if last else LINE_DARK, width=2)
        p.text(nx + 22, y + 20, f"{i + 1:02d}", "mono", 16, NAVY if last else PERI)
        p.text(nx + 22, y + 52, n, "bold", 24, NAVY if last else W)
        if not last:
            p.rect(nx + nw / 2 - 2, y + 104, 4, 46, PERI)
    lines, sz = _title_lines(title, 76, nx - M - 40)
    y = 240
    for ln in lines:
        p.text(M, y, ln, "xbold", sz, W); y += sz * 1.08
    p.rect(M, y + 10, 90, 8, PERI)
    _promise_block(p, promise, y + 44, TEXT_SOFT, 24, 6, width=nx - M - 40)
    _std_bottom(p, keyword)
    return p.im


def _cover_bars(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    _brand_row(p, 56, on_dark=False)
    base, n = 600, 7
    bw = (BASE_W - 2 * M - (n - 1) * 18) / n
    for i in range(n):
        h = 90 + i * 55
        p.rect(M + i * (bw + 18), base - h, bw, h, VIOLET if i == n - 1 else _mix(VIOLET, PAPER, 0.75), r=10)
    p.rect(M, base, BASE_W - 2 * M, 4, INK)
    p.text(M, base + 16, "where you start", "mono", 16, SLATE)
    p.text(BASE_W - M, base + 16, "after this guide", "mono", 16, VIOLET, anchor="ra")
    y = _title_block(p, title, base + 80, INK, VIOLET, 84)
    y = _promise_block(p, promise, y + 10, SLATE, 26, 2)
    _std_bottom(p, keyword, dark=False)
    return p.im


# ---------------------------------------------------------------- 28 more covers
# Owner, 27 Dec 2026: "we can have around 50 cover pages, so that none of them
# looks same". Each is its own layout and graphic, drawn in the PDF's palette.
def _chapters(chips, n=6):
    return [c for c in (COVER_EXTRA.get("chapters") or chips or ["Learn", "Practice", "Prove"])][:n]


def _cover_corner(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    r = 560
    p.d.ellipse([_s(BASE_W - r), _s(BASE_H - 210 - r), _s(BASE_W + r), _s(BASE_H - 210 + r)], fill=PERI)
    p.d.ellipse([_s(BASE_W - r + 90), _s(BASE_H - 210 - r + 90), _s(BASE_W + r), _s(BASE_H - 210 + r)],
                fill=_mix(PERI, NAVY, 0.25))
    _brand_row(p, 56)
    p.text(M, 220, _pill(category), "bold", 18, PERI)
    y = _title_block(p, title, 262, W, PERI_SOFT, 92, width=BASE_W - 2 * M - 80)
    _promise_block(p, promise, y + 18, TEXT_SOFT, 27, 3, width=BASE_W - 2 * M - 200)
    _std_bottom(p, keyword)
    return p.im


def _cover_grid9(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    s, g = 150, 14
    x0 = BASE_W - M - 3 * s - 2 * g
    for i in range(9):
        x, y = x0 + (i % 3) * (s + g), 70 + (i // 3) * (s + g)
        hi = i == 4
        p.rect(x, y, s, s, VIOLET if hi else _mix(VIOLET, PAPER, 0.85 - 0.08 * (i % 3)), r=18)
        if hi:
            p.logo(x + 25, y + 25, s - 50)
    p.text(M, 90, "Data AI Mentor", "xbold", 30, INK)
    p.text(M, 132, "Data | AI | Cloud | Career", "medium", 19, SLATE)
    p.text(M, 190, label(), "bold", 18, VIOLET)
    y = _title_block(p, title, 600, INK, VIOLET, 90)
    y = _promise_block(p, promise, y + 14, SLATE, 27, 3)
    p.text(M, y + 8, _proof(n_pages, n_sections, action, has_code), "mono", 18, VIOLET)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_index(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    y = _title_block(p, title, 220, W, PERI, 80)
    p.rect(M, y + 20, BASE_W - 2 * M, 2, LINE_DARK)
    yy = y + 50
    for i, c in enumerate(_chapters(chips, 7)):
        if yy > BASE_H - 280:
            break
        p.text(M, yy, f"{i + 1:02d}", "mono", 22, PERI)
        p.text(M + 70, yy - 2, _short(c, 42), "semi", 26, W)
        p.text(BASE_W - M, yy, f"p.{3 + i * max(1, (n_pages - 4) // max(1, n_sections))}", "mono", 18,
               MUTED_DARK, anchor="ra")
        yy += 56
    _std_bottom(p, keyword)
    return p.im


def _cover_spotlight(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    cx, cy = BASE_W / 2, 470
    for k in range(18, 0, -1):
        rr = 40 + k * 26
        p.d.ellipse([_s(cx - rr), _s(cy - rr), _s(cx + rr), _s(cy + rr)],
                    fill=_mix(NAVY, PERI, 0.04 + (18 - k) * 0.028))
    p.logo(cx - 90, cy - 90, 180)
    p.text(cx, 90, label(), "bold", 20, PERI_SOFT, anchor="ma")
    lines, sz = _title_lines(title, 84, BASE_W - 2 * M)
    y = 860 - len(lines) * sz * 1.05
    for ln in lines:
        p.text(cx, y, ln, "xbold", sz, W, anchor="ma"); y += sz * 1.05
    for ln in wrap_plain(promise, "medium", 25, BASE_W - 2 * M - 60)[:2]:
        p.text(cx, y + 12, ln, "medium", 25, TEXT_SOFT, anchor="ma"); y += 34
    _std_bottom(p, keyword)
    return p.im


def _cover_wave(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    import math
    p = Page(NAVY)
    _brand_row(p, 56)
    for j in range(7):
        pts = [(_s(x), _s(470 + j * 26 + 60 * math.sin(x / 120 + j * 0.6))) for x in range(0, BASE_W + 10, 10)]
        p.d.line(pts, fill=_mix(NAVY, PERI, 0.25 + j * 0.1), width=_s(5 if j == 3 else 2))
    y = _title_block(p, title, 700, W, PERI, 88)
    y = _promise_block(p, promise, y + 14, TEXT_SOFT, 26, 2)
    p.text(M, 250, _pill(category), "bold", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_frame(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    p.rect(30, 30, BASE_W - 60, BASE_H - 270, None, outline=VIOLET, width=14)
    p.rect(60, 60, BASE_W - 120, BASE_H - 330, None, outline=_mix(VIOLET, PAPER, 0.6), width=2)
    p.logo(BASE_W / 2 - 60, 110, 120)
    p.text(BASE_W / 2, 250, label(), "bold", 20, VIOLET, anchor="ma")
    lines, sz = _title_lines(title, 86, BASE_W - 2 * M - 80)
    y = 320
    for ln in lines:
        p.text(BASE_W / 2, y, ln, "xbold", sz, INK, anchor="ma"); y += sz * 1.06
    p.rect(BASE_W / 2 - 60, y + 20, 120, 6, VIOLET)
    for ln in wrap_plain(promise, "medium", 26, BASE_W - 2 * M - 120)[:3]:
        p.text(BASE_W / 2, y + 56, ln, "medium", 26, SLATE, anchor="ma"); y += 36
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_diagonal(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    p.d.polygon([(0, 0), (_s(BASE_W), 0), (_s(BASE_W), _s(330)), (0, _s(620))], fill=PERI)
    p.logo(M, 56, 100)
    p.text(M + 116, 86, "Data AI Mentor", "xbold", 30, NAVY)
    p.text(M + 116, 124, label(), "bold", 18, NAVY)
    y = _title_block(p, title, 660, W, PERI, 92)
    y = _promise_block(p, promise, y + 14, TEXT_SOFT, 27, 3)
    p.text(M, y + 6, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_chart(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    _brand_row(p, 56, on_dark=False)
    x0, y0, w, h = M, 230, BASE_W - 2 * M, 330
    for k in range(5):
        p.rect(x0, y0 + k * h / 4, w, 1, _mix(SLATE, PAPER, 0.75))
    vals = [0.15, 0.22, 0.2, 0.35, 0.33, 0.5, 0.62, 0.58, 0.8, 0.95]
    pts = [(_s(x0 + i * w / (len(vals) - 1)), _s(y0 + h - v * h)) for i, v in enumerate(vals)]
    p.d.polygon(pts + [(_s(x0 + w), _s(y0 + h)), (_s(x0), _s(y0 + h))], fill=_mix(VIOLET, PAPER, 0.85))
    p.d.line(pts, fill=VIOLET, width=_s(6))
    lx, ly = pts[-1]
    p.d.ellipse([lx - _s(12), ly - _s(12), lx + _s(12), ly + _s(12)], fill=VIOLET)
    p.text(x0, y0 + h + 14, "skill", "mono", 16, SLATE)
    p.text(x0 + w, y0 + h + 14, "chapter by chapter", "mono", 16, VIOLET, anchor="ra")
    y = _title_block(p, title, 640, INK, VIOLET, 86)
    _promise_block(p, promise, y + 12, SLATE, 26, 3)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_codecard(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(_mix(PAPER, VIOLET, 0.06))
    _brand_row(p, 56, on_dark=False)
    y = _title_block(p, title, 210, INK, VIOLET, 80)
    lines = COVER_EXTRA.get("code") or [f"# {keyword.lower()}", "def learn(topic):", "    return practice(topic)"]
    cy = y + 30
    ch = 70 + 36 * min(7, len(lines))
    p.rect(M + 12, cy + 12, BASE_W - 2 * M, ch, _mix(VIOLET, PAPER, 0.7), r=22)
    p.rect(M, cy, BASE_W - 2 * M, ch, CODE_BG, r=22)
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        p.d.ellipse([_s(M + 26 + i * 24), _s(cy + 22), _s(M + 40 + i * 24), _s(cy + 36)], fill=c)
    for i, ln in enumerate(lines[:7]):
        p.text(M + 30, cy + 58 + i * 36, _short(ln, 48), "mono", 21, CODE_FG)
    _promise_block(p, promise, cy + ch + 34, SLATE, 26, 2)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_quote(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    p.text(M - 10, 170, "\u201c", "xbold", 300, PERI)
    yy = 380
    for ln in wrap_plain(promise, "semi", 40, BASE_W - 2 * M)[:4]:
        p.text(M, yy, ln, "semi", 40, W); yy += 54
    p.rect(M, yy + 20, 80, 6, PERI)
    lines, sz = _title_lines(title, 60, BASE_W - 2 * M)
    yy += 60
    for ln in lines:
        p.text(M, yy, ln, "xbold", sz, PERI); yy += sz * 1.06
    p.text(M, yy + 10, label(), "bold", 18, PERI_SOFT)
    _std_bottom(p, keyword)
    return p.im


def _cover_steps(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    n = 5
    sw = (BASE_W - 2 * M) / n
    for i in range(n):
        h = 80 + i * 70
        p.rect(M + i * sw, 640 - h, sw - 8, h, PERI if i == n - 1 else _mix(NAVY_2, PERI, 0.12 + 0.1 * i), r=6)
        p.text(M + i * sw + 16, 640 - h + 14, f"{i + 1}", "mono", 18, NAVY if i == n - 1 else PERI_SOFT)
    y = _title_block(p, title, 690, W, PERI, 86)
    _promise_block(p, promise, y + 12, TEXT_SOFT, 26, 3)
    _std_bottom(p, keyword)
    return p.im


def _cover_badges(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    _brand_row(p, 56, on_dark=False)
    p.text(M, 200, label(), "bold", 18, VIOLET)
    y = _title_block(p, title, 240, INK, VIOLET, 88)
    stats = [(str(n_pages), "pages"), (str(n_sections), "chapters"), ("code" if has_code else "steps", "inside")]
    d = (BASE_W - 2 * M - 40) / 3
    for i, (big, small) in enumerate(stats):
        cx, cy = M + d / 2 + i * (d + 20), y + 170
        p.d.ellipse([_s(cx - 110), _s(cy - 110), _s(cx + 110), _s(cy + 110)],
                    fill=VIOLET if i == 0 else _mix(VIOLET, PAPER, 0.85))
        col = W if i == 0 else INK
        p.text(cx, cy - 10, big, "xbold", 54 if len(big) < 4 else 38, col, anchor="mm")
        p.text(cx, cy + 44, small, "medium", 20, col if i == 0 else SLATE, anchor="mm")
    _promise_block(p, promise, y + 320, SLATE, 26, 2)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_notebook(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page((252, 250, 240))
    for yy in range(200, BASE_H - 230, 44):
        p.rect(0, yy, BASE_W, 1, _mix((120, 160, 220), (252, 250, 240), 0.55))
    p.rect(M + 40, 0, 2, BASE_H - 220, (230, 110, 110))
    _brand_row(p, 56, on_dark=False, size=96)
    y = _title_block(p, title, 268, INK, VIOLET, 84)
    p.rect(M + 60, y + 2, 300, 10, _mix(VIOLET, PAPER, 0.55), r=5)
    yy = y + 50
    for c in _chapters(chips, 5):
        if yy > BASE_H - 300:
            break
        p.text(M + 70, yy, "- " + _short(c, 40), "medium", 26, SLATE); yy += 44
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_polaroid(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    p.backdrop()
    _brand_row(p, 56)
    card = Image.new("RGB", (_s(560), _s(620)), (250, 250, 250))
    art = _art_for(title + " " + " ".join(chips), keyword)
    if art:
        from PIL import ImageOps
        card.paste(ImageOps.fit(art, (_s(500), _s(470)), Image.LANCZOS), (_s(30), _s(30)))
    else:
        ImageDraw.Draw(card).rectangle([_s(30), _s(30), _s(530), _s(500)], fill=PERI)
    ImageDraw.Draw(card).text((_s(30), _s(530)), _short(keyword, 18).lower(), font=font("mono", 26), fill=SLATE)
    rot = card.rotate(-6, expand=True, fillcolor=NAVY)
    p.im.paste(rot, (_s(BASE_W - M - 600), _s(190)))
    y = _title_block(p, title, 860, W, PERI, 80, width=BASE_W - 2 * M)
    p.text(M, 210, label(), "bold", 18, PERI)
    _promise_block(p, promise, 250, TEXT_SOFT, 24, 5, width=360)
    _std_bottom(p, keyword)
    return p.im


def _cover_duotone(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    from PIL import ImageOps
    p = Page(NAVY)
    art = _art_for(title + " " + " ".join(chips), keyword + "duo")
    if art:
        g = ImageOps.fit(art, (_s(BASE_W), _s(820)), Image.LANCZOS).convert("L")
        p.im.paste(ImageOps.colorize(g, NAVY, PERI), (0, 0))
    else:
        p.rect(0, 0, BASE_W, 820, PERI)
    p.rect(0, 720, BASE_W, BASE_H - 720, NAVY)
    p.rect(M, 640, 300, 60, NAVY, r=12)
    p.text(M + 22, 670, label(), "bold", 20, PERI, anchor="lm")
    p.logo(BASE_W - M - 110, 56, 110)
    y = _title_block(p, title, 760, W, PERI, 84)
    _promise_block(p, promise, y + 10, TEXT_SOFT, 24, 2)
    _std_bottom(p, keyword)
    return p.im


def _cover_halfleft(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    art = _art_for(title + " " + " ".join(chips), keyword + "half")
    if art:
        _paste_art(p, art, 0, 0, 430, BASE_H - 210)
    else:
        p.rect(0, 0, 430, BASE_H - 210, VIOLET)
    x = 480
    p.logo(x, 60, 90)
    p.text(x, 190, label(), "bold", 18, VIOLET)
    lines, sz = _title_lines(title, 72, BASE_W - x - M)
    y = 230
    for ln in lines:
        p.text(x, y, ln, "xbold", sz, INK); y += sz * 1.07
    for ln in wrap_plain(promise, "medium", 24, BASE_W - x - M)[:5]:
        p.text(x, y + 18, ln, "medium", 24, SLATE); y += 33
    p.text(x, y + 40, _short(f"{n_pages} pages · {n_sections} chapters", 40), "mono", 18, VIOLET)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_rings(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    cx, cy = BASE_W - 120, 230
    for k in range(9):
        rr = 60 + k * 52
        p.d.ellipse([_s(cx - rr), _s(cy - rr), _s(cx + rr), _s(cy + rr)], outline=_mix(NAVY, PERI, 0.2 + 0.08 * k),
                    width=_s(3))
    _brand_row(p, 56)
    p.text(M, 470, _pill(category), "bold", 18, PERI)
    y = _title_block(p, title, 510, W, PERI, 92)
    y = _promise_block(p, promise, y + 14, TEXT_SOFT, 27, 3)
    p.text(M, y + 6, _proof(n_pages, n_sections, action, has_code), "mono", 18, PERI)
    _std_bottom(p, keyword)
    return p.im


def _cover_tabs(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(_mix(PAPER, VIOLET, 0.05))
    tabs = _chapters(chips, 4)
    tw = (BASE_W - 2 * M) / max(1, len(tabs))
    for i, t in enumerate(tabs):
        col = VIOLET if i == 0 else _mix(VIOLET, PAPER, 0.7 - 0.12 * i)
        p.rect(M + i * tw, 200, tw - 10, 90, col, r=16)
        p.text(M + i * tw + 18, 222, _short(t, 15), "semi", 20, W if i == 0 else INK)
    p.rect(M, 270, BASE_W - 2 * M, 700, PAPER, r=20)
    p.rect(M, 270, BASE_W - 2 * M, 700, None, outline=VIOLET, width=3, r=20)
    _brand_row(p, 56, on_dark=False, size=100)
    y = 330
    lines, sz = _title_lines(title, 80, BASE_W - 2 * M - 80)
    for ln in lines:
        p.text(M + 40, y, ln, "xbold", sz, INK); y += sz * 1.07
    for ln in wrap_plain(promise, "medium", 26, BASE_W - 2 * M - 80)[:3]:
        p.text(M + 40, y + 16, ln, "medium", 26, SLATE); y += 36
    p.text(M + 40, 920, label(), "bold", 18, VIOLET)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_postcard(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page((250, 246, 236))
    p.rect(M, 60, BASE_W - 2 * M, 900, None, outline=SLATE, width=2, r=10)
    sx, sy = BASE_W - M - 200, 90
    p.rect(sx, sy, 170, 200, None, outline=VIOLET, width=4)
    p.logo(sx + 25, sy + 30, 120)
    p.text(sx + 85, sy + 168, label().split()[0], "mono", 16, VIOLET, anchor="ma")
    p.text(M + 30, 100, "Data AI Mentor", "xbold", 30, INK)
    p.text(M + 30, 142, "Data | AI | Cloud | Career", "medium", 19, SLATE)
    lines, sz = _title_lines(title, 80, BASE_W - 2 * M - 60)
    y = 360
    for ln in lines:
        p.text(M + 30, y, ln, "xbold", sz, INK); y += sz * 1.07
    for i in range(4):
        p.rect(M + 30, y + 40 + i * 60, BASE_W - 2 * M - 60, 2, _mix(SLATE, PAPER, 0.5))
    for i, ln in enumerate(wrap_plain(promise, "medium", 24, BASE_W - 2 * M - 60)[:4]):
        p.text(M + 30, y + 8 + i * 60, ln, "medium", 24, SLATE)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_matrix(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    import hashlib
    p = Page(NAVY)
    seed = hashlib.sha256(keyword.encode()).digest()
    chars = (keyword + "01{}[]<>=").upper()
    for col in range(0, BASE_W, 36):
        n = 4 + seed[(col // 36) % len(seed)] % 14
        for r in range(n):
            ch = chars[(col + r * 7) % len(chars)]
            p.text(col + 8, 20 + r * 34, ch, "mono", 22, _mix(NAVY, PERI, 0.15 + 0.6 * (r == n - 1)))
    p.rect(0, 560, BASE_W, BASE_H - 560, NAVY)
    _brand_row(p, 600, size=96)
    y = _title_block(p, title, 740, W, PERI, 84)
    _promise_block(p, promise, y + 10, TEXT_SOFT, 25, 2)
    _std_bottom(p, keyword)
    return p.im


def _cover_venn(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    _brand_row(p, 56, on_dark=False)
    a, b = (_chapters(chips, 2) + ["Theory", "Practice"])[:2]
    over = Image.new("RGBA", p.im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    for cx, col in ((BASE_W / 2 - 130, VIOLET), (BASE_W / 2 + 130, PERI)):
        od.ellipse([_s(cx - 220), _s(200), _s(cx + 220), _s(640)], fill=col + (120,))
    p.im.paste(over, (0, 0), over)
    p.text(BASE_W / 2 - 230, 420, _short(a, 14), "bold", 24, INK, anchor="mm")
    p.text(BASE_W / 2 + 230, 420, _short(b, 14), "bold", 24, INK, anchor="mm")
    p.text(BASE_W / 2, 420, "you", "xbold", 30, W, anchor="mm")
    y = _title_block(p, title, 690, INK, VIOLET, 84)
    _promise_block(p, promise, y + 10, SLATE, 25, 3)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_timeline(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    y = _title_block(p, title, 220, W, PERI, 86)
    y = _promise_block(p, promise, y + 12, TEXT_SOFT, 26, 2)
    items = _chapters(chips, 5)
    ty = max(y + 80, 700)
    p.rect(M, ty, BASE_W - 2 * M, 4, PERI)
    step = (BASE_W - 2 * M) / max(1, len(items) - 1) if len(items) > 1 else 0
    for i, it in enumerate(items):
        x = M + i * step
        p.d.ellipse([_s(x - 14), _s(ty - 12), _s(x + 14), _s(ty + 16)], fill=PERI if i == len(items) - 1 else W)
        anchor = "la" if i == 0 else "ra" if i == len(items) - 1 else "ma"
        labs = wrap_plain(_short(it, 30), "semi", 18, step - 16 if step else 200)[:2]
        base = ty + 34 if i % 2 == 0 else ty - 34 - 26 * len(labs)
        for k, lab in enumerate(labs):
            p.text(x, base + k * 26, lab, "semi", 18, TEXT_SOFT, anchor=anchor)
    _std_bottom(p, keyword)
    return p.im


def _cover_minimal(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    p.logo(M, 60, 70)
    p.text(BASE_W - M, 90, label(), "bold", 18, SLATE, anchor="ra")
    lines, sz = _title_lines(title, 74, BASE_W - 2 * M - 120)
    y = 880 - len(lines) * sz * 1.08
    p.rect(M, y - 40, 60, 4, VIOLET)
    for ln in lines:
        p.text(M, y, ln, "xbold", sz, INK); y += sz * 1.08
    _promise_block(p, promise, y + 10, SLATE, 22, 2, width=BASE_W - 2 * M - 200)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_monogram(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    letter = (re.sub(r"[^A-Za-z]", "", keyword) or "D")[0].upper()
    p.text(BASE_W - M + 30, -40, letter, "xbold", 720, _mix(NAVY, PERI, 0.35), anchor="ra")
    _brand_row(p, 56)
    p.text(M, 640, _pill(category), "bold", 18, PERI)
    y = _title_block(p, title, 680, W, PERI, 88)
    _promise_block(p, promise, y + 12, TEXT_SOFT, 26, 2)
    _std_bottom(p, keyword)
    return p.im


def _cover_fan(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    items = _chapters(chips, 5)
    for i, it in enumerate(items):
        card = Image.new("RGBA", (_s(300), _s(400)), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        last = i == len(items) - 1
        cd.rounded_rectangle([0, 0, _s(300) - 1, _s(400) - 1], radius=_s(24),
                             fill=(PERI if last else _mix(NAVY_2, PERI, 0.15 * i)) + (255,))
        cd.text((_s(24), _s(24)), f"{i + 1:02d}", font=font("mono", 22), fill=NAVY if last else PERI_SOFT)
        for j, ln in enumerate(wrap_plain(it, "bold", 26, 250)[:4]):
            cd.text((_s(24), _s(80 + j * 36)), ln, font=font("bold", 26), fill=NAVY if last else W)
        rot = card.rotate(18 - i * 9, expand=True, resample=Image.BICUBIC)
        p.im.paste(rot, (_s(150 + i * 120), _s(200 + abs(2 - i) * 20)), rot)
    y = _title_block(p, title, 760, W, PERI, 82)
    _promise_block(p, promise, y + 8, TEXT_SOFT, 24, 2)
    _std_bottom(p, keyword)
    return p.im


def _cover_hex(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    import math
    p = Page(NAVY)
    r = 62
    for row in range(0, 8):
        for col in range(0, 10):
            cx = col * r * 1.75 + (r * 0.87 if row % 2 else 0)
            cy = 80 + row * r * 1.5
            if cy > 640:
                continue
            pts = [(_s(cx + r * math.cos(math.radians(60 * k + 30))), _s(cy + r * math.sin(math.radians(60 * k + 30))))
                   for k in range(6)]
            hi = (row * 3 + col) % 7 == 0
            p.d.polygon(pts, outline=_mix(NAVY, PERI, 0.35), fill=PERI if hi else None, width=_s(2))
    p.rect(M - 20, 40, 560, 140, NAVY, r=18)
    _brand_row(p, 56)
    y = _title_block(p, title, 690, W, PERI, 86)
    _promise_block(p, promise, y + 10, TEXT_SOFT, 25, 2)
    _std_bottom(p, keyword)
    return p.im


def _cover_ribbon(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    rib = Image.new("RGBA", (_s(700), _s(90)), VIOLET + (255,))
    ImageDraw.Draw(rib).text((_s(350), _s(45)), label(), font=font("xbold", 30), fill=W, anchor="mm")
    rib = rib.rotate(-35, expand=True, resample=Image.BICUBIC)
    p.im.paste(rib, (_s(BASE_W - 470), _s(-110)), rib)
    _brand_row(p, 56, on_dark=False)
    y = _title_block(p, title, 360, INK, VIOLET, 92)
    y = _promise_block(p, promise, y + 16, SLATE, 27, 3)
    p.text(M, y + 8, _proof(n_pages, n_sections, action, has_code), "mono", 18, VIOLET)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_kanban(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    cols = ["LEARN", "PRACTICE", "PROVE"]
    items = _chapters(chips, 6)
    cw = (BASE_W - 2 * M - 40) / 3
    for i, c in enumerate(cols):
        x = M + i * (cw + 20)
        p.rect(x, 210, cw, 420, NAVY_2, r=18)
        p.text(x + 20, 232, c, "bold", 16, PERI)
        for j in range(2):
            it = items[(i * 2 + j) % max(1, len(items))] if items else c
            p.rect(x + 14, 280 + j * 165, cw - 28, 140, PERI if (i == 2 and j == 1) else _mix(NAVY_2, PERI, 0.18), r=12)
            for k, ln in enumerate(wrap_plain(it, "semi", 19, cw - 60)[:3]):
                p.text(x + 30, 300 + j * 165 + k * 26, ln, "semi", 19, NAVY if (i == 2 and j == 1) else W)
    y = _title_block(p, title, 680, W, PERI, 84)
    _promise_block(p, promise, y + 8, TEXT_SOFT, 24, 2)
    _std_bottom(p, keyword)
    return p.im


def _cover_split_v(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(PAPER)
    p.rect(BASE_W - 380, 0, 380, BASE_H - 210, VIOLET)
    p.logo(BASE_W - 290, 80, 200)
    for i, c in enumerate(_chapters(chips, 5)):
        p.text(BASE_W - 350, 360 + i * 70, f"{i + 1:02d}  {_short(c, 16)}", "semi", 20, W)
    p.text(M, 90, "Data AI Mentor", "xbold", 30, INK)
    p.text(M, 132, label(), "bold", 18, VIOLET)
    lines, sz = _title_lines(title, 76, BASE_W - 380 - M - 50)
    y = 260
    for ln in lines:
        p.text(M, y, ln, "xbold", sz, INK); y += sz * 1.07
    _promise_block(p, promise, y + 14, SLATE, 24, 6, width=BASE_W - 380 - M - 50)
    _std_bottom(p, keyword, dark=False)
    return p.im


def _cover_bracket(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    p = Page(NAVY)
    _brand_row(p, 56)
    p.text(M - 20, 230, "{", "xbold", 520, PERI)
    lines, sz = _title_lines(title, 80, BASE_W - 2 * M - 260)
    y = 330
    for ln in lines:
        p.text(M + 210, y, ln, "xbold", sz, W); y += sz * 1.06
    p.text(BASE_W - M + 10, 230, "}", "xbold", 520, PERI, anchor="ra")
    _promise_block(p, promise, max(y + 30, 820), TEXT_SOFT, 26, 3)
    p.text(M, 210, label(), "bold", 18, PERI_SOFT)
    _std_bottom(p, keyword)
    return p.im


def _cover_dots(title, keyword, category, promise, chips, n_pages, n_sections, action, has_code):
    import math
    p = Page(PAPER)
    for row in range(14):
        for col in range(20):
            x, y = M + col * 48, 200 + row * 30
            d = math.hypot(col - 15, row - 4)
            r = max(1.5, 13 - d * 1.3)
            p.d.ellipse([_s(x - r), _s(y - r), _s(x + r), _s(y + r)], fill=_mix(VIOLET, PAPER, min(0.85, d * 0.07)))
    _brand_row(p, 56, on_dark=False)
    p.text(M, 640, label(), "bold", 18, VIOLET)
    y = _title_block(p, title, 680, INK, VIOLET, 86)
    _promise_block(p, promise, y + 10, SLATE, 25, 2)
    _std_bottom(p, keyword, dark=False)
    return p.im


NEW_COVERS = ("corner", "grid9", "index", "spotlight", "wave", "frame", "diagonal", "chart", "codecard", "quote",
              "steps", "badges", "notebook", "polaroid", "duotone", "halfleft", "rings", "tabs", "postcard",
              "matrix", "venn", "timeline", "minimal", "monogram", "fan", "hex", "ribbon", "kanban", "split-v",
              "bracket", "dots")
COVERS = tuple(COVERS) + tuple(c for c in NEW_COVERS if c not in COVERS)
