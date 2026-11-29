"""Deterministic Playwright + FFmpeg renderer for 1080x1920 Character Explainer Reels."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

import reel_audio

TEMPLATE = Path(__file__).resolve().parent / "reel_template.html"
FPS = int(os.environ.get("REEL_FPS", "24"))
WIDTH, HEIGHT = 1080, 1920


def _launch_browser(pw):
    args = ["--no-sandbox", "--disable-dev-shm-usage"]
    try:
        return pw.chromium.launch(headless=True, args=args)
    except Exception:
        return pw.chromium.launch(channel="msedge", headless=True, args=args)


def render_reel(
    spec: dict,
    out_dir: Path,
    use_tts: bool = True,
    fps: int = FPS,
) -> tuple[Path, Path, dict]:
    """Render character reel spec into out_dir/reel.mp4 + out_dir/reel_cover.jpg."""
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = out_dir / "_reel_audio"
    master_wav, timings = reel_audio.build_audio_track(
        spec["beats"], audio_dir, use_tts=use_tts, intro_sec=1.5
    )
    total_duration = timings[-1]["end"] + 0.25
    total_frames = max(1, round(total_duration * fps))

    video_only = out_dir / "_reel_video_only.mp4"
    final_mp4 = out_dir / "reel.mp4"
    cover_jpg = out_dir / "reel_cover.jpg"
    ffmpeg = reel_audio.ffmpeg_exe()

    ff_proc = subprocess.Popen(
        [
            ffmpeg, "-y",
            "-f", "image2pipe",
            "-vcodec", "mjpeg",
            "-framerate", str(fps),
            "-i", "-",
            "-c:v", "libx264",
            "-profile:v", "main",
            "-level", "4.1",
            "-pix_fmt", "yuv420p",
            "-preset", "fast",
            "-crf", "22",
            "-r", str(fps),
            str(video_only),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
            page.goto(TEMPLATE.as_uri(), wait_until="load")
            page.evaluate("([s, t]) => window.initReel(s, t)", [spec, timings])

            assert ff_proc.stdin is not None
            cover_frame = min(total_frames - 1, round(0.8 * fps))
            for frame in range(total_frames):
                t = frame / fps
                page.evaluate(f"window.renderAtTime({t:.4f})")
                jpg = page.screenshot(type="jpeg", quality=92)
                ff_proc.stdin.write(jpg)
                if frame == cover_frame:
                    cover_jpg.write_bytes(jpg)
            browser.close()
    finally:
        if ff_proc.stdin:
            ff_proc.stdin.close()
        stderr_out = ff_proc.stderr.read().decode(errors="replace") if ff_proc.stderr else ""
        ret = ff_proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg video encode failed ({ret}): {stderr_out[-600:]}")

    subprocess.run(
        [
            ffmpeg, "-y",
            "-i", str(video_only),
            "-i", str(master_wav),
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "44100",
            "-movflags", "+faststart",
            "-shortest",
            str(final_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    video_only.unlink(missing_ok=True)
    return final_mp4, cover_jpg, {"duration_sec": round(total_duration, 2), "frames": total_frames}
