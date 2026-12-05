"""Surface distance must follow skin height and stop at unrelated branches."""
import unittest
import numpy as np
from recon.surface_ribbon import surface_distance, ribbon_offsets, smooth_distance


class SurfaceRibbonTests(unittest.TestCase):
    def test_distance_follows_a_sloping_surface_in_physical_units(self):
        owner = np.ones((12, 5), np.uint8);owner[0] = 2
        depth = np.arange(12)[:, None]*.0005+np.zeros((12, 5))
        distance = surface_distance(depth, owner, .0005)
        self.assertAlmostEqual(float(distance[8, 2]), 7*np.sqrt(2)*.0005, places=10)

    def test_depth_jump_does_not_connect_to_an_occluding_surface(self):
        owner = np.ones((12, 5), np.uint8);owner[0] = 2
        depth = np.zeros((12, 5));depth[6:] = .01
        distance = surface_distance(depth, owner, .0005)
        self.assertLess(float(distance[5, 2]), .003)
        self.assertTrue(np.all(distance[6:] == .2))

    def test_bulge_and_groove_do_not_reseat_the_native_surface(self):
        d = np.array([0., .003, .006, .02])
        bulge, groove = ribbon_offsets(d, .006, .001, .00035, .001)
        np.testing.assert_allclose(bulge, [0., .001, 0., 0.], atol=1e-15)
        self.assertAlmostEqual(groove[2], .00035)
        self.assertLess(groove[3], 1e-50)

    def test_smoothing_keeps_contact_at_zero_without_eye_sentinel_contamination(self):
        owner = np.ones((12, 5), np.uint8);owner[:4] = 2
        distance = surface_distance(np.zeros(owner.shape), owner, .0005)
        smooth = smooth_distance(distance, owner, .0005)
        np.testing.assert_array_equal(smooth[4], 0.)
        self.assertTrue(np.all(smooth[:4] < 0.))
        self.assertLess(float(smooth[5].max()), .0015)


if __name__ == '__main__':
    unittest.main()
