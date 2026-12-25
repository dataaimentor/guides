"""Owner's cloned voice as the default (25 Dec 2026), existing voice as backup."""

from __future__ import annotations

import base64
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

from engine import render, tts, voice_clone

FAKE_CLI = '''
import argparse, json, sys
from pathlib import Path
import numpy as np, soundfile as sf
ap = argparse.ArgumentParser()
for a in ("--mode", "--ref", "--lines", "--out-dir", "--budget", "--max-wer"):
    ap.add_argument(a)
a = ap.parse_args()
if a.mode == "indicf5":
    sys.exit("You are trying to access a gated repo")  # like no Hugging Face access yet
out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
for i, _ in enumerate(json.loads(Path(a.lines).read_text())):
    t = np.arange(22050) / 22050
    sf.write(out / f"line_{i}.wav", (0.3 * np.sin(2 * np.pi * 220 * t)).astype("float32"), 22050)
'''


def _ref_b64(tmp: Path) -> str:
    p = tmp / "ref.wav"
    t = np.arange(8000) / 8000  # small: the real secret is ~44 KB, env strings max 128 KB
    sf.write(p, (0.2 * np.sin(2 * np.pi * 180 * t)).astype("float32"), 8000, subtype="PCM_16")
    return base64.b64encode(p.read_bytes()).decode()


class VoiceCloneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cli = self.tmp / "fake_cli.py"
        self.cli.write_text(FAKE_CLI)

    def test_off_without_secret_or_when_switched_off(self):
        with mock.patch.dict(os.environ, {"VOICE_REF_B64": ""}):
            self.assertFalse(voice_clone.enabled())
            self.assertIsNone(voice_clone.synth_scenes(["hello"], self.tmp))
        with mock.patch.dict(os.environ, {"VOICE_REF_B64": "abc", "VOICE_CLONE": "off"}):
            self.assertFalse(voice_clone.enabled())

    def test_indicf5_first_then_chatterbox_when_gated(self):
        env = {"VOICE_REF_B64": _ref_b64(self.tmp), "VOICE_CLONE": "on",
               "VOICE_INDICF5_PYTHON": sys.executable, "VOICE_CLONE_PYTHON": sys.executable,
               "VOICE_TEMPO": "1.1"}
        with mock.patch.dict(os.environ, env), mock.patch.object(voice_clone, "CLI", self.cli):
            out = voice_clone.synth_scenes(["one line", "two line"], self.tmp / "w")
        self.assertEqual(len(out), 2)
        a, sr = sf.read(out[0], dtype="float32")
        self.assertEqual(sr, tts.SR)
        self.assertLess(len(a) / sr, 0.95)  # 1 s line sped up by 1.1x

    def test_no_engine_installed_falls_back(self):
        env = {"VOICE_REF_B64": _ref_b64(self.tmp), "VOICE_INDICF5_PYTHON": "", "VOICE_CLONE_PYTHON": ""}
        with mock.patch.dict(os.environ, env):
            self.assertIsNone(voice_clone.synth_scenes(["x"], self.tmp / "w"))

    def test_bad_secret_falls_back(self):
        with mock.patch.dict(os.environ, {"VOICE_REF_B64": "not-base64-audio!!", "VOICE_CLONE_PYTHON": sys.executable}):
            self.assertIsNone(voice_clone.synth_scenes(["x"], self.tmp / "w"))

    def test_build_audio_uses_clone_and_keeps_kokoro_as_backup(self):
        scenes = [{"narration": "First scene."}, {"narration": "Second scene."}]
        fake = []
        for i in range(2):
            p = self.tmp / f"c{i}.wav"
            sf.write(p, np.full(tts.SR, 0.1, dtype="float32"), tts.SR)
            fake.append(p)
        with mock.patch.object(voice_clone, "synth_scenes", return_value=fake), \
                mock.patch.object(tts, "synth") as kokoro:
            _, timings, total, _ = render.build_audio(scenes, "am_michael", self.tmp / "a", seed=1)
        kokoro.assert_not_called()
        self.assertEqual(len(timings), 2)
        with mock.patch.object(voice_clone, "synth_scenes", return_value=None), \
                mock.patch.object(tts, "synth", side_effect=lambda t, v, w: tts.silence(1.0, w)) as kokoro:
            render.build_audio(scenes, "am_michael", self.tmp / "b", seed=1)
        self.assertEqual(kokoro.call_count, 2)

    def test_worker_wer(self):
        from engine.voice_clone_cli import wer
        self.assertEqual(wer("a b c d", "a b c d"), 0.0)
        self.assertEqual(wer("a b c d", "a x c d"), 0.25)


if __name__ == "__main__":
    unittest.main()
