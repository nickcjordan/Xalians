"""Evaluate the same profile gates as the shader without loading Blender."""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.coat import ZONES
from surface.face_repair import BLINK, apply, lining_mask, options, shadow_switch


class Scalars:
    def math(self, op, a, b=0):
        fn = {
            "MULTIPLY": float.__mul__, "DIVIDE": float.__truediv__,
            "ADD": float.__add__, "SUBTRACT": float.__sub__,
            "GREATER_THAN": float.__gt__, "LESS_THAN": float.__lt__,
            "POWER": pow, "MINIMUM": min, "MAXIMUM": max,
            "ABSOLUTE": lambda x, _: abs(x),
        }[op]
        return float(fn(float(a), float(b)))

    def node(self, name, *, Value, From_Min, From_Max):
        if name != "MapRange":
            raise ValueError(name)
        t = (Value - From_Min) / (From_Max - From_Min)
        return SimpleNamespace(outputs=[max(0, min(1, t))])


def sample(**overrides):
    cheer = dict(mouth=-.25, x=-.066, height=-.012, forward=-.003,
                 up=.046, side=.936, zone=ZONES.index("cheek"), camera=1)
    return lining_mask(Scalars(), **(cheer | overrides))


class FaceRepair(unittest.TestCase):
    def test_opt_in(self):
        args = options(["source", "out"])
        self.assertFalse(args.blink_velvet or args.profile_lining)
        apply(None)
        for flag in ("blink_velvet", "profile_lining"):
            args = options(["source", "out", "--" + flag.replace("_", "-")])
            self.assertTrue(getattr(args, flag))
            self.assertNotEqual(args.blink_velvet, args.profile_lining)

    def test_shadow_driver(self):
        target = SimpleNamespace()
        var = SimpleNamespace(targets=[target])
        driver = SimpleNamespace(variables=SimpleNamespace(new=lambda: var))
        rig = object()

        def add(key):
            self.assertEqual(key, "visible_shadow")
            return SimpleNamespace(driver=driver)

        shadow_switch(SimpleNamespace(driver_add=add), rig)
        self.assertIs(target.id, rig)
        self.assertEqual(target.data_path, '["blink"]')
        self.assertEqual(driver.expression, "blink < 1.0")
        self.assertEqual(BLINK, .5)

    def test_openings(self):
        self.assertEqual(sample(), 1)
        self.assertEqual(sample(mouth=.685, zone=ZONES.index("muzzle"),
                                up=-.167, height=.001, forward=-.021), 1)

    def test_preserve_near_cheek_rest_and_three_quarter(self):
        for key, value in dict(x=.02, mouth=1, side=.683, camera=0,
                               height=.015, forward=-.05, zone=ZONES.index("bib")).items():
            with self.subTest(key=key):
                self.assertEqual(sample(**{key: value}), 0)

    def test_outer_jowl_visible_under_raised_muzzle(self):
        self.assertEqual(sample(mouth=-1, up=-.38), 0)
        self.assertEqual(sample(mouth=.68, height=-.020), 0)
