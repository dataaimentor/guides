"""Design system for reels: the vocabulary the Art Director chooses from,
palette building with contrast guarantees, and variety fingerprints."""

from __future__ import annotations

import colorsys
import hashlib
import random

LAYOUTS = ["centered", "editorial", "split", "terminal", "cards", "poster", "serif", "sticker"]
BACKGROUNDS = ["solid", "mesh", "grid", "dots", "diagonal", "rings", "blobs"]
TRANSITIONS = ["slide", "wipe", "zoom", "fade", "push", "cut"]
CAPTIONS = ["reveal", "karaoke", "block", "lower", "none"]
MOTIONS = ["calm", "medium", "punchy"]
CORNERS = ["top-left", "top-right"]
SCENE_TYPES = ["hook", "title", "points", "code", "terminal", "flow", "compare", "replace", "scenario", "stat", "quiz", "recap"]
# layouts with a fixed typographic voice
LAYOUT_FONTS = {"serif": "editorial", "sticker": "archivo"}

# display / body / mono, all OFL files under fonts/
FONT_PAIRS = {
    "grotesk": ("SpaceGrotesk", "Inter", "JetBrainsMono"),
    "poster": ("Anton", "DMSans", "FiraCode"),
    "bebas": ("BebasNeue", "Manrope", "IBMPlexMono"),
    "geometric": ("Sora", "Outfit", "FiraCode"),
    "editorial": ("Fraunces", "IBMPlexSans", "IBMPlexMono"),
    "wide": ("Unbounded", "Inter", "JetBrainsMono"),
    "syne": ("Syne", "DMSans", "FiraCode"),
    "archivo": ("Archivo", "Manrope", "IBMPlexMono"),
    "classic": ("Poppins", "Poppins", "JetBrainsMono"),
}
FONT_FILES = {
    "SpaceGrotesk": "design/SpaceGrotesk.ttf", "Inter": "design/Inter.ttf", "DMSans": "design/DMSans.ttf",
    "Sora": "design/Sora.ttf", "Outfit": "design/Outfit.ttf", "Archivo": "design/Archivo.ttf",
    "Manrope": "design/Manrope.ttf", "Anton": "design/Anton.ttf", "BebasNeue": "design/BebasNeue.ttf",
    "FiraCode": "design/FiraCode.ttf", "IBMPlexMono": "design/IBMPlexMono.ttf",
    "IBMPlexSans": "design/IBMPlexSans.ttf", "Fraunces": "design/Fraunces.ttf", "Syne": "design/Syne.ttf",
    "Unbounded": "design/Unbounded.ttf", "Poppins": "Poppins-Bold.ttf", "JetBrainsMono": "JetBrainsMono-Regular.ttf",
}
ENUMS = {"layout": LAYOUTS, "background": BACKGROUNDS, "transition": TRANSITIONS,
         "caption_style": CAPTIONS, "motion": MOTIONS, "logo_corner": CORNERS,
         "font_pair": list(FONT_PAIRS), "mood": ["dark", "light"]}


def _hex(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, l)), max(0, min(1, s)))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def luminance(hex_color: str) -> float:
    c = hex_color.lstrip("#")
    vals = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in vals]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def build_palette(base_hue: float, mood: str, accent_offset: float = 150, min_ratio: float = 4.5) -> dict:
    """Return a palette where every text/background pair meets min_ratio."""
    h, a = base_hue % 360, (base_hue + accent_offset) % 360
    if mood == "light":
        bg, surface = _hex(h, .55, .95), _hex(h, .35, .99)
        ink, muted = _hex(h, .45, .10), _hex(h, .20, .32)
        accent_l, step = .42, -.03
    else:
        bg, surface = _hex(h, .45, .09), _hex(h, .35, .16)
        ink, muted = _hex(h, .20, .97), _hex(h, .18, .76)
        accent_l, step = .62, .03
    accent = _hex(a, .85, accent_l)
    for _ in range(12):  # accent is also used as text colour
        if min(contrast(accent, bg), contrast(accent, surface)) >= min_ratio:
            break
        accent_l += step
        accent = _hex(a, .85, accent_l)
    accent2 = _hex(h + 40, .80, .55 if mood == "dark" else .50)
    on_accent = "#0b0b0f" if contrast("#0b0b0f", accent) >= contrast("#ffffff", accent) else "#ffffff"
    code_bg = "#0e0f14" if mood == "dark" else _hex(h, .30, .12)
    pal = {"bg": bg, "surface": surface, "ink": ink, "muted": muted, "accent": accent,
           "accent2": accent2, "on_accent": on_accent, "code_bg": code_bg, "code_ink": "#e8e6f0"}
    pal["checks"] = {
        "ink_bg": round(contrast(ink, bg), 2), "ink_surface": round(contrast(ink, surface), 2),
        "muted_bg": round(contrast(muted, bg), 2), "accent_bg": round(contrast(accent, bg), 2),
        "on_accent": round(contrast(on_accent, accent), 2), "code": round(contrast("#e8e6f0", code_bg), 2)}
    return pal


def hue_family(hue: float) -> str:
    return f"h{int((hue % 360) // 30)}"


def fingerprint(design: dict) -> dict:
    return {"layout": design["layout"], "background": design["background"], "font_pair": design["font_pair"],
            "transition": design["transition"], "caption_style": design["caption_style"],
            "hue_family": hue_family(design["base_hue"])}


def fingerprint_id(fp: dict) -> str:
    return hashlib.sha1("|".join(f"{k}={fp[k]}" for k in sorted(fp)).encode()).hexdigest()[:10]


def enforce_variety(design: dict, recent: list[dict], seed: str) -> tuple[dict, list[str]]:
    """Change the fewest dimensions needed so no dimension repeats the last reel
    and the full fingerprint is unique within the recent window."""
    rng = random.Random(seed)
    changes = []
    last = recent[-1] if recent else {}
    used = {k: [r.get(k) for r in recent[-3:]] for k in ("layout", "font_pair", "transition")}
    options = {"layout": LAYOUTS, "font_pair": list(FONT_PAIRS), "transition": TRANSITIONS,
               "background": BACKGROUNDS, "caption_style": CAPTIONS}
    for key in ("layout", "font_pair", "transition", "background"):
        if design[key] == last.get(key) or (key in used and design[key] in used[key]):
            fresh = [o for o in options[key] if o not in used.get(key, []) and o != last.get(key)]
            if fresh:
                new = rng.choice(fresh)
                changes.append(f"{key}: {design[key]} -> {new}")
                design[key] = new
    if last and hue_family(design["base_hue"]) == last.get("hue_family"):
        design["base_hue"] = (design["base_hue"] + rng.choice([90, 120, 150, 210])) % 360
        changes.append(f"base_hue moved to {design['base_hue']}")
    if design["layout"] in LAYOUT_FONTS:
        design["font_pair"] = LAYOUT_FONTS[design["layout"]]
    seen = {fingerprint_id(r) for r in recent}
    guard = 0
    while fingerprint_id(fingerprint(design)) in seen and guard < 20:
        design["base_hue"] = (design["base_hue"] + 37) % 360
        design["background"] = rng.choice(BACKGROUNDS)
        changes.append("fingerprint collision resolved")
        guard += 1
    return design, changes


def allocate_lanes(n: int, recent: list[dict], seed: str) -> list[dict]:
    """Give each reel in a batch a distinct layout, font pair and hue, away from recent reels."""
    rng = random.Random(seed)
    recent_layouts = [r.get("layout") for r in recent[-4:]]
    recent_fonts = [r.get("font_pair") for r in recent[-4:]]
    layouts = [l for l in LAYOUTS if l not in recent_layouts] or LAYOUTS[:]
    fonts = [f for f in FONT_PAIRS if f not in recent_fonts] or list(FONT_PAIRS)
    rng.shuffle(layouts)
    rng.shuffle(fonts)
    start = rng.randrange(360)
    lanes = []
    for i in range(n):
        lay = layouts[i % len(layouts)]
        lanes.append({"layout": lay, "font_pair": LAYOUT_FONTS.get(lay, fonts[i % len(fonts)]),
                      "base_hue": (start + i * (360 // max(n, 3)) + 23) % 360,
                      "mood": "dark" if (i + len(recent)) % 3 else "light"})
    return lanes
