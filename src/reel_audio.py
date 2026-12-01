"""Edge TTS-only narration and audio mixing for Data AI Mentor Reels."""

from __future__ import annotations

import asyncio
import math
import os
import struct
import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg
import soundfile as sf

SAMPLE_RATE = 44100
EDGE_VOICES = tuple(v.strip() for v in os.environ.get(
    "REEL_EDGE_VOICES",
    "en-US-AriaNeural,en-US-GuyNeural,en-GB-SoniaNeural"
).split(",") if v.strip())


def ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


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
        wf.writeframes(b"\\x00\\x00" * n_samples)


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


def _synthesize_edge(text: str, out_wav: Path, voice: str) -> float:
    """Render one narration beat with the selected Microsoft Edge Neural voice."""
    import edge_tts

    spoken = _normalize_tts_text(text)
    mp3_path = out_wav.with_suffix(".edge.mp3")
    try:
        async def save_audio():
            await edge_tts.Communicate(
                spoken, voice=voice, rate="+3%", pitch="+0Hz", volume="+0%"
            ).save(str(mp3_path))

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
        return duration
    finally:
        mp3_path.unlink(missing_ok=True)


def _synthesize_reel_beats(beats: list[dict], work_dir: Path) -> list[float]:
    """Use one Edge Neural voice consistently across the entire Reel."""
    work_dir.mkdir(parents=True, exist_ok=True)
    errors = []
    for voice in EDGE_VOICES:
        staging = work_dir / f"edge_staging_{voice.replace('-', '_')}"
        staging.mkdir(parents=True, exist_ok=True)
        try:
            durations = []
            for idx, beat in enumerate(beats):
                path = staging / f"beat_{idx}.wav"
                duration = _synthesize_edge(beat.get("narration", ""), path, voice)
                durations.append(duration)
            for idx in range(len(beats)):
                (staging / f"beat_{idx}.wav").replace(work_dir / f"beat_{idx}.wav")
            print(f"Voice engine: Microsoft Edge TTS ({voice})", flush=True)
            return durations
        except Exception as exc:
            errors.append(f"{voice}: {type(exc).__name__}: {exc}")
        finally:
            for path in staging.glob("*"):
                path.unlink(missing_ok=True)
            try:
                staging.rmdir()
            except OSError:
                pass
    raise RuntimeError("All configured Edge TTS voices failed: " + " | ".join(errors))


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
