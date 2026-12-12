"""Run with python -m unittest discover -s art/studio/surface."""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface import V4_BODY_SHAG, V4_RUFF_BOOST
from surface.coat import GROOM, ZONES, pads, regions, smooth, unit
from surface.sprites import downsample, filter_masters
from surface.strands import sample, statistics, strands


class Coat(unittest.TestCase):
    def test_v4_build_defaults(self):
        self.assertIs(V4_RUFF_BOOST, True)
        self.assertEqual(V4_BODY_SHAG, 1)

    def test_saved_v4_coat(self):
        override = os.environ.get("HYPNOPET_LOOK_V4")
        path = Path(override or "C:/dev/art-data/studio/blockout/hypnopet/look/v4")
        if not override and not path.exists():
            self.skipTest("Set HYPNOPET_LOOK_V4 to the local v4 package")
        manifest = json.loads((path / "manifest.json").read_text())
        groom = json.loads((path / "groom.json").read_text())
        for saved in (manifest, groom):
            self.assertIs(saved["ruff_boost"], V4_RUFF_BOOST)
            self.assertEqual(saved["body_shag"], V4_BODY_SHAG)
        for name in ("groom.json", "furred.blend"):
            with (path / name).open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            self.assertEqual(digest, manifest["sha256"][name])

    def test_inverted_falloff(self):
        np.testing.assert_allclose(smooth(np.arange(5), 3.0, 1.0), [1, 1, 0.5, 0, 0])

    def test_inner_lip_return_and_corners(self):
        from surface.smile import inner_lip

        # V39 rest samples from the bevel, the two points and the back fold,
        # followed by outer muzzle, cheek, tongue, lower jaw and oral lining.
        samples = np.array(
            [
                [0.2, -244.1, 382],
                [14.5, -256.5, 373.9],
                [35.8, -238.2, 376.5],
                [0.5, -223.8, 385.2],
                [25.8, -233.8, 358.7],
                [33.6, -213.6, 383.7],
                [10, -272, 380],
                [39, -241, 371],
                [0, -226, 370],
                [0, -251, 349.6],
                [0.5, -217.5, 382.9],
            ],
            "f",
        )
        for sign in (-1, 1):
            strength, depth = inner_lip(samples * [sign, 1, 1])
            np.testing.assert_array_equal(strength, [1] * 6 + [0] * 5)
            self.assertEqual(depth[1], 0)
            self.assertGreater(depth[3], 0.98)

    def test_saved_v4b_paint_and_roots(self):
        override = os.environ.get("HYPNOPET_LOOK_V4B")
        path = Path(override or "C:/dev/art-data/studio/blockout/hypnopet/look/v4b")
        if not override and not path.exists():
            self.skipTest("Set HYPNOPET_LOOK_V4B to the verified v4b package")
        current = json.loads((path / "integrity.json").read_text())
        original = Path(os.environ.get("HYPNOPET_LOOK_V4", path.parent / "v4"))
        before = json.loads((original / "integrity.json").read_text())
        paint = current["inner_lip"]
        self.assertEqual(paint["count"], 2_228_114)
        # SHA-256 of all v4 rest roots as ordered little-endian float32 XYZ.
        self.assertEqual(
            paint["roots"],
            "07fdb951116cb2bd3924db044d4e1f553f4c9be7e9829dbf24c831588976ff13",
        )
        self.assertGreater(paint["painted_vertices"], 0)
        self.assertGreater(paint["recolored_curves"], 0)
        curves = current["curve_attributes"].copy()
        curves.pop("inner_lip")
        self.assertEqual(curves, before["curve_attributes"])
        self.assertEqual(current["undercoat"], before["undercoat"])
        self.assertEqual(current["different"], [])
        manifest = json.loads((path / "manifest.json").read_text())
        for name in ("furred.blend", "integrity.json"):
            with (path / name).open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            self.assertEqual(actual, manifest["sha256"][name])

    def test_pad_orientation(self):
        u = np.array([46, 46, 46, 46], "f")
        np.testing.assert_allclose(
            pads(u, u * 0 - 122, np.array([8, 8, 36, 8]), np.array([-1, 0, -1, 1])),
            [1, 0, 0, 0],
        )

    def test_landmarks(self):
        v = np.array(
            [
                [0, -288, 400],
                [0, -174, 573],
                [0, -246, 356],
                [9, -206, 356],
                [48, -174, 26],
                [230, -20, 148],
                [0, 240, 255],
                [0, 95, 303],
            ],
            "f",
        )
        n = unit(v)
        family = np.zeros((len(v), 5), "f")
        family[:4, 3] = 1
        family[4, 1] = family[5, 0] = family[6, 4] = 1
        part = np.array([12, 2, 4, 9, 7, 0, 5, 0])
        f, z, c, flow, eye = regions(
            v, n, family, part, (part == 9) * 1.0, (part == 12) * 1.0
        )
        self.assertEqual(
            [ZONES[i] for i in z],
            [
                "nose",
                "horn",
                "tongue",
                "lining",
                "sock",
                "ear_tip",
                "tail_tip",
                "saddle",
            ],
        )
        self.assertTrue(all(np.isfinite(k).all() for k in (c, flow, eye)))
        self.assertTrue(all((x >= 0).all() and (x <= 1).all() for x in f.values()))

    def test_socket_and_forbidden_surfaces(self):
        v = np.array([[0, 0, 25], [10, 0, 25], [0, 10, 25], [10, 10, 25]], "f")
        tri = np.array([[0, 1, 2], [1, 3, 2]], "i")
        for zone in ("pads", "horn", "lips", "tongue", "lining", "nose"):
            z = np.array([0, 0, 0, ZONES.index(zone)], "i")
            ids, _, _, area = sample(
                v,
                tri,
                z,
                np.array([38.0, 80.0, 80.0, 80.0]),
                np.random.default_rng(0),
                1.0,
            )
            self.assertEqual(len(ids), 0)
            self.assertEqual(area.sum(), 0.0)

    def test_eye_guard(self):
        ctr = np.array([40.607, -206.4, 435.8], "f")
        v = np.array([[0, 18, 37], [0, 19, 37], [1, 18, 37]], "f") + ctr
        ids = np.array([[0, 1, 2]], "i")
        w = np.full((1, 3), 1 / 3, "f")
        n = unit(ctr - v)
        z = np.array([ZONES.index("muzzle")])
        pts, _, _ = strands(
            v,
            n,
            ids,
            w,
            z,
            np.ones_like(v),
            n,
            np.random.default_rng(0),
            1.0,
        )
        self.assertGreater(np.min(np.linalg.norm(pts - ctr, axis=-1)), 40.0)
        np.testing.assert_allclose(pts[0, 0], v.mean(0), atol=0.0001)

    def test_filter_uses_linear_light_and_premultiplied_alpha(self):
        src = Image.new("RGBA", (1280, 1280), (255, 0, 0, 0))
        src.putpixel((10, 10), (255, 255, 255, 255))
        src.putpixel((11, 10), (0, 0, 0, 255))
        src.putpixel((210, 300), (34, 122, 0, 255))
        small, stats = downsample(src, 2, 0)
        self.assertEqual(small.getpixel((5, 5)), (188, 188, 188, 128))
        self.assertEqual(stats["raw_islands"], 1)
        self.assertEqual(stats["output_islands"], 0)
        self.assertEqual(small.getpixel((105, 150)), (0, 0, 0, 0))

    def test_filtered_sprite_registration(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)
            master = Image.new("RGBA", (1280, 1280))
            for view in ("side", "three_quarter"):
                master.save(src / f"cost4-{view}.png")
            with self.assertRaises(ValueError):
                filter_masters(src, src)
            master.paste((244, 174, 62, 255), (318, 418, 963, 866))
            for view in ("side", "three_quarter"):
                master.save(src / f"cost4-{view}.png")
            filter_masters(src, src)
            for scale in [4, 2, 1]:
                with Image.open(src / f"three_quarter-{scale}x.png") as im:
                    self.assertEqual(im.mode, "RGBA")
                    self.assertEqual(im.size, (320 * scale, 320 * scale))
                    self.assertEqual(
                        im.getpixel((160 * scale, 160 * scale)), (244, 174, 62, 255)
                    )
                    self.assertEqual(im.getpixel((0, 0))[3], 0)

    def test_short_cut_survives_comb_and_bend(self):
        v = np.array([[-18, -235, 359], [22, -235, 359], [8, -235, 382]], "f")
        n = np.tile(np.array([0, -1, 0], "f"), (3, 1))
        zone = np.full(3, ZONES.index("muzzle"), "i")
        rng = np.random.default_rng(654)
        ids, w, z, _ = sample(v, np.array([[0, 1, 2]]), zone, np.full(3, 100), rng, 1)
        points, _, _ = strands(
            v,
            n,
            ids,
            w,
            z,
            np.ones_like(n),
            np.roll(n, 1, axis=1),
            rng,
            1,
        )
        arcs = np.linalg.norm(np.diff(points, axis=1), axis=2).sum(axis=1)
        self.assertGreater(len(arcs), 100)
        self.assertLessEqual(arcs.max(), 2.5)
        np.testing.assert_allclose(points[:, 0], w @ v, atol=0.0001)

    def test_guides_only_at_planned_fringe(self):
        from collections import Counter

        from surface.fringe import guides

        self.assertEqual(
            Counter(k for k, *_ in guides()),
            {
                "cheek": 12,
                "bib": 7,
                "crown": 15,
                "saddle": 6,
                "haunch": 6,
                "foreleg": 12,
            },
        )
        for area, origin, vector, bend in guides():
            self.assertIn(area, GROOM)
            self.assertLess(np.linalg.norm(vector), 57 if area == "crown" else 46)
            self.assertGreater(np.linalg.norm(vector), 13)

    def test_filter_preserves_unassociated_color_and_registration(self):
        master = Image.new("RGBA", (1280, 1280), (250, 0, 255, 0))
        master.paste((225, 169, 100, 255), (480, 400, 800, 880))
        for scale in [1, 2]:
            thumb, counts = downsample(master, scale)
            rgba = np.asarray(thumb)
            y, x = np.nonzero(rgba[:, :, 3])
            self.assertEqual(counts["raw_islands"], 0)
            self.assertAlmostEqual(x.mean(), 160 * scale - 0.5)
            self.assertAlmostEqual(y.mean(), 160 * scale - 0.5)
            self.assertTrue(np.all(rgba[y, x, :3] == [225, 169, 100]))

    def test_pom_grouping_is_local_and_preserves_roots(self):
        from surface.fringe import tuft_pass

        coords = np.random.default_rng(46).normal(size=(500, 3)).astype("f")
        roots = unit(coords) * 14 + [0, 226, 254]
        points = np.repeat(roots[:, None, :], 5, axis=1)
        color = np.full_like(coords, 0.6)
        zone = np.full(len(coords), ZONES.index("tail_root"))
        zone[:50] = ZONES.index("muzzle")
        initial = points.copy()
        report = tuft_pass(points, zone, color)
        np.testing.assert_array_equal(points[:, 0], roots)
        np.testing.assert_array_equal(points[:50], initial[:50])
        self.assertTrue(np.all(np.isfinite(points)))
        self.assertGreater(
            np.linalg.norm(points[50:, -1] - roots[50:], axis=1).mean(), 40
        )
        self.assertEqual(len(report[-1][1]), 12)
        self.assertEqual(sum(report[-1][1]), 450)

    def test_region_clipping_and_edge_sampling(self):
        from unittest.mock import patch

        from PIL import Image

        from surface.edges import inspect

        ids = np.full((1280, 1280, 2), -1, "i")
        ids[400:880, 400:880, 1] = ZONES.index("sock")
        master = Image.new("RGBA", (1280, 1280))
        master.paste((255, 234, 205, 255), (400, 400, 880, 880))
        with patch("surface.edges.decoded", return_value=ids):
            result, counts = inspect(Path("."), master, "side")
        self.assertEqual(counts["raw_islands"], 0)
        self.assertEqual(result["sock"]["clip"], 100)
        self.assertEqual(result["sock"]["edge"], [255, 234, 205])
        self.assertGreater(result["sock"]["border"], 0)

    def test_mixed_resolution_reconstruction(self):
        from surface.strands import point_counts, unpack

        curves = np.zeros((3, 5, 3), "f")
        curves[:, :, 2] = np.outer([2, 4, 1], np.arange(5))
        counts = point_counts(curves)
        np.testing.assert_array_equal(counts, [3, 5, 3])
        film = np.concatenate((curves[0, ::2], curves[1], curves[2, ::2]))
        np.testing.assert_array_equal(unpack(film, counts), curves)

    def test_crest_groups_and_chest(self):
        from surface.fringe import guides, tuft_pass

        rows = list(guides())
        crest = [row for row in rows if row[0] == "crown"]
        self.assertEqual(sum(row[1][1] < -130 for row in crest), 9)
        self.assertEqual(sum(row[1][1] >= -130 for row in crest), 6)
        self.assertEqual(sum(row[0] == "bib" for row in rows), 7)
        center = np.array(crest[2][1], "f")
        roots = np.array([center + [x, 0, 0] for x in range(-7, 8)], "f")
        points = np.repeat(roots[:, None, :], 5, axis=1)
        zones = np.full(len(roots), ZONES.index("crown"))
        from unittest.mock import patch

        with patch("surface.fringe.guides", return_value=[crest[2]]):
            tuft_pass(points, zones, np.ones_like(roots))
        np.testing.assert_array_equal(roots, points[:, 0])
        selected = np.arange(len(roots)) % 5 != 0
        ends = points[selected, -1]
        self.assertLess(np.linalg.norm(ends - ends.mean(0), axis=1).max(), 1.2)
        self.assertGreater(np.linalg.norm(ends.mean(0) - center), 47)

    def test_horn_crop_on_film_grid(self):
        from surface.sprites import reconstruct

        rng = np.random.default_rng(8)
        im = Image.fromarray(rng.integers(0, 256, (640, 640, 4), dtype="uint8"))
        for stride, sigma in ((2, 1.22), (4, 0.6)):
            full = reconstruct(im, stride, sigma)
            crop = reconstruct(im.crop((320, 120, 640, 440)), stride, sigma)
            roi = full[120 // stride : 440 // stride, 320 // stride :]
            np.testing.assert_array_equal(crop[6:-6, 6:-6], roi[6:-6, 6:-6])

    def test_smile_curve_and_material_boundaries(self):
        from surface.smile import margin, pigment

        # Raised center, low pad, dimple and philtrum on the approved shape.
        samples = np.array(
            [
                [0, -265, 378],
                [15, -270, 374],
                [35, -243, 379],
                [0, -272, 384],
                [8, -270, 384],
                [15, -258, 368],
                [43, -230, 380],
                [0, -210, 378],
            ],
            "f",
        )
        zone = np.full(len(samples), ZONES.index("muzzle"))
        values = pigment(margin(samples, zone))
        np.testing.assert_array_equal(values, [1, 1, 1, 1, 0, 0, 0, 0])
        samples[:, 0] *= -1
        np.testing.assert_array_equal(values, pigment(margin(samples, zone)))
        for part in ("nose", "tongue", "lining", "inner_ear"):
            zone[:] = ZONES.index(part)
            self.assertFalse(pigment(margin(samples, zone)).any())

    def test_smile_turn_follows_upper_pad_and_stops_above_jaw(self):
        from surface.smile import margin, pigment

        # Samples along the visible bevel in the closed V39 mesh.
        samples = np.array(
            [
                [37, -247.6, 379.7],
                [39.4, -242, 381.4],
                [41.9, -239.8, 382.8],
                [45.7, -237.3, 383.5],
                [36.3, -230.6, 377.7],
                [37.9, -228.3, 377.7],
                [51.1, -235.5, 384.1],
            ],
            "f",
        )
        zone = np.full(len(samples), ZONES.index("muzzle"))
        for sign in (1, -1):
            strength = pigment(margin(samples * [sign, 1, 1], zone))
            self.assertTrue((strength[:4] > 0.45).all(), strength)
            np.testing.assert_array_equal(strength[4:], 0)

    def test_cheek_parting_leaves_close_cut_and_eye_intact(self):
        from surface.smile import cheek_parting

        rest = np.array(
            [
                [54, -240, 382],
                [48, -240, 382],
                [54, -240, 382],
                [54, -206, 420],
                [-54, -240, 382],
            ],
            "f",
        )
        closed = rest.copy()
        closed[:, 1] = -234
        zones = np.full(len(rest), ZONES.index("cheek"))
        zones[2] = ZONES.index("muzzle")
        np.testing.assert_array_equal(
            cheek_parting(rest, zones, closed), [1, 0, 0, 0, 1]
        )

    def test_ruff_switch_keeps_pigment_roots_and_other_regions(self):
        from surface.fringe import tuft_pass

        areas = {
            "bib": (52, -135, 275),
            "cheek": (89, -171, 396),
            "crown": (0, -203, 507),
            "foreleg": (66, -130, 225),
            "flank": (50, 0, 200),
            "muzzle": (24, -260, 377),
        }
        roots = np.array(
            [(x + dx, y, z) for x, y, z in areas.values() for dx in range(-6, 7)], "f"
        )
        zones = np.repeat([ZONES.index(k) for k in areas], 13)

        def groom(**kwargs):
            points = np.repeat(roots[:, None, :], 5, axis=1)
            colors = np.ones_like(roots)
            radii = np.ones(points.shape[:2], "f")
            tuft_pass(points, zones, colors, radii=radii, **kwargs)
            np.testing.assert_array_equal(points[:, 0], roots)
            return points, colors, radii

        base, pigment, _ = groom()
        off, _, original = groom(ruff_boost=False)
        on, updated, tapered = groom(ruff_boost=True)
        np.testing.assert_array_equal(off, base)
        np.testing.assert_array_equal(updated, pigment)
        np.testing.assert_array_equal(original, 1)
        for name in areas:
            mask = zones == ZONES.index(name)
            changed = np.any(on[mask] != off[mask])
            self.assertEqual(changed, name in ("bib", "cheek", "crown"), name)
            if changed:
                self.assertTrue((tapered[mask, -1] < tapered[mask, 0]).all())
            else:
                np.testing.assert_array_equal(tapered[mask], original[mask])

    def test_guard_undercoat_and_grouping(self):
        from surface.guards import coat

        xy = np.array(
            [(i, j, 200) for i in range(-22, 23) for j in range(-19, 20)], "f"
        )
        count = len(xy)
        v = np.repeat(xy, 3, axis=0)
        v[1::3, 0] += 0.4
        v[2::3, 1] += 0.4
        n = np.tile([0.0, 0.0, 1.0], (3 * count, 1)).astype("f")
        dirs = np.roll(n, -1, axis=1)
        ids = np.arange(len(v), dtype="i").reshape(-1, 3)
        w = np.full(ids.shape, 1 / 3, "f")
        z = np.where(xy[:, 0] < 0, ZONES.index("flank"), ZONES.index("sock")).astype(
            "i"
        )
        args = (v, n, ids, w, z, np.ones_like(v), dirs, np.zeros(len(v), "f"))
        originals = [a.copy() for a in args]
        layer, cream, stats = coat(*args, 654, 1.0)
        repeat = coat(*args, 654, 1.0)[0]
        for a, b in zip(args, originals, strict=True):
            np.testing.assert_array_equal(a, b)
        for a, b in zip(layer, repeat, strict=True):
            np.testing.assert_array_equal(a, b)
        tri, bary, zone, points, color, radii = layer
        self.assertEqual(list(stats), ["flank"])
        self.assertGreater(stats["flank"]["locks"], 5)
        self.assertTrue((zone == ZONES.index("flank")).all())
        self.assertTrue((tri // 3 < count).all())
        np.testing.assert_allclose(bary.sum(1), 1, atol=2e-7)
        np.testing.assert_allclose(points[:, 0], np.einsum("ij,ijk->ik", bary, v[tri]))
        self.assertLess(np.ptp(points[:, -1].reshape(-1, 32, 3), axis=1).max(), 0.08)
        self.assertEqual(np.ptp(color.reshape(-1, 32, 3), axis=1).max(), 0)
        self.assertGreater(np.ptp(color[:, 0]), 0.025)
        self.assertTrue((np.diff(radii, axis=1) < 0).all())
        self.assertFalse(cream.any())
        self.assertTrue((points[:, -1, 2] > 205).all())

        previous = stats["flank"]
        for level in (1, 2):
            fibers, pale, details = coat(*args, 654, 1.0, body_shag=level)
            for i in (0, 1, 2, 4):
                np.testing.assert_array_equal(fibers[i], layer[i])
            np.testing.assert_array_equal(fibers[3][:, 0], points[:, 0])
            np.testing.assert_array_equal(pale, cream)
            current = details["flank"]
            self.assertEqual(current["fibers"], previous["fibers"])
            self.assertLess(current["locks"], previous["locks"])
            for key in ("mean_arc_mm", "width_mm", "lift_degrees"):
                self.assertGreater(current[key], previous[key])
            self.assertTrue((fibers[5][:, -1] < radii[:, -1]).all())
            previous = current

    def test_shag_preserves_paw_and_pom_roots(self):
        from surface.guards import fluff_pom

        points = np.zeros((6, 5, 3), "f")
        points[:, :, 1] = np.linspace(250, 291, 5)
        points[:, :, 2] = 254
        mask = np.arange(6) >= 3
        original = points.copy()
        radii = np.ones((6, 5), "f")
        fluff_pom(points, radii, mask, 2)
        np.testing.assert_array_equal(points[~mask], original[~mask])
        np.testing.assert_array_equal(radii[~mask], 1)
        np.testing.assert_array_equal(points[:, 0], original[:, 0])
        self.assertTrue((points[mask, -1, 1] > 291).all())
        self.assertTrue((radii[mask, -1] < 1).all())

    def test_shaded_flank_is_warm(self):
        xyz = np.array(
            [[x, -10, z] for x in (14, 53, 70) for z in (162, 188, 217)], "f"
        )
        normals = np.tile([-0.65, 0.06, -0.75], (len(xyz), 1)).astype("f")
        weights = np.zeros((len(xyz), 5), "f")
        v = np.zeros(len(xyz), "f")
        _, zones, c, _, _ = regions(xyz, normals, weights, v, v, v)
        flank = zones == ZONES.index("flank")
        self.assertTrue(flank.any())
        self.assertTrue((c[flank, 0] > c[flank, 1]).all())

    def test_clear_of_film_boundary(self):
        from surface.sprites import connected

        film = np.zeros((25, 25, 4), "B")
        film[1:10, 1:10] = 255
        film[15:22, 15:22] = 255
        with self.assertRaisesRegex(ValueError, "separate shape"):
            connected(film)
        clipped = Image.new("RGBA", (1280, 1280))
        clipped.paste((120, 80, 40, 255), (120, 0, 650, 800))
        with self.assertRaisesRegex(ValueError, "clipped sprite"):
            downsample(clipped, 2)

    def test_seed_and_barycentrics(self):
        v = np.array([[0, 0, 8], [20, 0, 8], [0, 20, 8], [20, 20, 8]], "f")
        tri = np.array([[0, 1, 2], [1, 3, 2]], "i")
        zone = np.array([0, 0, 0, ZONES.index("horn")], "i")

        def build(seed):
            rng = np.random.default_rng(seed)
            ids, w, z, area = sample(v, tri, zone, np.full(4, 100), rng, 1.0)
            normals = np.zeros_like(v)
            normals[:, 2] = 1
            pt, _c, r = strands(
                v,
                normals,
                ids,
                w,
                z,
                v * 0.01,
                np.ones_like(v),
                rng,
                1.0,
            )
            self.assertFalse(np.any(ids == 3))
            np.testing.assert_allclose(w.sum(1), 1.0, atol=2e-7)
            np.testing.assert_allclose(
                pt[:, 0], np.einsum("ij,ijk->ik", w, v[ids]), atol=1e-5
            )
            self.assertTrue(np.all(np.diff(r, axis=1) < 0.0))
            self.assertAlmostEqual(area[0], 2.0)
            stat = statistics(pt, z, area, normals, ids, w)
            self.assertEqual(stat["flank"]["density"], GROOM["flank"][1])
            return pt

        a = build(36)
        np.testing.assert_array_equal(a, build(36))
        self.assertFalse(np.array_equal(a, build(12)))


if __name__ == "__main__":
    unittest.main()
