"""Regression tests for the Hypnopet V22 jaw correction."""
import unittest

import numpy as np

from recon.jaw_underside import chin_radius, chord_sag, sag_profile, shape, target_profile, underside


class JawTests(unittest.TestCase):
    def test_locked_regions_and_copy(self):
        points = .001 * np.array([
            [0, -251, 370], [0, -273, 388], [20, -255, 379],
            [65, -185, 350], [0, -138, 330], [0, -150, 280],
            [0, -220, 365], [0, -190, 329],
        ])
        original = points.copy()
        q = shape(points)
        np.testing.assert_array_equal(original, points)
        np.testing.assert_array_equal(q[:-1], points[:-1])
        self.assertGreater(q[-1, 2], points[-1, 2])

    def test_reflection_and_diagonal_order(self):
        z = np.linspace(.368, .31, 221)
        p = np.column_stack((np.linspace(.001, .040, len(z)),
                             np.linspace(-.252, -.151, len(z)), z))
        q = shape(p)
        flip = [-1, 1, 1]
        np.testing.assert_array_equal(shape(p * flip), q * flip)
        np.testing.assert_array_equal(p[:, 0], q[:, 0])
        np.testing.assert_allclose(q[:, 1]-q[:, 2], p[:, 1]-p[:, 2], atol=1e-15)

    def test_v22_rear_arc(self):
        # Stations sampled on V22 in the diagonal coordinate y-z+596.
        s = np.array([20, 36, 56, 76, 92, 104])
        for x, z in [(0, [343.1, 339.3, 334.9, 329.3, 327.6, 325.2]),
                     (10, [343.8, 339.7, 335.2, 329.6, 326.9, 326.9])]:
            p = .001 * np.column_stack((np.full(len(s), x), s+z-596, z))
            self.assertGreater(chord_sag(p[:, 1:]*1000), 1)
            jaw = shape(p)[:, 1:]*1000
            # A small front roll can cross the chord. The rear must stay clear.
            sag, peak, rear, rise = sag_profile(jaw)
            self.assertEqual(rear, 0)
            self.assertLess(sag, .23)
            if peak is not None:
                self.assertLess(peak, (jaw[-1, 0]-jaw[0, 0])/3)
            self.assertGreater(rise, 0)
            # A shallow sweep steepens into the neck.
            slope = np.diff(jaw[:, 1])/np.diff(jaw[:, 0])
            self.assertLess(abs(slope[1]), .21)
            self.assertLess(slope[-1], -.35)

    def test_sag_is_vertical_and_one_sided(self):
        self.assertEqual(chord_sag([[0, 8], [2, 4], [8, 0]]), 2)
        self.assertEqual(chord_sag([[0, 8], [2, 7], [8, 0]]), 0)

    def test_crossings_include_clip_planes_and_ignore_other_layers(self):
        points, faces = [], []
        for layer in [0, 20, -300]:
            for y, z in [(-240, 350), (-230, 340), (-200, 335), (-160, 340)]:
                points.extend([[-20, y, z+layer-1], [20, y, z+layer+1]])
            for i in range(len(points)-8, len(points)-2, 2):
                faces.extend([[i, i+1, i+2], [i+1, i+3, i+2]])
        for x in (-10, 0, 10):
            profile = underside(np.array(points)*.001, faces, x)
            np.testing.assert_allclose(profile[[0, -1], 0], [-225, -164])
            self.assertAlmostEqual(profile[:, 1].min(), 335+x/20)
            self.assertAlmostEqual(chord_sag(profile), 340-5/6+(5/6-.5)*25/61-335)

    def test_invalid_inputs(self):
        for bad in [[], [[1, 2]], [[1, 3], [1, 4]], [[2, 1], [1, 1]],
                    [[1, 2], [2, np.nan]]]:
            with self.assertRaises(ValueError):
                chord_sag(bad)
        with self.assertRaises(ValueError):
            shape(np.zeros((4, 2)))
        with self.assertRaises(ValueError):
            underside(np.zeros((3, 3)), [[0, 1, 2]], 10)


    def test_overlay_shows_both_edges(self):
        from PIL import Image
        from recon.jaw_underside import profile_overlay
        ref = Image.new("RGBA", (40, 40))
        target = ref.copy()
        ref.paste("gray", (12, 0, 40, 40))
        target.paste("gray", (25, 0, 40, 40))
        proof = profile_overlay(ref, target)
        self.assertEqual(proof.getpixel((12, 20)), (19, 113, 188))
        self.assertEqual(proof.getpixel((25, 20)), (206, 114, 0))
        with self.assertRaises(ValueError):
            profile_overlay(proof, target)

    def test_fitted_radius_on_circular_strip(self):
        points, faces = [], []
        for angle in np.linspace(0, np.pi/2, 101):
            y = -244-8*np.cos(angle)
            z = 358-8*np.sin(angle)
            i = len(points)
            points.extend([[-20, y, z], [20, y, z]])
            if i:
                faces.extend([[i-2, i-1, i], [i-1, i+1, i]])
        for x in [-12, -6, 0, 6, 12]:
            radius, error = chin_radius(np.array(points)*.001, faces, x)
            self.assertAlmostEqual(radius, 8., places=3)
            self.assertLess(error, .001)

    def test_front_roll_and_rear_sag_use_same_chord(self):
        self.assertEqual(sag_profile([[0, 9], [1, 7], [5, 6], [9, 0]]),
                         (1, 1, 0, .5))
        # The peak is in the first third, but the dip reaches past it.
        self.assertEqual(sag_profile([[0, 9], [2, 5], [6, 3], [9, 0]]),
                         (2, 2, 1.5, -1.5))
        self.assertEqual(sag_profile([[0, 9], [3, 7], [9, 0]]),
                         (0, None, 0, 1))

    def test_lip_tuck_is_shallow(self):
        s = np.arange(-26, -7, 2)
        z = np.array([369.91, 368.12, 366.53, 365.05, 363.6,
                      362.17, 360.72, 359.26, 357.79, 356.36])
        p = np.column_stack((np.zeros_like(z), s+z-596, z))*.001
        profile = shape(p)[:, 1:]*1000
        # Only measure the hollow between the lip and leading chin point.
        tuck = profile[profile[:, 1] >= 357, 0]
        self.assertLess(tuck.max()-tuck[0], 1.25)
        self.assertGreater(tuck.max()-tuck[-1], .5)
        self.assertTrue((np.diff(profile[:, 1]) < 0).all())

    def test_target_can_be_fitted_without_crossing_rays(self):
        p = target_profile()
        y, z = p.T
        self.assertTrue(np.all(np.diff(y-z) > 0))
        v = np.gradient(p, axis=0)
        a = np.gradient(v, axis=0)
        k = (v[:, 0]*a[:, 1] - a[:, 0]*v[:, 1])/np.linalg.norm(v, axis=1)**3
        self.assertLess(np.max(abs(k[z >= 360])), .25)
        self.assertGreater(k[z >= 360].max(), 0)
        self.assertLess(k[z >= 360].min(), 0)
        self.assertTrue(np.all(np.diff(z) < 0))
