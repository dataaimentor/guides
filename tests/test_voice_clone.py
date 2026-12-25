"""Owner's cloned voice as the default (25 Dec 2026), existing voice as backup."""

from __future__ import annotations

import base64
import json
import shutil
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
for a in ("--mode", "--ref", "--lines", "--out-dir", "--budget", "--max-wer", "--moods", "--ref-dir"):
    ap.add_argument(a)
a = ap.parse_args()
if a.moods:
    Path(a.out_dir).mkdir(parents=True, exist_ok=True)
    (Path(a.out_dir) / "moods_seen.json").write_text(Path(a.moods).read_text())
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

    def test_default_is_indicf5_then_kokoro(self):
        """Owner, 25 Dec 2026: "Only indus is good. Then kokoro." for all repos."""
        env = {"VOICE_REF_B64": _ref_b64(self.tmp), "VOICE_CLONE": "on",
               "VOICE_INDICF5_PYTHON": sys.executable, "VOICE_CLONE_PYTHON": sys.executable}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("VOICE_ENGINES", None)
            self.assertEqual(voice_clone.engines(), ["indicf5"])
            with mock.patch.object(voice_clone, "CLI", self.cli):  # fake IndicF5 is gated
                self.assertIsNone(voice_clone.synth_scenes(["one line"], self.tmp / "d"))  # Kokoro speaks

    def test_indicf5_first_then_chatterbox_when_gated(self):
        env = {"VOICE_REF_B64": _ref_b64(self.tmp), "VOICE_CLONE": "on",
               "VOICE_ENGINES": "indicf5,chatterbox",  # Chatterbox only when named (25 Dec)
               "VOICE_INDICF5_PYTHON": sys.executable, "VOICE_CLONE_PYTHON": sys.executable,
               "VOICE_TEMPO": "1.1",
               # the fake writes a pure tone, which the flat-voice check rightly
               # rejects; this test is about engine order only
               "VOICE_MIN_PITCH_SEMITONES": "0"}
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
                mock.patch.object(tts, "synth", side_effect=lambda t, v, w, **kw: tts.silence(1.0, w)) as kokoro:
            render.build_audio(scenes, "am_michael", self.tmp / "b", seed=1)
        self.assertEqual(kokoro.call_count, 2)

    def test_worker_wer(self):
        from engine.voice_clone_cli import wer
        self.assertEqual(wer("a b c d", "a b c d"), 0.0)
        self.assertEqual(wer("a b c d", "a x c d"), 0.25)


if __name__ == "__main__":
    unittest.main()


class ExpressiveAudioTests(unittest.TestCase):
    """Owner's audio rules (25 Dec 2026): a mood and uneven pause per line,
    never robotic, self-made sound cues under the voice."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_moods_and_uneven_pauses(self):
        from engine import expressive
        scenes = [{"type": "hook", "narration": "Why does this query take forty seconds?"},
                  {"type": "title", "narration": "Here is the table."},
                  {"type": "stat", "narration": "It scans 9 million rows."},
                  {"type": "code", "narration": "Use an index on the date."},
                  {"type": "recap", "narration": "Comment INDEX for the guide."}]
        plan = expressive.plan(scenes)
        self.assertEqual([p["emotion"] for p in plan], ["curious", "calm", "surprised", "calm", "excited"])
        self.assertGreaterEqual(len({p["pause"] for p in plan}), 4)
        scenes[1]["emotion"] = "serious"
        self.assertEqual(expressive.plan(scenes)[1]["emotion"], "serious")

    def test_clone_gets_moods_and_flat_voice_falls_back(self):
        cli = self.tmp / "fake_cli.py"; cli.write_text(FAKE_CLI)
        env = {"VOICE_REF_B64": _ref_b64(self.tmp), "VOICE_CLONE": "on", "VOICE_ENGINES": "chatterbox",
               "VOICE_CLONE_PYTHON": sys.executable, "VOICE_TEMPO": "1.0"}
        with mock.patch.dict(os.environ, {**env, "VOICE_MIN_PITCH_SEMITONES": "0"}), \
                mock.patch.object(voice_clone, "CLI", cli):
            out = voice_clone.synth_scenes(["a line here", "b"], self.tmp / "w", moods=["excited", "calm"])
        self.assertEqual(len(out), 2)
        seen = json.loads((self.tmp / "w" / "clone" / "chatterbox" / "moods_seen.json").read_text())
        self.assertEqual(seen, ["excited", "calm"])
        with mock.patch.dict(os.environ, env), mock.patch.object(voice_clone, "CLI", cli):
            self.assertIsNone(voice_clone.synth_scenes(["a long enough line", "another line"], self.tmp / "x",
                                                       moods=["excited", "calm"]))  # pure tone = flat

    def test_worker_expressiveness_matches(self):
        from engine import expressive
        from engine.voice_clone_cli import EXAGGERATION
        self.assertEqual(EXAGGERATION, expressive.EXAGGERATION)

    def test_sound_library_is_self_made_and_cues_sit_under_the_voice(self):
        from engine import sfx
        lib = sfx.library()
        self.assertTrue({"faaah", "bruh", "boom", "whoosh", "pop", "correct"} <= set(lib))
        self.assertTrue(all(e["licence"] == "self-made" for e in lib.values()))
        moods = [{"emotion": "curious"}, {"emotion": "calm"}, {"emotion": "surprised"}, {"emotion": "calm"}]
        timings = [{"speech": [i * 3.0 + 0.35, i * 3.0 + 2.5]} for i in range(4)]
        cues = sfx.cues(moods, timings, [""] * 4)
        names = [c[1] for c in cues]
        self.assertEqual(names.count("whoosh"), 3)
        self.assertEqual(names.count("boom"), 1)
        self.assertIn("correct", names)
        self.assertTrue(all(c[2] <= -16 for c in cues))
        track = np.zeros(tts.SR * 13, dtype=np.float32)
        mixed = sfx.mix(track, tts.SR, cues)
        self.assertGreater(float(np.abs(mixed).max()), 0.05)
        self.assertLess(float(np.abs(mixed).max()), 0.4)

    def test_flat_check(self):
        from engine import prosody
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg")
        sr = 16000; t = np.arange(sr * 3) / sr
        for name, f0 in (("flat", np.full(t.size, 140.0)), ("lively", 150 * 2 ** (3 * np.sin(2 * np.pi * .7 * t) / 12))):
            ph = 2 * np.pi * np.cumsum(f0) / sr
            sf.write(self.tmp / f"{name}.wav", (0.3 * sum(np.sin(k * ph) / k for k in range(1, 6))).astype("float32"), sr)
        self.assertTrue(prosody.is_monotone(self.tmp / "flat.wav"))
        self.assertFalse(prosody.is_monotone(self.tmp / "lively.wav"))

    def test_build_audio_uses_mood_pace_pauses_and_cues(self):
        scenes = [{"type": "hook", "narration": "Why is it slow?"}, {"type": "stat", "narration": "It took 40 seconds."},
                  {"type": "code", "narration": "Use an index."}]
        speeds = []

        def kokoro(t, v, w, speed=1.02):
            speeds.append(speed); return tts.silence(1.0, w)
        with mock.patch.object(voice_clone, "synth_scenes", return_value=None), \
                mock.patch.object(tts, "synth", side_effect=kokoro):
            _, timings, _, _ = render.build_audio(scenes, "am_michael", self.tmp / "a", seed=1)
        self.assertEqual([t["emotion"] for t in timings], ["curious", "surprised", "calm"])
        self.assertEqual(len(set(speeds)), 3)
        gaps = [round(timings[i + 1]["speech"][0] - timings[i]["speech"][1], 2) for i in range(2)]
        self.assertNotEqual(gaps[0], gaps[1])
