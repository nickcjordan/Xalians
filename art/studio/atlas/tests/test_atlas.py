"""Exercise the public on-disk pipeline and the edge cases tiny art makes visible."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contract import EMPTY, check_manifest, frames_manifest, open_frame, read, scaled
from fixture import generate
from pack import pack, profile_options, shelves, stats
from validate import layout, validate

PROFILE = dict(name="tiny", facings=["side", "three_quarter"], scales=[1, 2],
               fps={"idle": 6}, sheetFormat="png")


class AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.src, cls.out = cls.root/"frames", cls.root/"atlas"
        with contextlib.redirect_stdout(io.StringIO()):
            generate(cls.src, tiny=True)
            pack(cls.src, cls.out, PROFILE, jobs=2)
        cls.path = cls.out/"2x"/"atlas.json"

    def test_round_trip_decimation_empty_and_shared(self):
        with contextlib.redirect_stdout(io.StringIO()):
            validate(self.out, self.src, allow_missing=True, jobs=2)
            with self.assertRaisesRegex(ValueError, "missing required"):
                validate(self.out)
        m = read(self.path)
        c = m["clips"]["idle"]
        self.assertEqual([c["fps"], c["frameCount"], c["durationMs"]], [6, 3, 416.667])
        original = read(self.src/"frames.json")["clips"]["idle"]
        self.assertEqual(c["markers"], original["events"])
        side = c["facings"]["side"]
        self.assertEqual(side["sockets"]["head"][1], [-0.9, -11.5])
        self.assertEqual(side["frames"][0], [0, 2, 2, 8, 10, 2, 2])
        self.assertEqual(side["frames"][1][5], 10)
        self.assertEqual(m["clips"]["faint"]["facings"]["side"]["frames"][3], EMPTY)
        self.assertEqual(stats(m)[3], 16)

    def test_linear_light_and_premultiplied_alpha(self):
        im = Image.new("RGBA", (2, 2), "white")
        im.paste("black", (0, 0, 1, 2))
        self.assertEqual(scaled(im, 2).getpixel((0, 0)), (188, 188, 188, 255))
        im.paste((255, 0, 0, 0), (0, 0, 1, 2))
        self.assertEqual(scaled(im, 2).getpixel((0, 0)), (255, 255, 255, 128))
        self.assertEqual(scaled(im, 1).getpixel((0, 0)), (0, 0, 0, 0))

    def test_input_errors(self):
        data = frames_manifest(self.src)
        for invalid in (dict(scales=[3]), dict(fps={"idle": 5}), dict(facings=["missing"]),
                        dict(scales=[True]), dict(name=""), dict(clips=["../idle"])):
            with self.assertRaises(ValueError):
                profile_options(data, PROFILE | invalid)
        data["clips"]["idle"]["sockets"]["side"]["ground"][1][0] += 1
        with self.assertRaisesRegex(ValueError, "ground moved"):
            check_manifest(data, source=True)
        path = self.root/"rgb.png"
        Image.new("RGB", (8, 8)).save(path)
        with self.assertRaisesRegex(ValueError, "8-bit RGBA"):
            open_frame(path, [8, 8])

    def test_manifest_errors(self):
        for change in (lambda c: c.update(loop="true"), lambda c: c.update(durationMs=999),
                       lambda c: c.update(unknown=True), lambda c: c["markers"][0].update(timeMs=-1),
                       lambda c: c["facings"]["side"]["frames"].pop(),
                       lambda c: c["facings"]["side"]["sockets"].pop("carry"),
                       lambda c: c["facings"]["side"]["sockets"]["head"].pop()):
            m = read(self.path)
            change(m["clips"]["idle"])
            with self.assertRaises(ValueError):
                check_manifest(m)

    def test_padding_page_limits_and_geometry(self):
        self.assertEqual(len(shelves([Image.new("RGBA", (8, 10))]*3, 14)), 3)
        with self.assertRaisesRegex(ValueError, "maxSheetPx"):
            shelves([Image.new("RGBA", (8, 10))], 13)
        p = read(self.out/"profile.json")
        for index, value in [(0, 400), (1, 0), (3, 900), (5, -1)]:
            m = read(self.path)
            m["clips"]["idle"]["facings"]["side"]["frames"][0][index] = value
            with self.assertRaises(ValueError):
                layout(m, p)
        m = read(self.path)
        m["pages"][0]["size"][0] += 8
        m["clips"]["idle"]["facings"]["side"]["frames"][1][1] += 8
        with self.assertRaisesRegex(ValueError, "gap"):
            layout(m, p)
        with self.assertRaisesRegex(ValueError, "maxSheetPx"):
            layout(m, p | {"maxSheetPx": 10})

    def test_corrupt_sheet(self):
        sheet = self.path.parent / read(self.path)["pages"][0]["file"]
        raw = sheet.read_bytes()
        try:
            sheet.write_bytes(b"!" + raw[1:])
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "sha256"):
                validate(self.out, allow_missing=True, jobs=1)
        finally:
            sheet.write_bytes(raw)

    def test_reject_color_damage_and_alpha_drift(self):
        dest = self.root/"lossy"
        path = self.src/"idle"/"side"/"0000.png"
        raw = path.read_bytes()
        options = PROFILE | dict(scales=[1], clips=["idle"], facings=["side"],
                                 sheetFormat="webp", quality=5)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                pack(self.src, dest, options, jobs=1)
                changed = open_frame(path, [48, 40])
                changed.paste("yellow", (4, 8, 20, 24))
                changed.save(path)
                with self.assertRaisesRegex(ValueError, r"PSNR \d.*worst alpha difference 0"):
                    validate(dest, self.src, allow_missing=True, jobs=1)
                changed.paste((0, 0, 0, 0), (4, 8, 20, 24))
                changed.save(path)
                with self.assertRaisesRegex(ValueError, "worst alpha difference 255"):
                    validate(dest, self.src, allow_missing=True, jobs=1)
        finally:
            path.write_bytes(raw)
