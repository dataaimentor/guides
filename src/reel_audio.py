"""Kokoro-primary voiceover with Microsoft Edge TTS emergency fallback.

Kokoro runs locally and is the default. If model loading or any beat synthesis
fails, the entire Reel switches to Edge TTS so narration never mixes voices.
Edge is a network-dependent emergency fallback, not the primary path.
"""
from __future__ import annotations

import asyncio
import math
import os
import struct
import subprocess
import urllib.request
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import soundfile as sf

SAMPLE_RATE = 44100
KOKORO_SAMPLE_RATE = 24000
MODEL_DIR = Path(os.environ.get(
    "KOKORO_CACHE_DIR", str(Path.home() / ".cache" / "dataaimentor" / "kokoro")
))
MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.1/kokoro-v1.0.onnx"
)
VOICES_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.1/voices-v1.0.bin"
)
VOICE = os.environ.get("REEL_VOICE", "am_michael")
FALLBACK_VOICES = tuple(
    v.strip() for v in os.environ.get(
        "REEL_VOICE_FALLBACKS", "am_adam,af_bella,af_heart"
    ).split(",") if v.strip()
)
VOICE_SPEED = min(1.25, max(0.85, float(os.environ.get("REEL_VOICE_SPEED", "1.08"))))
EDGE_VOICES = tuple(v.strip() for v in os.environ.get(
    "REEL_EDGE_VOICES", "en-US-GuyNeural,en-GB-RyanNeural"
).split(",") if v.strip())


def ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def _download_once(url: str, target: Path, minimum_bytes: int) -> Path:
    """Download an immutable model asset atomically; keep a valid cache on disk."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.stat().st_size >= minimum_bytes:
        return target
    partial = target.with_suffix(target.suffix + ".part")
    partial.unlink(missing_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "dataaimentor-guides/3.0"})
    try:
        with urllib.request.urlopen(request, timeout=300) as response, partial.open("wb") as out:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        if not partial.exists() or partial.stat().st_size < minimum_bytes:
            raise RuntimeError(f"Downloaded model asset is incomplete: {target.name}")
        partial.replace(target)
    except Exception:
        partial.unlink(missing_ok=True)
        raise
    return target


def load_kokoro():
    """Load Kokoro once per reel; model files are cached between GitHub Actions runs."""
    from kokoro_onnx import Kokoro

    model_path = _download_once(MODEL_URL, MODEL_DIR / "kokoro-v1.0.onnx", 50_000_000)
    voices_path = _download_once(VOICES_URL, MODEL_DIR / "voices-v1.0.bin", 100_000)
    return Kokoro(str(model_path), str(voices_path))


def _normalize_tts_text(text: str) -> str:
    import re
    spoken = re.sub(r"@?dataaimentor", "Data A.I. Mentor", text, flags=re.IGNORECASE)
    spoken = spoken.replace("Pydantic", "Pie-dantic")
    spoken = spoken.replace("API", "A P I").replace("SQL", "S Q L")
    return spoken.strip()


def _write_silence_wav(out_wav: Path, duration_sec: float) -> None:
    n_samples = max(1, int(duration_sec * SAMPLE_RATE))
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"\x00\x00" * n_samples)


def probe_duration(audio_path: Path) -> float:
    proc = subprocess.run(
        [ffmpeg_exe(), "-i", str(audio_path)],
        capture_output=True, text=True, check=False,
    )
    for line in proc.stderr.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


def generate_ambient_bed(duration_sec: float, out_wav: Path) -> Path:
    """Generate a subtle, modern, upbeat ambient chord pulse."""
    total_samples = max(1, int(duration_sec * SAMPLE_RATE))
    chords = [
        (146.83, 220.00, 261.63, 329.63),
        (164.81, 246.94, 293.66, 392.00),
        (130.81, 196.00, 246.94, 329.63),
        (146.83, 220.00, 293.66, 349.23),
    ]
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    fade_samples = int(0.4 * SAMPLE_RATE)
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        freqs = chords[int(t // 4.0) % len(chords)]
        chord_pos = t % 4.0
        chord_env = min(1.0, chord_pos / 0.25, (4.0 - chord_pos) / 0.25)
        lfo = 0.78 + 0.22 * math.sin(2 * math.pi * 0.45 * t)
        pad = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
        env = 1.0
        if i < fade_samples:
            env = i / fade_samples
        elif i > total_samples - fade_samples:
            env = max(0.0, (total_samples - i) / fade_samples)
        sample = max(-1.0, min(1.0, pad * lfo * chord_env * 0.14 * env))
        frames.extend(struct.pack("<h", int(sample * 32767)))
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))
    return out_wav


def _synthesize_kokoro(tts, text: str, out_wav: Path) -> float:
    """Synthesize with a stable voice and retry alternate bundled voices on failure."""
    spoken = _normalize_tts_text(text)
    errors = []
    for voice in (VOICE, *[v for v in FALLBACK_VOICES if v != VOICE]):
        try:
            audio, sample_rate = tts.create(
                spoken, voice=voice, speed=VOICE_SPEED, lang="en-us",
                sentence_pause=0.28, clause_pause=0.12,
            )
            audio = np.asarray(audio, dtype=np.float32).reshape(-1)
            if audio.size < 1000 or not np.isfinite(audio).all():
                raise RuntimeError("Kokoro returned empty or invalid audio")
            sf.write(out_wav, audio, int(sample_rate), subtype="PCM_16")
            return max(0.1, len(audio) / float(sample_rate))
        except Exception as exc:
            errors.append(f"{voice}: {type(exc).__name__}: {exc}")
    raise RuntimeError("Kokoro failed for all configured voices: " + " | ".join(errors))


def _synthesize_edge(text: str, out_wav: Path) -> float:
    """Emergency cloud TTS fallback; try US English first, then UK English."""
    import edge_tts

    spoken = _normalize_tts_text(text)
    errors = []
    for voice in EDGE_VOICES:
        mp3_path = out_wav.with_suffix(".edge.mp3")
        try:
            async def save_audio():
                await edge_tts.Communicate(spoken, voice=voice).save(str(mp3_path))

            asyncio.run(save_audio())
            if not mp3_path.exists() or mp3_path.stat().st_size < 1024:
                raise RuntimeError("Edge TTS returned an empty audio file")
            subprocess.run(
                [ffmpeg_exe(), "-y", "-i", str(mp3_path), "-ar", str(SAMPLE_RATE),
                 "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            duration = float(sf.info(out_wav).duration)
            if duration < 1.0:
                raise RuntimeError(f"Edge TTS audio is unexpectedly short ({duration:.2f}s)")
            print(f"Emergency voice fallback: Edge TTS ({voice})")
            return duration
        except Exception as exc:
            errors.append(f"{voice}: {type(exc).__name__}: {exc}")
        finally:
            mp3_path.unlink(missing_ok=True)
    raise RuntimeError("Kokoro failed and Edge TTS fallback also failed: " + " | ".join(errors))


def _synthesize_reel_beats(beats: list[dict], work_dir: Path) -> list[float]:
    """Use Kokoro for every beat, or switch the complete Reel to Edge on any failure."""
    staging = work_dir / "kokoro_staging"
    staging.mkdir(parents=True, exist_ok=True)
    try:
        tts = load_kokoro()
        durations = []
        for idx, beat in enumerate(beats):
            path = staging / f"beat_{idx}.wav"
            duration = _synthesize_kokoro(tts, beat.get("narration", ""), path)
            if duration < 1.0:
                raise RuntimeError(f"Kokoro voiceover beat {idx} is unexpectedly short ({duration:.2f}s)")
            durations.append(duration)
        for idx in range(len(beats)):
            (staging / f"beat_{idx}.wav").replace(work_dir / f"beat_{idx}.wav")
        print("Voice engine: local Kokoro-ONNX")
        return durations
    except Exception as kokoro_error:
        print(
            f"Kokoro unavailable ({type(kokoro_error).__name__}: {kokoro_error}); "
            "switching the complete Reel to Edge TTS emergency fallback.",
            flush=True,
        )
        for path in staging.glob("*.wav"):
            path.unlink(missing_ok=True)
        durations = []
        for idx, beat in enumerate(beats):
            durations.append(_synthesize_edge(
                beat.get("narration", ""), work_dir / f"beat_{idx}.wav"
            ))
        return durations
    finally:
        try:
            staging.rmdir()
        except OSError:
            pass


def build_audio_track(
    beats: list[dict],
    work_dir: Path,
    use_tts: bool = True,
    intro_sec: float = 1.5,
) -> tuple[Path, list[dict]]:
    """Synthesize conversational beat narration and mix it with a quiet ambient bed."""
    work_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = ffmpeg_exe()
    timings: list[dict] = []
    concat_inputs: list[Path] = []
    cursor = 0.0
    gap = 0.18
    spoken_durations = _synthesize_reel_beats(beats, work_dir) if use_tts else []

    if intro_sec > 0:
        intro_wav = work_dir / "intro_silence.wav"
        _write_silence_wav(intro_wav, intro_sec)
        concat_inputs.append(intro_wav)
        cursor = intro_sec

    for idx, beat in enumerate(beats):
        narration = beat.get("narration", "").strip()
        beat_wav = work_dir / f"beat_{idx}.wav"
        if use_tts and narration:
            dur = spoken_durations[idx]
        else:
            words = max(4, len(narration.split()))
            dur = max(1.4, round(words / 2.8, 2))
            _write_silence_wav(beat_wav, dur)

        start = round(cursor, 3)
        end = round(cursor + dur + gap, 3)
        timings.append({"index": idx, "start": start, "end": end, "duration": round(end - start, 3)})
        concat_inputs.append(beat_wav)
        gap_wav = work_dir / f"gap_{idx}.wav"
        _write_silence_wav(gap_wav, gap)
        concat_inputs.append(gap_wav)
        cursor = end

    concat_list = work_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in concat_inputs),
        encoding="utf-8",
    )
    voice_master = work_dir / "voice_master.wav"
    subprocess.run(
        [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
         "-ar", str(SAMPLE_RATE), "-ac", "1", str(voice_master)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    total_duration = cursor + 0.25
    ambient_wav = generate_ambient_bed(total_duration, work_dir / "ambient_bed.wav")
    master_wav = work_dir / "master_audio.wav"
    subprocess.run(
        [ffmpeg, "-y", "-i", str(voice_master), "-i", str(ambient_wav),
         "-filter_complex",
         "[0:a]volume=1.05[v];[1:a]volume=0.13[a];[v][a]amix=inputs=2:duration=longest:normalize=0[out]",
         "-map", "[out]", "-ar", str(SAMPLE_RATE), "-ac", "1", str(master_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return master_wav, timings
