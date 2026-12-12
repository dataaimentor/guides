"""Design Agent templates and plates, image request bodies, Piper fallback."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import numpy as np

from agents import design_agent as DA
from agents import store
from engine import design as D
from engine import imagegen, tts
from tests.test_agents import TempState
from tests.test_critique import _Run


class DesignAgentTests(TempState):
    def test_every_template_fills_to_valid_svg(self):
        pal = D.build_palette(200, "dark")
        temps = DA.catalogue()
        self.assertGreaterEqual(len(temps), 4)
        for t in temps:
            svg = DA.fill(t, pal, {"number": "07", "keyword": "Batch <vs> Streaming & more " * 3})
            self.assertNotIn("{{", svg, t["id"])
            root = ET.fromstring(svg)  # escaped and well-formed
            self.assertEqual(root.get("width"), "1080")
            x, y, w, h = t["window"]
            self.assertTrue(0 <= x and x + w <= 1080 and 0 <= y and y + h <= 1920, t["id"])

    def test_pick_explores_untried_then_avoids_recent(self):
        ids = [t["id"] for t in DA.catalogue()]
        store.write_json(store.STATE / "insights" / "format_scores.json", {"by_template": {"groups": {
            i: {"shrunk": 0.1 * n} for n, i in enumerate(ids)}}})
        best = ids[-1]
        self.assertEqual(DA.pick("s", [])["id"], best)
        self.assertNotEqual(DA.pick("s", [best])["id"], best)
        store.write_json(store.STATE / "insights" / "format_scores.json", {"by_template": {"groups": {}}})
        self.assertIn(DA.pick("s", [])["id"], ids)

    def test_plate_without_inkscape_keeps_css_cover(self):
        art = {"design": {"palette": D.build_palette(30, "light")}, "scene_files": [None]}
        with mock.patch("shutil.which", return_value=None):
            self.assertIsNone(DA.cover_plate({"id": "x", "title": "T", "topic_title": "Kafka"}, 3, art, self.tmp, [], _Run()))

    def test_pillow_raster_composites_the_illustration(self):
        from PIL import Image
        plate, illo, out = self.tmp / "p.png", self.tmp / "i.png", self.tmp / "o.png"
        Image.new("RGB", (1080, 1920), (10, 10, 10)).save(plate)
        Image.new("RGB", (512, 512), (250, 0, 0)).save(illo)
        DA.raster_pillow(plate, illo, [100, 200, 400, 400], out)
        im = Image.open(out)
        self.assertGreater(im.getpixel((300, 400))[0], 200)
        self.assertLess(im.getpixel((20, 20))[0], 40)

    def test_gimp_script_quotes_paths(self):
        s = DA.gimp_script(Path('/tmp/a "b".png'), None, [0, 0, 10, 10], Path("/tmp/o.png"), 5)
        self.assertIn('\\"b\\"', s)
        self.assertIn("plug-in-hsv-noise", s)


class ImageAndVoiceTests(TempState):
    def test_hosted_image_generation_is_disabled(self):
        out = self.tmp / "remote-art.png"
        with mock.patch.dict("os.environ", {"AGENT_LLM": "real"}):
            self.assertIsNone(imagegen.generate("an illustration", out))
        self.assertFalse(out.exists())

    def test_kokoro_failure_falls_back_to_piper(self):
        out = self.tmp / "v.wav"
        tone = (np.sin(np.arange(22050) / 5) * 0.3).astype(np.float32)
        with mock.patch.object(tts, "_kokoro", side_effect=RuntimeError("no model")), \
                mock.patch.object(tts, "_piper", return_value=(tone, 22050)):
            secs = tts.synth("hello there", "am_michael", out)
        self.assertAlmostEqual(secs, 1.0, places=2)

    def test_resample_length(self):
        self.assertEqual(tts.resample(np.zeros(22050, dtype=np.float32), 22050, 24000).size, 24000)
