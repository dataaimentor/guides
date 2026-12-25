"""The owner's cloned voice for guides reels (25 Dec 2026, his ask: make it
the default and keep the existing voice as backup).

Order: IndicF5 (his pick, most accurate to him), then Chatterbox, then the
existing Kokoro -> Piper chain in engine/tts.py. The clone runs only when
the VOICE_REF_B64 secret holds his reference clip and VOICE_CLONE is not
"off"; each engine runs only when its venv is installed (the workflow sets
VOICE_INDICF5_PYTHON / VOICE_CLONE_PYTHON). Any failure (gated model without
Hugging Face access, timeout, unclear English, silence) falls through to the
next engine, so a reel never waits on the clone. The clip never goes in the
repo: it comes from the secret and is written to the work folder only.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).with_name("voice_clone_cli.py")
CLEAN_FILTER = "highpass=f=70,lowpass=f=9000,afftdn=nf=-25,loudnorm=I=-18:TP=-2:LRA=11"
SR = 24000


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def enabled() -> bool:
    return bool(os.environ.get("VOICE_REF_B64", "").strip()) and \
        os.environ.get("VOICE_CLONE", "on").strip().lower() not in ("off", "0", "false", "no")


def engines() -> list[str]:
    # Owner, 25 Dec 2026: "Only indus is good. Then kokoro." Chatterbox only when named.
    raw = os.environ.get("VOICE_ENGINES", "indicf5")
    return [e.strip() for e in raw.split(",") if e.strip() in ("indicf5", "chatterbox")]


def python_for(engine: str) -> str | None:
    var = "VOICE_INDICF5_PYTHON" if engine == "indicf5" else "VOICE_CLONE_PYTHON"
    p = os.environ.get(var, "").strip()
    return p if p and Path(p).exists() else None


def prepare_reference(work: Path) -> Path:
    """Decode the secret, clean and level it, 24 kHz mono, 15 s at most."""
    work.mkdir(parents=True, exist_ok=True)
    raw = work / "voice_ref.bin"
    raw.write_bytes(base64.b64decode(os.environ["VOICE_REF_B64"].strip()))
    ref = work / "voice_ref.wav"
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(raw), "-t", "15", "-af", CLEAN_FILTER,
                    "-ar", str(SR), "-ac", "1", str(ref)], check=True)
    raw.unlink(missing_ok=True)
    return ref


MOODS = ("excited", "curious", "calm", "surprised", "serious")


def prepare_mood_refs(work: Path) -> Path | None:
    """His optional per-mood clips (VOICE_REF_EXCITED_B64, ..._CURIOUS_, ...)
    cleaned to work/refs/ref_<mood>.wav; None when he has recorded none."""
    folder = work / "refs"
    found = 0
    for mood in MOODS:
        b64 = os.environ.get(f"VOICE_REF_{mood.upper()}_B64", "").strip()
        if not b64:
            continue
        try:
            folder.mkdir(parents=True, exist_ok=True)
            raw = folder / f"{mood}.bin"
            raw.write_bytes(base64.b64decode(b64))
            subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(raw), "-t", "15", "-af", CLEAN_FILTER,
                            "-ar", str(SR), "-ac", "1", str(folder / f"ref_{mood}.wav")], check=True)
            raw.unlink(missing_ok=True)
            found += 1
        except Exception as exc:  # noqa: BLE001 - that mood uses the main clip
            print(f"[voice] {mood} clip unusable ({type(exc).__name__}); main clip for that mood", flush=True)
    return folder if found else None


def _flat(wavs: list[Path], work: Path) -> bool:
    """True when the clone's voice is monotone across the reel (owner: never robotic)."""
    try:
        import numpy as np
        import soundfile as sf
        from .prosody import pitch_spread
        joined = work / "flat_check.wav"
        sf.write(joined, np.concatenate([sf.read(p, dtype="float32")[0] for p in wavs]), SR)
        spread = pitch_spread(joined, _ffmpeg())
        joined.unlink(missing_ok=True)
        return spread is not None and spread < float(os.environ.get("VOICE_MIN_PITCH_SEMITONES", "1.0") or 1.0)
    except Exception:  # noqa: BLE001 - an unmeasurable voice is not rejected
        return False


def _finish(src: Path, dst: Path, tempo: float) -> None:
    """24 kHz mono, sped up a little with pitch kept (owner: Kokoro's pace)."""
    af = f"atempo={tempo}" if abs(tempo - 1.0) > 1e-3 else "anull"
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(src), "-af", af,
                    "-ar", str(SR), "-ac", "1", "-c:a", "pcm_f32le", str(dst)], check=True)


def synth_scenes(texts: list[str], work: Path, moods: list | None = None) -> list[Path] | None:
    """One WAV per scene in his voice, or None so the caller uses Kokoro/Piper."""
    if not enabled() or not texts:
        return None
    try:
        ref = prepare_reference(work / "clone")
    except Exception as exc:  # noqa: BLE001
        print(f"[voice] reference clip unusable ({type(exc).__name__}: {str(exc)[:120]}); Kokoro speaks", flush=True)
        return None
    lines = work / "clone" / "lines.json"
    lines.write_text(json.dumps(texts), encoding="utf-8")
    extra: list[str] = []
    if moods:
        # One mood per line: Chatterbox expressiveness follows it, IndicF5 uses
        # his clip for that mood when he has recorded one (VOICE_REF_<MOOD>_B64).
        mood_file = work / "clone" / "moods.json"
        mood_file.write_text(json.dumps(moods), encoding="utf-8")
        extra = ["--moods", str(mood_file)]
        refs = prepare_mood_refs(work / "clone")
        if refs is not None:
            extra += ["--ref-dir", str(refs)]
    budget = float(os.environ.get("VOICE_CLONE_BUDGET_SECONDS", "600"))
    tempo = float(os.environ.get("VOICE_TEMPO", "1.1"))
    for engine in engines():
        py = python_for(engine)
        if not py:
            print(f"[voice] {engine} not installed; next voice", flush=True)
            continue
        out_dir = work / "clone" / engine
        shutil.rmtree(out_dir, ignore_errors=True)
        cmd = [py, str(CLI), "--mode", engine, "--ref", str(ref), "--lines", str(lines),
               "--out-dir", str(out_dir), "--budget", str(budget), *extra]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=budget + 300)
        except subprocess.TimeoutExpired:
            print(f"[voice] {engine} timed out; next voice", flush=True)
            continue
        made = [out_dir / f"line_{i}.wav" for i in range(len(texts))]
        if r.returncode != 0 or not all(p.exists() and p.stat().st_size > 2000 for p in made):
            tail = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
            print(f"[voice] {engine} failed: {' | '.join(tail)[:300]}; next voice", flush=True)
            continue
        final = []
        for i, p in enumerate(made):
            dst = work / f"clone_scene_{i}.wav"
            _finish(p, dst, tempo)
            final.append(dst)
        if _flat(final, work / "clone"):
            print(f"[voice] {engine} came out flat (monotone); next voice", flush=True)
            continue
        print(f"[voice] owner's cloned voice by {engine}", flush=True)
        return final
    return None


if __name__ == "__main__":  # quick manual check: python -m engine.voice_clone "text one" "text two"
    print(synth_scenes(sys.argv[1:], Path("out/voice_check")))
