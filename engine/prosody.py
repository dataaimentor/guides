"""Flat-voice check (25 Dec 2026): owner's rule, never robotic.

Same check as the content platform. Measures how much the pitch moves across a narration: the spread (standard
deviation, in semitones) of the voice's pitch over voiced frames. People
explaining something move about 2 to 4 semitones; a flat, robotic read sits
under 1. Numpy only (plain autocorrelation), so it runs anywhere.
"""
from __future__ import annotations

import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 16000
MIN_SEMITONES = 1.0


def _load(path: Path, ffmpeg: str = "ffmpeg") -> np.ndarray:
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        r = subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(path), "-ac", "1",
                            "-ar", str(SR), "-sample_fmt", "s16", str(wav)],
                           capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-200:])
        with wave.open(str(wav)) as w:
            return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768


def pitch_track(x: np.ndarray, sr: int = SR) -> np.ndarray:
    frame, hop = int(0.04 * sr), int(0.02 * sr)
    lo, hi = int(sr / 400), int(sr / 70)          # 70-400 Hz
    if x.size < frame:
        return np.array([])
    gate = 0.25 * float(np.sqrt(np.mean(x ** 2)) or 0)
    f0 = []
    for a in range(0, x.size - frame, hop):
        seg = x[a:a + frame] - x[a:a + frame].mean()
        if np.sqrt(np.mean(seg ** 2)) < gate or not gate:
            continue
        ac = np.correlate(seg, seg, "full")[frame - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.45:
            f0.append(sr / lag)
    return np.asarray(f0)


def pitch_spread(path: Path, ffmpeg: str = "ffmpeg") -> float | None:
    """Semitone spread of the voice, or None when it can't be measured."""
    try:
        f0 = pitch_track(_load(Path(path), ffmpeg))
    except Exception:  # noqa: BLE001 - unmeasurable audio is not called flat
        return None
    if f0.size < 25:
        return None
    st = 12 * np.log2(f0 / np.median(f0))
    st = st[np.abs(st) < 12]                      # drop octave errors
    return round(float(np.std(st)), 2) if st.size >= 25 else None


def is_monotone(path: Path, ffmpeg: str = "ffmpeg", minimum: float = MIN_SEMITONES) -> bool:
    s = pitch_spread(path, ffmpeg)
    return s is not None and s < minimum
