"""Numerical checks for the standing coat, independent of Blender."""

import json
import os
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.coat import ZONES
from surface.pile import (
    checks_fold, compress, crest_locks, density_mask, ear_pelt, eligible, extend_edges, high_crest, jaw_ruff,
    loft, pigment_pile, split_tips, truncate, underside,
)


class DoubleCoat(unittest.TestCase):
    def test_high_crest_holds_roots_and_brow(self):
        p = np.tile([-2, -211, 503], (260, 5, 1)).astype("f")
        p[128:256, :] = [-16, -130, 542]
        p[-2, :] = [0, -216, 488]
        p[-1, :] = [60, -168, 503]
        zone = np.full(len(p), ZONES.index("crown"))
        zone[-4:-2] = [ZONES.index("mask"), ZONES.index("outer_ear")]
        r = np.full(p.shape[:2], .2, "f")
        roots, original = p.copy(), r.copy()
        changed = high_crest(p, r, zone, 654)
        np.testing.assert_array_equal(p[:, 0], roots[:, 0])
        np.testing.assert_array_equal(r[:, 0], original[:, 0])
        np.testing.assert_array_equal(p[-4:], roots[-4:])
        np.testing.assert_array_equal(r[-4:], original[-4:])
        self.assertGreater(len(changed), 225)
        front = p[changed[changed < 128]]
        rear = p[changed[changed >= 128]]
        self.assertTrue((front[:, -1, 1] < -250).all())
        self.assertTrue((front[:, -2, 2] > front[:, -1, 2]).all())
        self.assertTrue((rear[:, -1, 2] > 585).all())
        self.assertTrue((rear[:, -1, 1] > -110).all())
        high_crest(roots, original, zone, 654)
        np.testing.assert_array_equal(p, roots)
        np.testing.assert_array_equal(r, original)

    def test_motion_proofs_do_not_skip_happy_or_ear_folds(self):
        for pose in ("emote.happy@10", "emote.cheer@13", "emote.yawn@17", "evade@6",
                     "act.heavy@16", "emote.new@1"):
            for region in ("elbow", "chest", "knee", "ear", "fringe", "oral"):
                self.assertTrue(checks_fold(pose, region))
        self.assertTrue(checks_fold("emote.happy@4", "oral"))
        self.assertFalse(checks_fold("emote.happy@4", "ear"))

    def test_thinning_only_changes_long_body_and_crown(self):
        zones = np.tile(np.arange(len(ZONES)), 100)
        counts = np.where(np.arange(len(zones)) % 3, 5, 3)
        mask = density_mask(zones, counts, 1800, 654)
        np.testing.assert_array_equal(mask, density_mask(zones, counts, 1800, 654))
        self.assertEqual((~mask).sum(), round(len(zones) * 208514 / 2228114))
        self.assertTrue((counts[~mask] == 5).all())
        self.assertTrue(eligible(zones[~mask]).all())
        self.assertTrue(mask[np.isin(zones, [ZONES.index("bib"), ZONES.index("cheek")])].all())

    def test_lower_jaw_and_stocking_boundary(self):
        p = np.array([[0, -234, 331], [0, -234, 331], [0, -243, 357],
                      [0, -228, 332], [60, 192, 57], [60, 192, 57], [60, 180, 18]], "f")
        n = np.tile(np.array([0, 0, -1], "f"), (len(p), 1))
        n[1] = [0, -1, 0]
        zones = np.array([ZONES.index(k) for k in
                          ["muzzle"] * 3 + ["mask"] + ["hind_foot"] * 3])
        chin, gold = underside(p, n, zones, np.array([1, 1, 1, 1, .1, .9, 0]))
        np.testing.assert_array_equal(np.flatnonzero(chin), [0])
        np.testing.assert_array_equal(np.flatnonzero(gold), [4])

    def test_downward_roots_inside_lip_margin_stay_held(self):
        z = np.array([331, 336, 337, 339, 346, 331], "f")
        roots = np.column_stack([z*0, z*0 - 243, z])
        normals = np.tile([0., 0., -1.], (len(z), 1))
        normals[-1] = [0, -.8, -.6]
        chin, _ = underside(roots, normals, np.full(len(z), ZONES.index("muzzle")),
                            np.ones(len(z)))
        np.testing.assert_array_equal(np.flatnonzero(chin), [0, 1])
        self.assertTrue((345.35 - z[chin] >= 8).all())

    def test_short_arc_cut_before_contact_on_second_segment(self):
        # The stored midpoint belongs to the original first segment when
        # the contact lies on the second half of the three-point arc.
        arc = np.array([[0, 0, 0], [1, 0, 0], [2, 0, 0], [2, 0, 1], [2, 0, 2]], "f")
        cut = truncate(arc[None], np.array([3.25], "f"))[0]
        np.testing.assert_allclose(cut[::2], [[0, 0, 0], [1.625, 0, 0], [2, 0, 1.25]])

    def test_chin_runs_back_and_toes_stay_short(self):
        p = np.array([[0, -245, 332], [0, -218, 331], [4, -224, 384],
                      [60, 190, 48], [60, 190, 48], [60, 145, 17]], "f")
        n = np.tile(np.array([0, 0, -1], "f"), (len(p), 1))
        zones = np.array([ZONES.index(k) for k in ["muzzle"]*3 + ["hind_foot"]*3])
        curves = np.repeat(p[:, None], 5, axis=1)
        radii = np.ones(curves.shape[:2], "f")
        color = np.ones_like(p)
        chin, foot = extend_edges(curves, radii, color, n, zones,
                                  np.array([1, 1, 1, .1, .9, 0]), 654)
        np.testing.assert_array_equal(curves[:, 0], p)
        held = ~(chin | foot)
        np.testing.assert_array_equal(curves[held, -1], p[held])
        np.testing.assert_array_equal(radii[held], 1)
        np.testing.assert_array_equal(color[held], 1)
        delta = curves[chin, -1] - p[chin]
        self.assertTrue((delta[:, 1] > 2).all())
        length = np.linalg.norm(np.diff(curves[chin], axis=1), axis=2).sum(1)
        self.assertTrue((length <= 6).all())
        self.assertTrue((abs(delta[:, 2]) < 3).all())
        self.assertTrue((curves[foot, -1, 1] < p[foot, 1]).all())

    def test_outer_pelt_leaves_lining_alone(self):
        z = np.linspace(93, 520, 9000, dtype="f")
        p = np.column_stack([z*0+125, 100-.28*z, z])
        n = np.tile([1., 0., 0.], (len(z), 1))
        zones = np.tile([ZONES.index(k) for k in ("outer_ear", "ear_tip", "inner_ear")], 3000)
        inner = zones == ZONES.index("inner_ear")
        def build():
            curves = np.repeat(p[:, None], 5, axis=1)
            radius = np.ones(curves.shape[:2], "f")
            tint = np.ones_like(p)
            keep = ear_pelt(curves, radius, tint, n, zones, 654)
            return keep, curves, radius, tint
        first = build()
        for a, b in zip(first, build()):
            np.testing.assert_array_equal(a, b)
            self.assertTrue(np.isfinite(a).all())
        keep, curves, radius, tint = first
        self.assertTrue(keep[inner].all())
        self.assertTrue(.31 < keep[~inner].mean() < .37)
        np.testing.assert_array_equal(curves[:, 0], p)
        np.testing.assert_array_equal(curves[inner, -1], p[inner])
        np.testing.assert_array_equal(tint[inner], 1)
        np.testing.assert_array_equal(radius[inner], 1)
        shaft = keep & ~inner & (z > 245) & (z < 440)
        tip = curves[shaft, -1] - p[shaft]
        self.assertTrue(4 < np.median(tip[:, 0]) < 6)
        self.assertTrue((tip[:, 2] < 0).all())
        self.assertTrue((np.diff(radius[shaft], axis=1) < 0).all())
        self.assertGreater(tint[shaft, 0].mean(), tint[keep & ~inner & (z < 170), 0].mean())

    def test_jaw_and_crest_have_separate_boundaries(self):
        p = np.array([[0, -178, 323], [0, -178, 343], [0, -224, 323],
                      [0, -178, 323], [39, -148, 525], [39, -148, 525]], "f")
        n = np.tile([0., 0., -1.], (len(p), 1))
        n[3] = [0, -1, 0]
        zones = np.array([ZONES.index("mask")]*4 + [ZONES.index("crown"), ZONES.index("outer_ear")])
        curves = np.repeat(p[:, None], 5, axis=1)
        radii = np.ones(curves.shape[:2], "f")
        use = jaw_ruff(curves, radii, n, zones, 654)
        np.testing.assert_array_equal(np.flatnonzero(use), [0])
        crest_locks(curves, radii, zones, 654)
        np.testing.assert_array_equal(curves[:, 0], p)
        held = [1, 2, 3, 5]
        np.testing.assert_array_equal(curves[held, -1], p[held])
        self.assertGreater(curves[0, -1, 1], p[0, 1])
        self.assertLess(curves[0, -1, 2], p[0, 2] - 20)
        self.assertGreater(curves[4, -1, 2], p[4, 2] + 22)

    def test_switch_off_rebuild(self):
        path = os.environ.get("HYPNOPET_LOOK_REBUILD")
        if not path:
            self.skipTest("Set HYPNOPET_LOOK_REBUILD to a verified default build after paint")
        expected = Path(os.environ["HYPNOPET_LOOK_V4B"])
        source = json.loads((expected / "integrity.json").read_text())
        rebuilt = json.loads((Path(path) / "integrity.json").read_text())
        self.assertEqual(rebuilt["inner_lip"]["count"], 2_228_114)
        self.assertEqual(rebuilt["inner_lip"], source["inner_lip"])
        self.assertEqual(rebuilt["curve_attributes"], source["curve_attributes"])

    def test_trim_stays_on_arc_and_keeps_root(self):
        curve = np.array([[2, 3, 4], [3, 3, 4], [3, 4, 4], [3, 4, 5], [3, 5, 6]], "f")
        curves = np.repeat(curve[None], 3, axis=0)
        cut = truncate(curves, np.array([.5, 2.25, 4], "f"))
        np.testing.assert_array_equal(cut[:, 0], curves[:, 0])
        np.testing.assert_array_equal(cut[0, -1], [2.5, 3, 4])
        np.testing.assert_array_equal(cut[1, -1], [3, 4, 4.25])
        np.testing.assert_array_equal(cut[2], curve)

    def test_shallow_fur_has_no_extra_root_ramp(self):
        points = np.zeros((5, 5, 3), "f")
        points[:, -1, 2] = [5, 14, 25, 40, 40]
        normal = np.tile(np.array([0, 0, 1], "f"), (5, 1))
        zones = np.array([ZONES.index("bib")] * 4 + [ZONES.index("flank")])
        shade = pigment_pile(np.ones_like(normal), points[:, 0], zones, np.arange(5),
                             points, normal, np.zeros(5), np.zeros(5, bool), np.ones_like(normal))
        self.assertGreater(shade[3], 0)
        np.testing.assert_array_equal(shade[[0, 1, 2, 4]], 0)

    def test_held_regions_are_excluded(self):
        active = eligible(np.arange(len(ZONES)))
        self.assertEqual(
            set(np.array(ZONES)[active]),
            {"flank", "saddle", "belly", "rump_patch", "haunch", "foreleg",
             "bib", "crown", "cheek"},
        )

    def test_compression_releases_gradually(self):
        gap = np.arange(85, dtype="f")
        h = compress(np.full_like(gap, 37), gap)
        self.assertGreater(h.min(), 1)
        self.assertTrue((h[10:] < gap[10:]).all())
        self.assertTrue((np.diff(h) >= 0).all())
        self.assertLess(np.diff(h).max(), 1.5)
        self.assertAlmostEqual(h[-1], 37)

    def test_wrist_and_orbit_transitions(self):
        z = np.arange(53, 140, dtype="f")
        root = np.column_stack((z*0+65, z*0-125, z))
        h = loft(root, np.full(len(z), ZONES.index("foreleg")))
        self.assertLess(h[0], 5)
        self.assertGreater(h[-1], 15)
        self.assertTrue((np.diff(h) >= 0).all())
        self.assertLess(np.diff(h).max(), 1)
        eye = loft(np.array([[81, -205, 414]], "f"), np.array([ZONES.index("cheek")]))
        self.assertLess(eye[0], 2)

    def test_base_itself_stands_and_guards_extend_it(self):
        x, y = np.mgrid[-35:35, -44:44]
        p = np.column_stack((x.ravel(), y.ravel(), x.ravel()*0)).astype("f")
        original = p.copy()
        normal = np.tile(np.array([0, 0, 1], "f"), (len(p), 1))
        nap = normal[:, [0, 2, 1]]
        guard = np.arange(len(p)) % 3 == 0
        height = np.full(len(p), 25, "f")

        def build(seed):
            return split_tips(p, normal, nap, height, guard, np.random.default_rng(seed))

        points, value, count = build(654)
        np.testing.assert_array_equal(original, p)
        np.testing.assert_array_equal(points, build(654)[0])
        self.assertFalse(np.array_equal(points, build(655)[0]))
        self.assertGreater(count, 5)
        self.assertTrue(np.isfinite(value).all())
        self.assertLessEqual(abs(value).max(), .05001)
        lift = points[:, -1, 2]
        self.assertGreater(np.median(lift[~guard]), 24)
        ratio = np.median(lift[guard]) / np.median(lift[~guard])
        self.assertGreater(ratio, 1.08)
        self.assertLess(ratio, 1.22)
        delta = np.diff(np.concatenate((p[:, None], points), axis=1), axis=1)
        rise = delta[:, :, 2] / np.linalg.norm(delta, axis=2)
        self.assertGreater(np.median(rise[:, 0]), .80)
        self.assertLess(np.median(rise[:, -1]), .74)


if __name__ == "__main__":
    unittest.main()
