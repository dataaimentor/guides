"""Fast-paced (~1.4x-1.5x) open-source voiceover (edge-tts) and upbeat ambient mixer."""

from __future__ import annotations

import asyncio
import math
import os
import re
import struct
import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg

VOICE = os.environ.get("REEL_VOICE", "en-US-BrianNeural")
FALLBACK_VOICES = (VOICE, "en-US-AndrewNeural", "en-US-AvaNeural", "en-US-EmmaNeural")
# +35% gives a crisp, energetic ~1.35x-1.45x fast-paced explainer cadence
VOICE_RATE = os.environ.get("REEL_VOICE_RATE", "+35%")
SAMPLE_RATE = 44100


def ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def _normalize_tts_text(text: str) -> str:
    """Ensure handle names and acronyms are pronounced clearly by TTS."""
    return re.sub(r"@?dataaimentor", "Data A.I. Mentor", text, flags=re.IGNORECASE)


def probe_duration(audio_path: Path) -> float:
    """Measure audio duration in seconds using ffmpeg stderr output."""
    proc = subprocess.run(
        [ffmpeg_exe(), "-i", str(audio_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    for line in proc.stderr.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 0.0


async def _synthesize_edge_tts(text: str, out_mp3: Path) -> None:
    import edge_tts

    spoken = _normalize_tts_text(text)
    candidates = [VOICE, VOICE] + [v for v in FALLBACK_VOICES if v != VOICE]
    last_exc: Exception | None = None
    for voice in candidates:
        try:
            communicate = edge_tts.Communicate(spoken, voice=voice, rate=VOICE_RATE)
            await communicate.save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 400:
                return
        except Exception as exc:
            last_exc = exc
            await asyncio.sleep(0.4)
    raise RuntimeError(f"edge-tts failed across all fallback voices: {last_exc}")


def _write_silence_wav(out_wav: Path, duration_sec: float) -> None:
    n_samples = max(1, int(duration_sec * SAMPLE_RATE))
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"\x00\x00" * n_samples)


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
        chord_idx = int(t // 4.0) % len(chords)
        freqs = chords[chord_idx]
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


def build_audio_track(
    beats: list[dict],
    work_dir: Path,
    use_tts: bool = True,
    intro_sec: float = 1.5,
) -> tuple[Path, list[dict]]:
    """Synthesize beat voiceovers, pack tightly for ~1.4x pacing, and mix audio."""
    work_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = ffmpeg_exe()
    timings: list[dict] = []
    concat_inputs: list[Path] = []
    cursor = 0.0
    gap = 0.08  # tight 80ms gap between beats for fast, snappy pacing

    if intro_sec > 0:
        intro_wav = work_dir / "intro_silence.wav"
        _write_silence_wav(intro_wav, intro_sec)
        concat_inputs.append(intro_wav)
        cursor = intro_sec

    for idx, beat in enumerate(beats):
        narration = beat.get("narration", "").strip()
        raw_mp3 = work_dir / f"beat_{idx}.mp3"
        beat_wav = work_dir / f"beat_{idx}.wav"

        if use_tts and narration:
            asyncio.run(_synthesize_edge_tts(narration, raw_mp3))
            subprocess.run(
                [
                    ffmpeg, "-y", "-i", str(raw_mp3),
                    "-ar", str(SAMPLE_RATE), "-ac", "1",
                    str(beat_wav),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            dur = max(1.3, probe_duration(beat_wav))
        else:
            words = max(4, len(narration.split()))
            # Fast ~1.5x pacing estimate: ~3.6 words/sec
            dur = max(1.4, round(words / 3.6, 2))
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
        [
            ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-ar", str(SAMPLE_RATE), "-ac", "1", str(voice_master),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    total_duration = cursor + 0.25
    ambient_wav = work_dir / "ambient_bed.wav"
    generate_ambient_bed(total_duration, ambient_wav)

    master_wav = work_dir / "master_audio.wav"
    subprocess.run(
        [
            ffmpeg, "-y",
            "-i", str(voice_master),
            "-i", str(ambient_wav),
            "-filter_complex",
            "[0:a]volume=1.05[v];[1:a]volume=0.20[a];[v][a]amix=inputs=2:duration=longest:normalize=0[out]",
            "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", "1",
            str(master_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return master_wav, timings
