"""Kokoro-82M (Apache-2.0) voice-over on CPU via kokoro-onnx. No cloud TTS."""

from __future__ import annotations

import os
import re
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf

KOKORO_DIR = Path(os.environ.get("KOKORO_DIR", Path.home() / ".cache" / "kokoro"))
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
SR = 24000

SAY = [(r"@?dataaimentor", "Data A.I. Mentor"), (r"\bSQL\b", "sequel"), (r"\bETL\b", "E T L"),
       (r"\bELT\b", "E L T"), (r"\bAPI\b", "A P I"), (r"\bAPIs\b", "A P Is"), (r"\bLLMs?\b", "L L M"),
       (r"\bdbt\b", "D B T"), (r"\bCDC\b", "C D C"), (r"\bGCP\b", "G C P"), (r"\bAWS\b", "A W S"),
       (r"\bK8s\b", "Kubernetes"), (r"\bRAG\b", "rag"), (r"\bJSON\b", "jay-son"), (r"\bYAML\b", "yamel"),
       (r"\bS3\b", "S 3"), (r"->|→", " to "), (r"`", "")]


def spoken(text: str) -> str:
    out = text
    for pat, rep in SAY:
        out = re.sub(pat, rep, out)
    return re.sub(r"\s+", " ", out).strip()


def ensure_models() -> Path:
    KOKORO_DIR.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        path = KOKORO_DIR / name
        if not path.exists() or path.stat().st_size < 1_000_000:
            tmp = path.with_suffix(".part")
            urllib.request.urlretrieve(BASE + name, tmp)
            tmp.replace(path)
    return KOKORO_DIR


@lru_cache(maxsize=1)
def _engine():
    from kokoro_onnx import Kokoro
    d = ensure_models()
    return Kokoro(str(d / FILES[0]), str(d / FILES[1]))


def synth(text: str, voice: str, out_wav: Path, speed: float = 1.02) -> float:
    samples, sr = _engine().create(spoken(text), voice=voice, speed=speed, lang="en-us")
    samples = np.asarray(samples, dtype=np.float32)
    if samples.size < sr * 0.5 or float(np.abs(samples).max()) < 0.01:
        raise RuntimeError(f"Kokoro produced silent or empty audio for voice {voice}")
    sf.write(out_wav, samples, sr)
    return samples.size / sr


def silence(seconds: float, out_wav: Path) -> float:
    sf.write(out_wav, np.zeros(int(SR * seconds), dtype=np.float32), SR)
    return seconds


def ambient_bed(seconds: float, seed: int) -> np.ndarray:
    """Quiet synthesized pad so the reel never sits in dead silence."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(SR * seconds)) / SR
    roots = rng.choice([110.0, 123.47, 130.81, 146.83, 164.81], size=4)
    out = np.zeros_like(t)
    for i, f in enumerate(roots):
        seg = (t // 4.0).astype(int) % 4 == i
        for mult in (1, 1.5, 2, 2.5):
            out += seg * np.sin(2 * np.pi * f * mult * t) / 4
    env = np.minimum(1, np.minimum(t / 1.0, (seconds - t) / 1.0))
    return (out * env * 0.05).astype(np.float32)
