"""Fail-fast validation for every artifact before any release can be created."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(f"Artifact validation failed: {message}")


def validate_outputs(out_dir: Path = OUT, root: Path = ROOT) -> dict:
    from PIL import Image
    import imageio_ffmpeg

    post_path = out_dir / "post.json"
    caption_path = out_dir / "caption.txt"
    reel_path = out_dir / "reel.mp4"
    spec_path = out_dir / "spec.json"
    reel_spec_path = out_dir / "reel_spec.json"

    for path in (post_path, caption_path, reel_path, spec_path, reel_spec_path):
        require(path.is_file() and path.stat().st_size > 0, f"missing or empty {path.name}")

    post = json.loads(post_path.read_text(encoding="utf-8"))
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    reel_spec = json.loads(reel_spec_path.read_text(encoding="utf-8"))
    caption = caption_path.read_text(encoding="utf-8").strip()

    require(isinstance(post.get("tag"), str) and post["tag"].startswith("guide-"),
            "post.json has an invalid release tag")
    require(post.get("slug") == spec.get("slug"), "post/spec slug mismatch")
    require(post.get("title") == spec.get("title"), "post/spec title mismatch")
    require(0 < len(caption) <= 2200, "caption is empty or exceeds Instagram's 2,200-character limit")

    pdf_path = root / post.get("pdf", "")
    require(pdf_path.is_file() and pdf_path.stat().st_size > 10_000, "PDF is missing or suspiciously small")
    pdf = pdf_path.read_bytes()
    require(pdf.startswith(b"%PDF-") and b"%%EOF" in pdf[-2048:], "PDF signature or EOF marker is invalid")
    page_markers = re.findall(rb"/Type\s*/Page\b", pdf)
    require(len(page_markers) == 20, f"PDF has {len(page_markers)} page objects; expected 20")

    pages = sorted((out_dir / "pages").glob("page-*.jpg"))
    require(len(pages) == 20, f"found {len(pages)} rendered JPEG pages; expected 20")
    for page in pages:
        with Image.open(page) as image:
            image.verify()
        with Image.open(page) as image:
            require(image.format == "JPEG" and image.size == (1080, 1350),
                    f"{page.name} has invalid format or dimensions")

    beats = reel_spec.get("beats")
    require(isinstance(beats, list) and len(beats) == 5, "reel storyboard must contain exactly five scenes")
    require(reel_path.stat().st_size > 50_000, "reel MP4 is suspiciously small")

    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-v", "error",
        "-i", str(reel_path), "-f", "null", "-",
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=240)
    require(result.returncode == 0,
            f"FFmpeg could not decode the complete reel: {(result.stderr or result.stdout)[-1200:]}")
    # Probe stream types separately; a successful decode alone does not prove
    # that the deliverable contains both the expected video and voiceover.
    probe = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(reel_path)],
        capture_output=True, text=True, timeout=30,
    )
    probe_text = (probe.stderr or "") + (probe.stdout or "")
    require(re.search(r"Stream #.*Video:", probe_text) is not None, "reel has no video stream")
    require(re.search(r"Stream #.*Audio:", probe_text) is not None, "reel has no audio/voiceover stream")

    report = {
        "tag": post["tag"],
        "pdf_bytes": pdf_path.stat().st_size,
        "pages": len(pages),
        "reel_bytes": reel_path.stat().st_size,
        "caption_characters": len(caption),
        "reel_scenes": len(beats),
        "video_audio_decode": "passed",
    }
    print("OUTPUT VALIDATION PASSED")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    try:
        validate_outputs()
    except Exception as exc:
        print(f"OUTPUT VALIDATION FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
