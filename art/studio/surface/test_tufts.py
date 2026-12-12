"""Regression checks on the split locks, independent of Blender."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.coat import GROOM, ZONES
from surface.tufts import K2_TRIM, K3_BODY, PRESETS, contour, gather, gather_weight, patches


class Tufts(unittest.TestCase):
    def setUp(self):
        x, y = np.mgrid[-52:52, 0:112]
        root = np.stack([x, y, x * 0 + 248], -1).reshape(-1, 3).astype("f")
        # Include every zone and multiple guards at a smooth test patch.
        self.zones = np.arange(len(root)) % len(GROOM)
        self.zones[:8000] = ZONES.index("flank")
        self.points = root[:, None, :] + np.array([0, 1, 0.5], "f") * np.arange(
            5, dtype="f"
        )[None, :, None]
        self.normals = np.zeros_like(root)
        self.normals[:, 2] = 1
        self.flow = self.normals[:, [0, 2, 1]]
        # The real guard population follows all plush fibers, in batches
        # of 32 at full density. Exercise both in the large flank patch.
        self.guard = np.arange(len(root)) >= len(root) // 2

    def build(self, presets, seed=654):
        points = self.points.copy()
        radii = np.ones(points.shape[:2], "f")
        depth, report = gather(
            points, radii, self.zones, self.normals, self.flow,
            self.guard, seed, presets,
        )
        np.testing.assert_array_equal(points[:, 0], self.points[:, 0])
        self.assertTrue(np.isfinite(points).all())
        return points, radii, depth, report

    def test_disabled_is_a_no_op(self):
        points, radii, depth, report = self.build(())
        np.testing.assert_array_equal(points, self.points)
        np.testing.assert_array_equal(radii, 1)
        np.testing.assert_array_equal(depth, 0)
        self.assertEqual(report, {})

    def test_trim_and_body_are_independent_even_on_the_same_leg(self):
        self.zones[:3500] = ZONES.index("flank")
        self.zones[3500:6000] = ZONES.index("bib")
        self.zones[6000:] = ZONES.index("foreleg")
        self.points[3500:, :, 1] -= 146
        self.points[9000:, :, 2] -= 140
        self.normals[:] = [1, 0, 0]
        trim = self.build(K2_TRIM)
        body = self.build(K3_BODY)
        combined = self.build(PRESETS)
        on_trim = (self.zones == ZONES.index("bib")) | (self.points[:, 0, 2] < 161)
        base = self.build(())
        for i in range(3):
            np.testing.assert_array_equal(trim[i][~on_trim], base[i][~on_trim])
            np.testing.assert_array_equal(body[i][on_trim], base[i][on_trim])
            np.testing.assert_array_equal(combined[i][on_trim], trim[i][on_trim])
            np.testing.assert_array_equal(combined[i][~on_trim], body[i][~on_trim])
        self.assertTrue((combined[2] > 0).all())
        self.assertNotIn("body", trim[3])
        self.assertNotIn("bib", body[3])

    def test_removed_lobe_trial_is_not_a_preset(self):
        with self.assertRaises(ValueError):
            self.build("k1")

    def test_only_the_outer_forty_percent_gathers(self):
        np.testing.assert_allclose(gather_weight(np.array([0, .25, .5, .6, .8, 1])),
                                   [0, 0, 0, 0, .5, 1])

    def test_contour_keeps_the_pile_and_base_of_each_lock(self):
        roots = np.tile(np.array([72, -117, 271], "f"), (200, 1))
        long = np.arange(len(roots)) % 2 == 0
        points = np.repeat(roots[:, None], 4, axis=1)
        points[:, :, 2] -= [8, 16, 24, 32]
        original = points.copy()
        contour("foreleg", roots, points, long, np.random.default_rng(41))
        np.testing.assert_array_equal(points[~long], original[~long])
        np.testing.assert_array_equal(points[:, :2], original[:, :2])
        self.assertGreater(np.std(points[long, -1, 0]), 1.0)

    def test_body_guide_widths_vary_without_a_regular_grid(self):
        roots = self.points[:, 0]
        sites, owner, spans, edge = patches(
            roots, self.normals, 30, np.random.default_rng(654)
        )
        np.testing.assert_array_equal(owner[sites], np.arange(len(sites)))
        np.testing.assert_array_equal(edge[sites], 0)
        self.assertGreaterEqual(spans.min(), 15)
        self.assertLessEqual(spans.max(), 40)
        self.assertGreater(np.ptp(spans), 15)

    def test_reproducible_split_tips(self):
        b = self.build(PRESETS)
        for first, again in zip(b[:3], self.build(PRESETS)[:3]):
            np.testing.assert_array_equal(first, again)
        self.assertFalse(np.array_equal(b[0], self.build(PRESETS, 51)[0]))
        full = b[3]["body"]
        self.assertGreater(full["fibers"] / full["locks"], 100)
        self.assertAlmostEqual(full["width_mm"], 27.5, delta=4)
        affected = (b[2] > 0) & self.guard
        self.assertTrue(np.all(b[1][affected, 2] > b[1][affected, -1]))
        self.assertGreater(np.std(b[0][affected, -1, 2]), 2)

    def test_protected_areas(self):
        points, radii, depth, _ = self.build(PRESETS)
        held = np.isin(self.zones, [
            ZONES.index(k) for k in ("hind_foot", "sock", "sole", "muzzle",
                                     "mask", "outer_ear", "ear_tip", "inner_ear")
        ])
        np.testing.assert_array_equal(points[held], self.points[held])
        np.testing.assert_array_equal(radii[held], 1)
        np.testing.assert_array_equal(depth[held], 0)

    def test_orbital_clearance(self):
        self.points[:, :, :] = [70, -183, 414]
        self.zones[:] = ZONES.index("cheek")
        points, _, depth, _ = self.build(PRESETS)
        np.testing.assert_array_equal(points, self.points)
        np.testing.assert_array_equal(depth, 0)

    def test_throat_overlap_retains_the_jaw_cut(self):
        self.points += np.array([0, -214, 68], "f")
        self.zones[:] = ZONES.index("bib")
        points, radii, depth, _ = self.build(PRESETS)
        root = self.points[:, 0]
        chin = (abs(root[:, 0]) < 49) & (root[:, 1] < -150)
        self.assertTrue(np.any(depth[~chin] > 0))
        np.testing.assert_array_equal(points[chin], self.points[chin])
        np.testing.assert_array_equal(radii[chin], 1)
        np.testing.assert_array_equal(depth[chin], 0)

    def test_leg_fringe_tracks_down_above_the_paw(self):
        self.zones[:] = ZONES.index("foreleg")
        self.points[:, :, 2] -= 178
        self.points[:, :, 1] -= 148
        self.normals[:] = [1, 0, 0]
        points, _, _, report = self.build(PRESETS)
        self.assertGreater(report["foreleg"]["filler"], 0)
        self.assertGreater(report["foreleg"]["fibers"], 0)
        self.assertTrue((points[:, -1, 2] < 70).all())
        self.assertGreaterEqual(points[:, -1, 2].min(), 37.9)

    def test_pom_has_multiple_guide_directions_and_filler(self):
        self.zones[:] = ZONES.index("tail_tip")
        rng = np.random.default_rng(192)
        radial = rng.normal(size=self.normals.shape)
        radial /= np.linalg.norm(radial, axis=1)[:, None]
        self.normals[:] = radial
        self.points[:] = [0, 226, 254] + radial[:, None] * np.linspace(
            17, 63, 5
        )[None, :, None]
        points, _, depth, report = self.build(PRESETS)
        self.assertGreater(report["tail"]["locks"], 10)
        self.assertLess(report["tail"]["mean_arc_mm"], 56)
        self.assertGreater(report["tail"]["filler"], 0)
        self.assertTrue((depth > 0).all())
        self.assertGreater(np.std(points[:, -1, 0]), 24)

    def test_shorten_rump_where_the_ear_swings_back(self):
        self.zones[:] = ZONES.index("flank")
        self.points[:, :, 1] += 170
        self.points[:, :, 2] += 7
        points, _, _, _ = self.build(PRESETS)
        length = np.linalg.norm(points[:, -1] - points[:, 0], axis=1)
        self.assertLess(np.percentile(length, 99), 25)

    def test_gold_step_is_limited_to_the_body_and_upper_leg(self):
        self.zones[:8000] = np.repeat(
            [ZONES.index(k) for k in ("flank", "belly", "rump_patch", "foreleg")], 2000
        )
        self.points[6000:7000, :, 2] -= 130
        cream = np.zeros(len(self.zones), "f")
        cream[:1000] = 1
        gain = np.zeros_like(cream)
        _, info = gather(
            self.points.copy(), np.ones(self.points.shape[:2], "f"),
            self.zones, self.normals, self.flow, self.guard, 654, PRESETS, gain, cream,
        )
        np.testing.assert_array_equal(gain[:1000], 0)
        np.testing.assert_array_equal(gain[2000:7000], 0)
        self.assertTrue((gain[1000:2000] > 0).all())
        self.assertTrue((gain[7000:8000] > 0).all())
        for key in ("body_gold", "foreleg_gold"):
            counts = info[key]
            loose = counts["loose"] / (counts["loose"] + counts["gathered"])
            self.assertGreater(loose, 0.30)
            self.assertLess(loose, 0.50)

    def test_gold_pigment_eases_below_the_pom(self):
        self.zones[:] = ZONES.index("haunch")
        self.points[:, :, 2] -= 10
        # Stay on the back, clear of the hip crease on the flanks.
        self.points[:, :, 0] *= 0.4
        self.normals[:] = [1, 0, 0]
        _, _, depth, _ = self.build(PRESETS)
        self.points[:, :, 1] += 150
        _, _, folded, _ = self.build(PRESETS)
        self.assertGreater(folded.min(), 0)
        self.assertLess(folded.mean(), depth.mean() * 0.8)

    def test_ear_contact_does_not_double_shade_the_hip(self):
        self.zones[:] = ZONES.index("flank")
        self.points[:, :, 2] -= 42
        self.points[:, :, 0] *= 0.18
        self.normals[:] = [1, 0, 0]
        _, _, center, _ = self.build(PRESETS)
        self.points[:, :, 0] += 79
        _, _, side, _ = self.build(PRESETS)
        self.assertGreater(side.min(), 0)
        self.assertLess(side.mean(), center.mean() * 0.25)
