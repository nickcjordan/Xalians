import unittest

import numpy as np

from recon.profile_delta import chin_loft, curved_extrusion, rounded_extrusion, smoothing_weight


class ProfileDeltaTests(unittest.TestCase):
    def test_profile_is_preserved_at_midline_and_extrusion_is_symmetric(self):
        side_distance = np.array([-.004, 0, .004])
        center = rounded_extrusion(side_distance, 0, .015, .003)
        np.testing.assert_allclose(center, side_distance)
        np.testing.assert_allclose(rounded_extrusion(side_distance, .012, .015, .003),
                                   rounded_extrusion(side_distance, -.012, .015, .003))

    def test_lateral_limit_and_small_width_remain_bounded(self):
        self.assertGreater(float(rounded_extrusion(-.01, .020, .015, .003)), 0)
        self.assertLess(float(rounded_extrusion(-.01, 0, .001, .003)), 0)
        self.assertTrue(np.isfinite(rounded_extrusion(0, 0, 0, .003)))

    def test_curvature_removes_flat_cap_and_preserves_midline_profile(self):
        self.assertEqual(float(curved_extrusion(-.004, 0, .015, .012)), -.004)
        self.assertGreater(float(curved_extrusion(-.004, .013, .015, .012)), 0)
        self.assertGreater(float(curved_extrusion(-.004, .020, .015, .012)), 0)
        self.assertEqual(float(curved_extrusion(-.004, .005, .015, .012)),
                         float(curved_extrusion(-.004, -.005, .015, .012)))

    def test_smoothing_preserves_aperture_edge_and_held_deep_skin(self):
        patch = {'center': [.04, -.245, .355], 'radii': [.025, .04, .03]}
        self.assertGreater(float(smoothing_weight(.04, -.245, .355, patch, .01)), .9)
        self.assertEqual(float(smoothing_weight(.04, -.245, .355, patch, .002)), 0)
        self.assertEqual(float(smoothing_weight(.01, -.245, .355, patch, .01)), 0)
        self.assertEqual(float(smoothing_weight(.04, -.19, .355, patch, .01)), 0)
        self.assertEqual(float(smoothing_weight(.04, -.245, .38, patch, .01)), 0)
        self.assertGreater(float(smoothing_weight(.04, -.245, .355, patch, -.01)), .9)
        patch['outsideOnly'] = True
        self.assertEqual(float(smoothing_weight(.04, -.245, .355, patch, -.01)), 0)

    def test_chin_loft_preserves_both_anchors_and_has_bounded_support(self):
        surface, weight = chin_loft(np.array([.325, .331, .337, .343, .350]), .331, .343, -.240, -.247)
        self.assertAlmostEqual(surface[1], -.240)
        self.assertAlmostEqual(surface[3], -.247)
        self.assertLess(surface[2], -.2435)
        np.testing.assert_array_equal(weight[[0, 1, 3, 4]], 0)
        self.assertEqual(weight[2], 1)


if __name__ == '__main__':
    unittest.main()
