"""Independent checks of the optional post-paint face groom."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.cheeks import apply, cream_edge, soften, sweep, temple
from surface.coat import ZONES


class FaceGroom(unittest.TestCase):
    def setUp(self):
        self.p = np.array([[88, -165, 395], [75, -201, 413], [25, -238, 329],
                           [41, -242, 379], [75, -151, 438], [44, -158, 320],
                           [80, -165, 396], [76, -121, 373]], "f")
        names = "cheek cheek muzzle muzzle mask mask crown cheek".split()
        self.zone = np.array([ZONES.index(k) for k in names])
        self.n = np.tile([1., 0., 0.], (len(names), 1)).astype("f")
        self.n[[2, 5]] = [0, 0, -1]
        self.old = np.repeat(self.p[:, None], 5, axis=1)
        self.old[:, :, 2] -= np.linspace(0, 2, 5)

    def shape(self, name):
        return sweep(self.p, self.n, self.zone, self.old, name)

    def test_default_does_not_even_read_scene(self):
        self.assertIsNone(apply(None, {}))
        np.testing.assert_array_equal(self.old, self.shape("original"))
        with self.assertRaises(ValueError):
            self.shape("unknown")

    def test_protected_roots_and_regions(self):
        for style in ("smooth", "swept", "round"):
            new = self.shape(style)
            np.testing.assert_array_equal(new[:, 0], self.old[:, 0])
            keep = [1, 3, 5, 6]
            np.testing.assert_array_equal(new[keep], self.old[keep])
            self.assertTrue(4 < np.linalg.norm(new[2, -1] - self.p[2]) < 8)

    def test_nap_and_volume(self):
        short, swept, full = [self.shape(style)[0, -1] - self.p[0]
                              for style in ("smooth", "swept", "round")]
        self.assertLess(short[0] + 4, swept[0])
        self.assertLess(swept[0] + 4, full[0])
        self.assertGreater(swept[1], abs(swept[2]))
        self.assertLess(swept[2], 0)
        np.testing.assert_array_equal(self.shape("swept"), self.shape("swept"))

    def test_smile_corner_stays_put_on_both_sides(self):
        self.p[:2] = [[53, -236, 370], [-53, -236, 370]]
        self.n[1, 0] = -1
        self.zone[:2] = ZONES.index("cheek")
        self.old[:2] = self.p[:2, None]
        self.old[:2, :, 2] -= np.linspace(0, 3, 5)
        for style in ("smooth", "swept", "round"):
            np.testing.assert_array_equal(self.shape(style)[:2], self.old[:2])

    def test_swept_tips_gather_over_a_loose_undercoat(self):
        # Use a single patch of roots to isolate tip gathering from skull shape.
        p = np.tile(np.array([81, -158, 394], "f"), (100, 1))
        n = np.tile(self.n[0], (len(p), 1))
        zones = np.full(len(p), ZONES.index("cheek"))
        old = np.repeat(p[:, None], 5, axis=1)
        new = sweep(p, n, zones, old, "swept")
        end = np.array([112, -130, 382])
        gathered = np.linalg.norm(new[:, -1] - end, axis=1) < .1
        self.assertGreater(gathered.sum(), 50)
        self.assertGreater((~gathered).sum(), 5)
        self.assertGreater(np.ptp(new[gathered, 1, 1]), .2)

    def test_warmth_only_at_the_face(self):
        color = np.ones((len(self.zone), 4), "f")
        cream = np.ones(len(self.zone), "f")
        rgb, light, velvet = cream_edge(self.p, self.zone, color, cream)
        for values in (rgb, velvet):
            np.testing.assert_array_equal(values[[2, 3, 5, 6]], color[[2, 3, 5, 6]])
            self.assertLess(values[0, 2], values[0, 0])
            self.assertLess(values[7, 2], values[0, 2])
            np.testing.assert_array_equal(values[:, 3], 1)
        self.assertLess(light[7], light[0])
        np.testing.assert_array_equal(cream, 1)
        np.testing.assert_array_equal(color, 1)

    def test_temple_wrap_and_tip_overlap(self):
        root, tip = temple(self.p, self.zone, "near")
        far_root, far_tip = temple(self.p, self.zone, "far")
        self.assertTrue(np.all(root <= tip))
        self.assertTrue(np.all(far_root <= far_tip))
        self.assertTrue(np.all(far_tip <= tip))
        self.assertGreater(tip[4], far_tip[4])
        self.assertGreater(far_tip[0], far_root[0])
        self.assertEqual(far_root[7], 1)
        np.testing.assert_array_equal(tip[[1, 2, 3, 6]], 0)
        mirrored = self.p * [-1, 1, 1]
        np.testing.assert_allclose(temple(mirrored, self.zone, "near"), (root, tip),
                                   atol=1e-5)

    def test_chin_return_is_local(self):
        p = np.array([[38, -238, 343], [-38, -238, 343], [0, -238, 343],
                      [38, -238, 385], [38, -171, 343], [87, -225, 343]], "f")
        np.testing.assert_array_equal(soften(p), [1, 1, 0, 0, 0, 0])

    def test_mid_uses_swept_tips_and_keeps_the_rear_and_neck(self):
        p = np.array([[81, -180, 390], [81, -180, 390], [68, -109, 401],
                      [54, -175, 339], [81, -190, 369]], "f")
        zones = np.full(len(p), ZONES.index("cheek"))
        zones[3] = ZONES.index("mask")
        tips = p.copy()
        tips[1] = [100, -150, 380]
        near = temple(p, zones, "near")
        mid = temple(p, zones, "mid", tips)
        for before, after in zip(near, mid):
            np.testing.assert_array_equal(after[2:4], before[2:4])
            self.assertEqual(after[4], 0)
            self.assertGreater(before[4], .9)
        root, tip = mid
        np.testing.assert_array_equal(root[:2], 0)
        np.testing.assert_array_equal(tip[:2], [0, 1])
        with self.assertRaises(ValueError):
            temple(p, zones, "mid")

    def test_painted_folds_are_protected_in_the_saved_fields(self):
        # Exercise the packed pass without loading Blender. Duplicate each
        # location with and without paint to isolate the protection mask.
        p = np.array([[38, -238, 360], [82, -145, 390], [75, -147, 480]], "f")
        zones = [ZONES.index(k) for k in ("muzzle", "cheek", "crown")]
        fields = dict(zone=np.repeat(zones, 2), point_count=np.full(6, 3),
                      position=np.repeat(p * .001, 6, axis=0),
                      coat_color=np.ones((6, 4), "f"),
                      cream_fraction=np.array([1, 1, 1, 1, 0, 0], "f"),
                      smile_band=np.array([0, 0, .1, 0, 0, 0], "f"),
                      inner_lip=np.array([.1, 0, 0, 0, 0, 0], "f"))
        binding = SimpleNamespace(array=lambda data, *args: data, attr=None)
        attrs = {k: SimpleNamespace(data=v) for k, v in fields.items()}
        coat = SimpleNamespace(attributes=attrs, update_tag=lambda: None)
        scene = SimpleNamespace(objects={"Hypnopet coat": SimpleNamespace(data=coat),
                                         "body": SimpleNamespace(data=None)})
        with patch.dict(sys.modules, {"surface.binding": binding}), \
                patch("surface.cheeks.tint_velvet") as write:
            apply(scene, {}, extent="near", soft_chin=True)
        _, ids, tint, (root, tip), _ = write.call_args.args
        np.testing.assert_array_equal(ids, [0, 1, 2, 3])
        np.testing.assert_array_equal(tint[[0, 2]], 1)
        self.assertGreater(tint[1, 0], 1)
        for weight in (root, tip):
            np.testing.assert_array_equal(weight, [0, 0, 0, 1])
