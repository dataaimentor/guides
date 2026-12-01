"""Render a guide spec into 20 document-style 1080x1350 JPEG carousel pages."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
HANDLE = "@dataaimentor"

W, H = 1080, 1350
X0, X1 = 56, 1024
CW = X1 - X0
BOTTOM = 1245  # content must end above the footer
TOTAL_PAGES = 20
SECTIONS_PER_PHASE = (4, 4, 5)

INK, BODY, MUTED = (8, 18, 52), (36, 43, 66), (96, 104, 130)
RULE, PANEL = (219, 218, 234), (245, 245, 250)
ACCENT, ACCENT_BG = (76, 29, 190), (240, 236, 253)  # logo purple
LOGO = ROOT / "assets" / "logo.png"
WHITE = (255, 255, 255)

FILES = {
    "r": "Poppins-Regular.ttf",
    "m": "Poppins-Medium.ttf",
    "b": "Poppins-Bold.ttf",
    "c": "JetBrainsMono-Regular.ttf",
}

# Characters Gemini likes to emit that the bundled fonts may not contain.
REPLACE = {"→": "->", "←": "<-", "↔": "<->", "⇒": "=>", "≥": ">=",
           "≤": "<=", "≠": "!=", "✓": "-", "✔": "-", "\t": "    "}


def apply_document_theme(spec: dict) -> str:
    """Apply a subject- and intensity-aware palette and font pairing to all guide pages."""
    global INK, BODY, MUTED, RULE, PANEL, ACCENT, ACCENT_BG
    subject = " ".join([
        str(spec.get("title", "")), str(spec.get("tagline", "")),
        str(spec.get("description", "")),
        " ".join(str(p.get("name", "")) + " " + " ".join(
            str(s.get("title", "")) + " " + str(s.get("keywords", ""))
            for s in p.get("sections", [])
        ) for p in spec.get("phases", [])),
    ]).lower()

    if any(word in subject for word in ("security", "cybersecurity", "privacy", "compliance", "threat", "incident", "zero trust")):
        INK, BODY, MUTED = (42, 16, 20), (76, 35, 40), (132, 73, 76)
        RULE, PANEL = (242, 198, 198), (255, 241, 240)
        ACCENT, ACCENT_BG = (185, 28, 28), (254, 226, 226)
        FILES["b"], FILES["m"] = "JetBrainsMono-Regular.ttf", "JetBrainsMono-Regular.ttf"
        theme = "critical-red-mono"
    elif any(word in subject for word in ("production", "architecture", "optimization", "observability", "streaming", "advanced", "agentic", "distributed")):
        INK, BODY, MUTED = (8, 25, 43), (32, 53, 72), (91, 112, 132)
        RULE, PANEL = (190, 224, 235), (235, 248, 252)
        ACCENT, ACCENT_BG = (8, 145, 178), (207, 250, 254)
        FILES["b"], FILES["m"] = "JetBrainsMono-Regular.ttf", "Poppins-Medium.ttf"
        theme = "engineering-cyan-mono"
    elif any(word in subject for word in ("llm", "rag", "agent", "generative ai", "genai", "foundation model", "machine learning")):
        INK, BODY, MUTED = (20, 18, 48), (48, 43, 78), (104, 99, 137)
        RULE, PANEL = (220, 214, 246), (244, 240, 255)
        ACCENT, ACCENT_BG = (91, 50, 214), (240, 236, 253)
        FILES["b"], FILES["m"] = "Poppins-Bold.ttf", "Poppins-Medium.ttf"
        theme = "ai-indigo-editorial"
    elif any(word in subject for word in ("cloud", "database", "sql", "warehouse", "data engineering", "pipeline", "etl")):
        INK, BODY, MUTED = (37, 27, 23), (67, 52, 45), (126, 103, 91)
        RULE, PANEL = (235, 216, 203), (250, 243, 236)
        ACCENT, ACCENT_BG = (194, 83, 43), (255, 237, 213)
        FILES["b"], FILES["m"] = "Poppins-Bold.ttf", "JetBrainsMono-Regular.ttf"
        theme = "data-terracotta-mixed"
    else:
        INK, BODY, MUTED = (13, 35, 30), (43, 68, 60), (91, 119, 107)
        RULE, PANEL = (205, 226, 215), (239, 248, 242)
        ACCENT, ACCENT_BG = (15, 118, 110), (220, 252, 231)
        FILES["b"], FILES["m"] = "Poppins-Bold.ttf", "Poppins-Medium.ttf"
        theme = "learning-sage"
    font.cache_clear()
    _charset.cache_clear()
    return theme


class Overflow(Exception):
    """A page cannot fit even at the smallest readable size."""


@lru_cache(maxsize=None)
def font(style: str, size: int) -> ImageFont.FreeTypeFont:
    # BASIC layout turns off ligatures, so code such as "->" or "<=" shows as typed.
    return ImageFont.truetype(str(FONTS / FILES[style]), size, layout_engine=ImageFont.Layout.BASIC)


@lru_cache(maxsize=None)
def _charset(style: str) -> frozenset:
    from fontTools.ttLib import TTFont

    return frozenset(TTFont(str(FONTS / FILES[style])).getBestCmap())


def clean(text: object, style: str = "r") -> str:
    out = str(text)
    for old, new in REPLACE.items():
        out = out.replace(old, new)
    chars = _charset(style)
    return "".join(ch for ch in out if ch == "\n" or ord(ch) in chars)


def width(text: str, f: ImageFont.FreeTypeFont) -> float:
    return f.getlength(text)


def wrap(text: str, f: ImageFont.FreeTypeFont, max_w: int, first_indent: float = 0) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        candidate = f"{cur} {word}".strip()
        limit = max_w - (first_indent if not lines else 0)
        if cur and width(candidate, f) > limit:
            lines.append(cur)
            cur = word
        else:
            cur = candidate
        while width(cur, f) > max_w:
            cut = len(cur) - 1
            while cut > 1 and width(cur[:cut], f) > max_w:
                cut -= 1
            lines.append(cur[:cut])
            cur = cur[cut:]
    if cur:
        lines.append(cur)
    return lines or [""]


class Page:
    def __init__(self) -> None:
        self.img = Image.new("RGB", (W, H), WHITE)
        self.d = ImageDraw.Draw(self.img)

    def logo(self, x: int, y: int, size: int):
        with Image.open(LOGO) as src:
            mark = src.convert("RGBA").resize((size, size), Image.LANCZOS)
        self.img.paste(mark, (x, y), mark)

    def text(self, x, y, text, style="r", size=26, fill=BODY, anchor="la"):
        self.d.text((x, y), clean(text, style), font=font(style, size), fill=fill, anchor=anchor)

    def para(self, y, text, style="r", size=26, fill=BODY, x=X0, max_w=CW, leading=1.45) -> int:
        f = font(style, size)
        for line in wrap(clean(text, style), f, max_w):
            self.d.text((x, y), line, font=f, fill=fill)
            y += round(size * leading)
        return y

    def rich(self, y, label, text, size, x=X0, max_w=CW, fill=BODY, leading=1.45) -> int:
        """Bold lead-in followed by regular text that wraps under the lead-in."""
        fb, fr = font("b", size), font("r", size)
        step = round(size * leading)
        indent = 0.0
        if label:
            label = clean(label, "b").rstrip(":") + ":"
            if width(label, fb) > max_w:
                for line in wrap(label, fb, max_w):
                    self.d.text((x, y), line, font=fb, fill=INK)
                    y += step
            else:
                self.d.text((x, y), label, font=fb, fill=INK)
                indent = width(label + " ", fb)
        body = clean(text)
        words = body.split()
        first = ""
        while words and width(f"{first} {words[0]}".strip(), fr) <= max_w - indent:
            first = f"{first} {words.pop(0)}".strip()
        self.d.text((x + indent, y), first, font=fr, fill=fill)
        y += step
        if words:
            for line in wrap(" ".join(words), fr, max_w):
                self.d.text((x, y), line, font=fr, fill=fill)
                y += step
        return y

    def rule(self, y, color=RULE, h=2, x0=X0, x1=X1):
        self.d.rectangle([x0, y, x1, y + h - 1], fill=color)

    def footer(self, title: str, number: int):
        self.rule(1272)
        f = font("r", 20)
        label = clean(title)
        while width(label, f) > 520 and len(label) > 10:
            label = label[:-4].rstrip() + "..."
        self.text(X0, 1292, label, size=20, fill=MUTED)
        self.text(W // 2 + 90, 1292, f"{number} / {TOTAL_PAGES}", "m", 20, INK, "ma")
        self.text(X1, 1292, HANDLE, "b", 21, ACCENT, "ra")


# ---------------------------------------------------------------- flowing blocks

def code_block(page: Page, y: int, code: str, size: int) -> int:
    lines = clean(code, "c").rstrip().split("\n")
    code_size = max(15, round(size * 0.8))
    longest = max(lines, key=len)
    while width(longest, font("c", code_size)) > CW - 40 and code_size > 15:
        code_size -= 1
    f = font("c", code_size)
    if width(longest, f) > CW - 40:
        raise Overflow(f"code line too long: {longest[:60]}...")
    step = round(code_size * 1.42)
    h = len(lines) * step + 24
    page.d.rounded_rectangle([X0, y, X1, y + h], radius=12, fill=PANEL)
    ty = y + 12
    for line in lines:
        comment = line.lstrip().startswith(("#", "--", "//"))
        page.d.text((X0 + 20, ty), line, font=f, fill=MUTED if comment else INK)
        ty += step
    return y + h


def table_block(page: Page, y: int, block: dict, size: int) -> int:
    rows = [block["columns"]] + block["rows"]
    cols = len(block["columns"])
    fs = size - 2
    # Column widths follow the longest cell, within sensible bounds.
    weights = [min(max(max(len(str(r[i])) for r in rows), 8), 34) for i in range(cols)]
    widths = [CW * w // sum(weights) for w in weights]
    widths[-1] = CW - sum(widths[:-1])
    for n, row in enumerate(rows):
        styles = ["b" if n == 0 or i == 0 else "r" for i in range(cols)]
        cells = [wrap(clean(c, st), font(st, fs), w - 20) for c, st, w in zip(row, styles, widths)]
        step = round(fs * 1.35)
        h = max(map(len, cells)) * step + 12
        if n == 0:
            page.d.rectangle([X0, y, X1, y + h], fill=INK)
        elif n % 2 == 0:
            page.d.rectangle([X0, y, X1, y + h], fill=PANEL)
        x = X0
        for lines, st, w in zip(cells, styles, widths):
            ty = y + 6
            for line in lines:
                page.d.text((x + 10, ty), line, font=font(st, fs), fill=WHITE if n == 0 else BODY)
                ty += step
            x += w
        y += h
        page.rule(y, h=1)
    return y + 1


def revise_block(page: Page, y: int, block: dict, size: int) -> int:
    """Boxed question and answer pairs for quick revision."""
    def content(top: int) -> int:
        cy = page.para(top + 10, "QUICK REVISION", "b", size - 2, ACCENT, X0 + 20, CW - 40, 1.4)
        for item in block["items"]:
            cy = page.para(cy + 3, "Q. " + item["q"], "b", size - 1, INK, X0 + 20, CW - 40, 1.35)
            cy = page.para(cy, item["a"], "r", size - 1, BODY, X0 + 20, CW - 40, 1.35)
        return cy + 12

    end = content(y)
    page.d.rounded_rectangle([X0, y, X1, end], radius=12, fill=WHITE, outline=ACCENT, width=2)
    content(y)
    return end


def draw_block(page: Page, y: int, block: dict, size: int) -> int:
    kind = block["type"]
    if kind == "table":
        return table_block(page, y, block, size)
    if kind == "revise":
        return revise_block(page, y, block, size)
    if kind == "text":
        return page.para(y, block["text"], size=size, leading=1.38)
    if kind == "heading":
        return page.para(y, block["text"], "b", round(size * 1.1), ACCENT, leading=1.3)
    if kind == "bullets":
        for item in block["items"]:
            page.d.ellipse([X0 + 3, y + size * 0.58, X0 + 10, y + size * 0.58 + 7], fill=ACCENT)
            y = page.rich(y, item.get("label", ""), item["text"], size, X0 + 24, CW - 24, leading=1.36) + 1
        return y
    if kind == "code":
        return code_block(page, y, block["code"], size)
    if kind == "callout":
        args = (y + 8, block["label"], block["text"], size - 1, X0 + 24, CW - 40, BODY, 1.36)
        box_end = page.rich(*args) + 8
        page.d.rectangle([X0, y, X1, box_end], fill=ACCENT_BG)
        page.rich(*args)
        page.d.rectangle([X0, y, X0 + 6, box_end], fill=ACCENT)
        return box_end
    raise ValueError(f"unknown block type: {kind}")


def flow(build_header, blocks: list[dict], sizes=range(27, 19, -1)) -> Page:
    """Pick the largest body size at which the page fits, then spread spare space."""
    for size in sizes:
        gap = round(size * 0.5)
        page = Page()
        try:
            y = build_header(page)
            for block in blocks:
                y = draw_block(page, y, block, size) + gap
        except Overflow:
            continue
        end = y - gap
        if end > BOTTOM:
            continue
        extra = min(18, (BOTTOM - end) // max(1, len(blocks) - 1))
        page = Page()
        y = build_header(page)
        for block in blocks:
            y = draw_block(page, y, block, size) + gap + extra
        return page
    raise Overflow("page content does not fit; shorten it")


def title_header(title: str):
    def build(page: Page) -> int:
        page.d.rectangle([X0, 44, X0 + 60, 51], fill=ACCENT)
        y = page.para(64, title, "b", 38, INK, leading=1.28)
        page.rule(y + 6)
        return y + 22

    return build


def section_header(phase_no: int, phase: dict, section_no: int, section: dict, first: bool):
    def build(page: Page) -> int:
        label = f"PHASE {phase_no:02d}  |  {phase['name'].upper()}"
        if first:  # a filled band marks the start of a phase
            page.d.rounded_rectangle([X0, 36, X1, 86], radius=10, fill=INK)
            page.text(X0 + 20, 61, label, "b", 22, WHITE, "lm")
            page.text(X1 - 20, 61, f"{phase_hours(phase)} h study time", "m", 20, WHITE, "rm")
        else:
            page.text(X0, 61, label, "m", 18, ACCENT, "lm")
            page.rule(86)
        y = page.para(100, f"{section_no}. {section['title']}", "b", 34, INK, leading=1.28)
        return y + 10

    return build


# ---------------------------------------------------------------- fixed layouts

def phase_hours(phase: dict) -> int:
    return sum(int(s["hours"]) for s in phase["sections"])


def cover(spec: dict) -> Page:
    p = Page()
    p.d.rectangle([0, 0, W, 18], fill=ACCENT)
    p.logo(X1 - 190, 44, 190)
    p.text(X0, 110, "DATA AI MENTOR", "b", 30, ACCENT)
    p.text(X0, 156, f"REVISION HANDBOOK  |  {spec['edition']} EDITION", "m", 22, MUTED)
    size = 80
    title = clean(spec["title"].upper(), "b")
    while size > 52 and (len(wrap(title, font("b", size), CW)) > 3
                         or any(width(w, font("b", size)) > CW for w in title.split())):
        size -= 2
    y = p.para(270, title, "b", size, INK, leading=1.2)
    p.d.rectangle([X0, y + 24, X0 + 120, y + 34], fill=ACCENT)
    y = p.para(y + 72, spec["tagline"], "m", 38, INK)
    y = p.para(y + 14, spec["description"], size=29, fill=MUTED)
    if y > 820:
        raise Overflow("cover title or description too long")
    col = (CW - 56) // 3
    for i, phase in enumerate(spec["phases"]):
        x = X0 + i * (col + 28)
        p.rule(850, INK, 5, x, x + col)
        p.text(x, 874, f"PHASE {i + 1:02d}", "m", 19, ACCENT)
        p.text(x, 904, phase["name"], "b", 32, INK)
        p.text(x, 952, f"{phase_hours(phase)} h", "m", 24, INK)
        if p.para(996, phase["summary"], size=21, fill=MUTED, x=x, max_w=col) > 1150:
            raise Overflow("phase summary too long for the cover")
    p.rule(1170)
    total = sum(phase_hours(ph) for ph in spec["phases"])
    stats = f"13 topics    {len(spec['projects'])} projects    3 levels    {total} h guided path"
    p.text(X0, 1192, stats, "m", 24, INK)
    p.text(X0, 1270, "Swipe to start  >", "m", 24, MUTED)
    p.text(X1, 1268, HANDLE, "b", 28, ACCENT, "ra")
    return p


def contents(spec: dict) -> Page:
    p = Page()
    y = title_header("Contents")(p)
    rows = [("About this guide", 3)]
    number = 1
    for phase in spec["phases"]:
        for section in phase["sections"]:
            rows.append((f"{number}. {section['title']}", number + 3))
            number += 1
    rows += [("Project roadmap", 17), ("Learning roadmap", 18), ("Cheat sheet", 19)]
    step = (BOTTOM - y) // len(rows)
    f = font("r", 27)
    for label, page_no in rows:
        label = clean(label)
        while width(label, f) > CW - 90:
            label = label[:-4].rstrip() + "..."
        p.d.text((X0, y), label, font=f, fill=BODY)
        x = X0 + width(label, f) + 16
        while x < X1 - 52:
            p.d.ellipse([x, y + 27, x + 3, y + 30], fill=(170, 178, 190))
            x += 14
        p.text(X1, y, str(page_no), "m", 27, INK, "ra")
        y += step
    return p


def about(spec: dict) -> Page:
    path = [{"label": ph["name"] + f" ({phase_hours(ph)} h)", "text": ph["summary"]} for ph in spec["phases"]]
    blocks = []
    for heading, items in (
        ("Learning path", path),
        ("Prerequisites", [{"text": t} for t in spec["about"]["prerequisites"]]),
        ("What you will be able to do", [{"text": t} for t in spec["about"]["outcomes"]]),
        ("How to use this guide", [{"text": t} for t in spec["about"]["how_to"]]),
    ):
        blocks += [{"type": "heading", "text": heading}, {"type": "bullets", "items": items}]
    blocks += [{"type": "heading", "text": "Key terms"},
               {"type": "table", "columns": ["Term", "Meaning"], "rows": spec["key_terms"]}]
    return flow(title_header("About this guide"), blocks)


def projects(spec: dict) -> Page:
    blocks = []
    for i, pr in enumerate(spec["projects"], 1):
        blocks.append({"type": "heading", "text": f"P{i}. {pr['name']}  ({pr['level']})"})
        blocks.append({"type": "bullets", "items": [
            {"label": "Build", "text": pr["build"]}, {"label": "Proves", "text": pr["skills"]}]})
    return flow(title_header("Project roadmap"), blocks)


def roadmap(spec: dict) -> Page:
    p = Page()
    y = title_header("Learning roadmap")(p)
    number = 1
    line_x = X0 + 22
    for phase in spec["phases"]:
        p.text(X0, y, phase["name"].upper(), "b", 22, ACCENT)
        p.text(X1, y, f"{phase_hours(phase)} h", "b", 22, INK, "ra")
        p.rule(y + 34)
        y += 44
        for section in phase["sections"]:
            p.d.line([(line_x, y), (line_x, y + 49)], fill=INK, width=2)
            p.d.ellipse([line_x - 18, y + 5, line_x + 18, y + 41], fill=INK)
            p.text(line_x, y + 23, str(number), "b", 17, WHITE, "mm")
            p.d.rounded_rectangle([X0 + 56, y + 2, X1, y + 44], radius=9, outline=INK, width=2)
            p.text(X0 + 74, y + 23, section["short"], "b", 21, INK, "lm")
            p.text(X1 - 78, y + 23, section["keywords"], "r", 17, MUTED, "rm")
            used = width(clean(section["short"], "b"), font("b", 21)) + width(clean(section["keywords"]), font("r", 17))
            if used > CW - 190:
                raise Overflow(f"roadmap row too long: {section['short']}")
            p.text(X1 - 16, y + 23, f"{section['hours']}h", "b", 18, INK, "rm")
            y += 49
            number += 1
        p.d.polygon([(line_x, y + 4), (line_x + 14, y + 18), (line_x, y + 32), (line_x - 14, y + 18)],
                    outline=INK, width=3)
        end = p.rich(y + 6, "Milestone", phase["milestone"], 18, X0 + 56, CW - 56)
        y = max(end, y + 36) + 14
    if y > BOTTOM + 14:
        raise Overflow("roadmap too tall; shorten milestones")
    return p


def cheat_sheet(spec: dict) -> Page:
    blocks = []
    for item in spec["cheat_sheet"]:
        blocks += [{"type": "heading", "text": item["heading"]}, {"type": "code", "code": item["code"]}]
    # First use the regular readable page renderer with a wider scale range.
    try:
        return flow(title_header("Cheat sheet"), blocks, sizes=range(27, 10, -1))
    except Overflow as original:
        pass

    # Guaranteed geometry-based fallback. This draws the same five examples
    # without the variable-height flow algorithm that caused the original
    # scheduled run to fail. Every text line is measured before it is drawn.
    page = Page()
    y = title_header("Cheat sheet")(page)
    gap = 9
    row_gap = 12
    heading_font = font("b", 20)
    code_font = font("c", 15)
    line_h = 21
    content_bottom = BOTTOM

    entries = []
    for item in spec["cheat_sheet"]:
        heading = clean(str(item.get("heading", ""))[:36], "b") or "Quick reference"
        raw_lines = [clean(line, "c") for line in str(item.get("code", "")).splitlines()]
        raw_lines = [line.rstrip() for line in raw_lines if line.strip()]
        if len(raw_lines) > 5:
            raw_lines = raw_lines[:2] + ["# ..."] + raw_lines[-2:]
        fitted_lines = []
        for line in raw_lines:
            # Wrap very long code lines rather than allowing them to escape
            # the card. Preserve all characters and token order.
            remaining = line
            while remaining and width(remaining, code_font) > CW - 34:
                cut = len(remaining)
                while cut > 1 and width(remaining[:cut], code_font) > CW - 34:
                    cut -= 1
                fitted_lines.append(remaining[:cut])
                remaining = remaining[cut:]
            fitted_lines.append(remaining)
        entries.append((heading, fitted_lines))

    # Compact layout has five equal cards, sized from the measured code lines.
    fixed = 5 * (gap + 31 + 12) + 4 * row_gap
    available_for_code = max(5 * line_h, content_bottom - y - fixed)
    per_card_lines = max(1, available_for_code // (5 * line_h))
    for index, (heading, lines) in enumerate(entries):
        remaining_cards = len(entries) - index
        remaining_height = content_bottom - y
        card_budget = max(heading_font.size + 20, remaining_height // remaining_cards - row_gap)
        max_lines = max(1, min(per_card_lines, (card_budget - 48) // line_h))
        if len(lines) > max_lines:
            # Keep the beginning and end so imports/context and final action
            # remain visible, with an explicit marker for omitted middle lines.
            if max_lines == 1:
                lines = [lines[0][:]]
            elif max_lines == 2:
                lines = lines[:1] + lines[-1:]
            else:
                keep_head = max_lines // 2
                keep_tail = max_lines - keep_head - 1
                lines = lines[:keep_head] + ["# ..."] + lines[-keep_tail:]
        card_h = 48 + max(1, len(lines)) * line_h
        if y + card_h > content_bottom:
            card_h = max(42, content_bottom - y)
        page.d.rounded_rectangle([X0, y, X1, y + card_h], radius=10, fill=PANEL)
        page.text(X0 + 16, y + 8, heading, "b", 20, ACCENT)
        code_y = y + 34
        for line in lines:
            if code_y + line_h > y + card_h:
                break
            page.d.text((X0 + 17, code_y), line, font=code_font, fill=MUTED if line.lstrip().startswith("#") else INK)
            code_y += line_h
        y += card_h + row_gap

    if y - row_gap > content_bottom:
        raise Overflow(f"cheat sheet compact fallback exceeded page bounds: {y}")
    return page


def closing(spec: dict) -> Page:
    p = Page()
    p.logo((W - 620) // 2, 120, 620)
    p.text(W // 2, 800, "Save this handbook", "b", 52, INK, "ma")
    p.text(W // 2, 884, "Revise it before your next interview", "r", 28, MUTED, "ma")
    p.d.rounded_rectangle([W // 2 - 270, 960, W // 2 + 270, 1040], radius=40, fill=ACCENT)
    p.text(W // 2, 1000, f"Follow {HANDLE}", "b", 32, WHITE, "mm")
    p.text(W // 2, 1100, "Send it to a friend who is learning Data & AI", "r", 26, MUTED, "ma")
    return p


def build_pages(spec: dict) -> list[Image.Image]:
    """Return exactly 20 page images, or raise Overflow naming the page that failed."""
    makers = [("cover", lambda: cover(spec)), ("contents", lambda: contents(spec)),
              ("about", lambda: about(spec))]
    number = 1
    for phase_no, phase in enumerate(spec["phases"], 1):
        for i, section in enumerate(phase["sections"]):
            header = section_header(phase_no, phase, number, section, i == 0)
            makers.append((f"section {number}",
                           lambda h=header, s=section: flow(h, s["blocks"])))
            number += 1
    makers += [("projects", lambda: projects(spec)), ("roadmap", lambda: roadmap(spec)),
               ("cheat sheet", lambda: cheat_sheet(spec)), ("closing", lambda: closing(spec))]
    if len(makers) != TOTAL_PAGES:
        raise ValueError(f"spec produces {len(makers)} pages, expected {TOTAL_PAGES}")

    images = []
    for page_no, (name, make) in enumerate(makers, 1):
        try:
            page = make()
        except Overflow as exc:
            raise Overflow(f"{name}: {exc}") from exc
        if page_no != 1:
            page.footer(f"{spec['title']} ({spec['edition']})", page_no)
        images.append(page.img)
    return images


def render(spec: dict, out_dir: Path) -> list[Path]:
    theme = apply_document_theme(spec)
    print(f"Guide visual theme: {theme}")
    images = build_pages(spec)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, img in enumerate(images, 1):
        path = out_dir / f"page-{i:02d}.jpg"  # zero-padded so uploads sort correctly
        img.save(path, "JPEG", quality=92, subsampling=0)
        paths.append(path)
    return paths


def save_pdf(page_paths: list[Path], pdf_path: Path) -> Path:
    """Combine rendered page images into a single multi-page PDF."""
    if not page_paths:
        raise ValueError("no pages to combine into PDF")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    images = []
    try:
        for p in page_paths:
            with Image.open(p) as im:
                images.append(im.convert("RGB"))
        images[0].save(
            pdf_path,
            "PDF",
            resolution=150.0,
            save_all=True,
            append_images=images[1:],
        )
    finally:
        for im in images:
            im.close()
    return pdf_path
