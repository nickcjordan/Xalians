import unittest

import numpy as np

from recon.profile_delta import curved_extrusion, rounded_extrusion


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


if __name__ == '__main__':
    unittest.main()
