"""Cloned-voice worker for guides reels, run in its own venv.

Kept free of guides imports on purpose: IndicF5 and Chatterbox pin torch
(and Chatterbox numpy<2), which would clash with the main env, so the
workflow installs them in separate venvs and engine/voice_clone.py calls
this script as a subprocess, once per reel for all scenes, so each model
loads only once.

  indicf5:    AI4Bharat IndicF5 (MIT; weights gated on Hugging Face, so it
              needs HF_TOKEN with access). It needs the reference clip's
              words, so Whisper writes them. IndicF5 was trained on Indian
              languages, so its English is checked: Whisper transcribes the
              result and a high word error rate fails this engine.
  chatterbox: Resemble AI Chatterbox (MIT), faster, conversational settings.

Input: --lines (JSON list of texts). Output: line_0.wav, line_1.wav, ... in
--out-dir, non-silent 16-bit mono. Exit 0, or non-zero with nothing usable.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path


def _sentences(text: str, limit: int = 200) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text) if p.strip()]
    out: list[str] = []
    for p in parts:
        while len(p) > limit:
            cut = p.rfind(",", 0, limit)
            cut = cut if cut > 40 else limit
            out.append(p[: cut + 1].strip())
            p = p[cut + 1:].strip()
        if p:
            out.append(p)
    return out


def _write(path: Path, samples, sr: int) -> None:
    import numpy as np
    import soundfile as sf
    a = np.asarray(samples, dtype="float32").reshape(-1)
    if a.size == 0 or float(np.abs(a).max()) < 1e-3:
        raise RuntimeError("clone produced silence")
    sf.write(str(path), a, sr, subtype="PCM_16")


def _transcribe(path: Path) -> str:
    from faster_whisper import WhisperModel
    m = WhisperModel("small.en", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(str(path), beam_size=1, vad_filter=True)
    return " ".join(s.text.strip() for s in segs).strip()


def wer(ref: str, hyp: str) -> float:
    r = re.findall(r"[a-z0-9']+", ref.lower())
    h = re.findall(r"[a-z0-9']+", hyp.lower())
    if not r:
        return 1.0
    d = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hw in enumerate(h, 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (rw != hw))
            prev, d[j] = d[j], cur
    return d[len(h)] / len(r)


# Mood -> Chatterbox expressiveness (0.5 is neutral), same as engine/expressive.py.
EXAGGERATION = {"excited": 0.7, "surprised": 0.65, "curious": 0.5, "serious": 0.38, "calm": 0.3}


def indicf5(lines: list[str], ref: Path, out_dir: Path, budget: float, max_wer: float,
            moods: list | None = None, ref_dir: Path | None = None) -> None:
    import numpy as np
    from transformers import AutoModel
    started = time.monotonic()
    ref_text = _transcribe(ref)
    if len(ref_text.split()) < 5:
        raise RuntimeError("could not transcribe the reference clip")
    refs = {None: (ref, ref_text)}

    def _ref_for(mood):
        # his clip for this mood when recorded (IndicF5 copies the clip's mood)
        if mood not in refs:
            clip = ref_dir / f"ref_{mood}.wav" if ref_dir and mood else None
            words = _transcribe(clip) if clip and clip.exists() else ""
            refs[mood] = (clip, words) if len(words.split()) >= 5 else refs[None]
        return refs[mood]

    model = AutoModel.from_pretrained("ai4bharat/IndicF5", trust_remote_code=True, low_cpu_mem_usage=False)  # build on CPU, not the "meta" device
    for k, text in enumerate(lines):
        pieces = []
        clip, words = _ref_for((moods or [None] * len(lines))[k])
        for sent in _sentences(text):
            if time.monotonic() - started > budget:
                raise TimeoutError(f"indicf5 over {budget:.0f}s budget at line {k}")
            a = np.asarray(model(sent, ref_audio_path=str(clip), ref_text=words))
            if a.dtype == np.int16:
                a = a.astype("float32") / 32768.0
            pieces += [a.astype("float32").reshape(-1), np.zeros(int(24000 * 0.08), dtype="float32")]
        out = out_dir / f"line_{k}.wav"
        _write(out, np.concatenate(pieces), 24000)
        score = wer(text, _transcribe(out))
        print(f"indicf5 line {k} word error rate {score:.2f}", flush=True)
        if score > max_wer:
            raise RuntimeError(f"indicf5 English unclear on line {k} (word error rate {score:.2f} > {max_wer})")


def chatterbox(lines: list[str], ref: Path, out_dir: Path, budget: float, moods: list | None = None) -> None:
    import numpy as np
    import torch
    from chatterbox.tts import ChatterboxTTS
    torch.set_num_threads(max(1, torch.get_num_threads()))
    started = time.monotonic()
    model = ChatterboxTTS.from_pretrained(device="cpu")
    model.prepare_conditionals(str(ref), exaggeration=0.4)
    gap = np.zeros(int(model.sr * 0.08), dtype="float32")
    for k, text in enumerate(lines):
        pieces = []
        for sent in _sentences(text, limit=260):
            if time.monotonic() - started > budget:
                raise TimeoutError(f"chatterbox over {budget:.0f}s budget at line {k}")
            ex = EXAGGERATION.get((moods or [None] * len(lines))[k] or "", 0.4)
            wav = model.generate(sent, exaggeration=ex, cfg_weight=0.3, temperature=0.7)
            pieces += [wav.squeeze(0).cpu().numpy().astype("float32"), gap]
        _write(out_dir / f"line_{k}.wav", np.concatenate(pieces), model.sr)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["indicf5", "chatterbox"], required=True)
    ap.add_argument("--ref", type=Path, required=True)
    ap.add_argument("--lines", type=Path, required=True, help="JSON list of texts")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--budget", type=float, default=600.0)
    ap.add_argument("--max-wer", type=float, default=0.25)
    ap.add_argument("--moods", type=Path, help="JSON list of one mood per line")
    ap.add_argument("--ref-dir", type=Path, help="folder of ref_<mood>.wav clips (indicf5)")
    a = ap.parse_args(argv)
    lines = json.loads(a.lines.read_text(encoding="utf-8"))
    moods = json.loads(a.moods.read_text(encoding="utf-8")) if a.moods else None
    a.out_dir.mkdir(parents=True, exist_ok=True)
    if a.mode == "indicf5":
        indicf5(lines, a.ref, a.out_dir, a.budget, a.max_wer, moods, a.ref_dir)
    else:
        chatterbox(lines, a.ref, a.out_dir, a.budget, moods)
    return 0


if __name__ == "__main__":
    sys.exit(main())
