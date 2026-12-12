"""Scene art policy: local inference only.

Until a local Diffusers/ComfyUI worker is configured, the reel uses its native
motion-graphics design. No hosted image-generation endpoint is called.
"""

from __future__ import annotations

import os
import random
from pathlib import Path


def generate(prompt: str, out: Path, seed: int = 0, log=print) -> dict | None:
    """Use deterministic motion graphics; remote image APIs are deliberately disabled."""
    if os.environ.get("AGENT_LLM") == "fake":
        return _placeholder(out, seed)
    return None


def _placeholder(out: Path, seed: int) -> dict:
    from PIL import Image, ImageDraw, ImageFilter
    r = random.Random(seed)
    w, h = 1024, 1024
    base = [r.randrange(20, 90) for _ in range(3)]
    im = Image.new("RGB", (w, h), tuple(base))
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(c + (200 - c) * k * 0.6) for c in base))
    for _ in range(14):
        x, y, s = r.randrange(w), r.randrange(h // 3, h), r.randrange(60, 260)
        d.rounded_rectangle([x, y, x + s, y + s * 1.6], 24, fill=tuple(r.randrange(60, 255) for _ in range(3)))
    im = im.filter(ImageFilter.GaussianBlur(2))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=88)
    return {"provider": "placeholder", "model": "offline"}
