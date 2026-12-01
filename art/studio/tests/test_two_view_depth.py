import unittest

import numpy as np

from recon.two_view_depth import aperture_distance, bilateral_height, intersection, loft_cavity, signed_mask


class TwoViewDepthTests(unittest.TestCase):
    def test_inside_requires_both_reliefs_and_both_silhouettes(self):
        front = np.array([-1., -1., 1., -1., -1.])
        side = np.array([-1., 1., -1., -1., -1.])
        front_mask = np.array([-1., -1., -1., 1., -1.])
        side_mask = np.array([-1., -1., -1., -1., 1.])
        np.testing.assert_array_equal(intersection(front, side, front_mask, side_mask) < 0,
                                      [True, False, False, False, False])

    def test_side_relief_produces_symmetric_width_and_profile_notch(self):
        x = np.linspace(-.06, .06, 121)[:, None]
        width = np.array([.04, -.002, .03])[None, :]
        solid = intersection(np.full((121, 3), -.01), abs(x)-width, -1, -1)
        np.testing.assert_allclose(solid, solid[::-1], atol=1e-16)
        self.assertTrue(np.all(solid[:, 1] > 0))
        self.assertTrue(solid[60, 0] < 0)
        self.assertTrue(solid[60, 2] < 0)

    def test_filter_reduces_noise_without_erasing_feature_step(self):
        rng = np.random.default_rng(42)
        clean = np.zeros((48, 48))
        clean[:, 24:] = .015
        noisy = clean+rng.normal(0, .0004, clean.shape)
        result = bilateral_height(noisy, 2, .0015)
        self.assertLess(np.std(result[:, :20]), .5*np.std(noisy[:, :20]))
        self.assertGreater(np.mean(result[:, 24]-result[:, 23]), .014)

    def test_silhouette_is_metric_and_signed(self):
        mask = np.zeros((9, 9), bool)
        mask[2:7, 2:7] = True
        sdf = signed_mask(mask, .001)
        self.assertAlmostEqual(sdf[4, 4], -.003)
        self.assertAlmostEqual(sdf[1, 4], .001)

    def test_shared_cavity_reaches_front_air_without_vertical_spill(self):
        x = np.linspace(-.06, .06, 121)
        y = np.linspace(-.32, -.19, 131)
        mask = np.zeros((len(x), 7), bool)
        mask[:, 2:5] = abs(x[:, None]) < .025
        aperture = aperture_distance(mask, .001)
        cavity = loft_cavity(aperture, y, np.full(7, -.21), .024)
        # Every mouth row reaches front exterior air; the back remains closed.
        self.assertTrue(np.all(cavity[60, y < -.211, 3] < 0))
        self.assertTrue(np.all(cavity[:, y > -.209, :] > 0))
        self.assertTrue(np.all(cavity[:, :, [0, 1, 5, 6]] > 0))
        # The rear opening widens laterally while its front aperture stays fixed.
        self.assertGreater(np.count_nonzero(cavity[:, 100, 3] < 0),
                           np.count_nonzero(cavity[:, 10, 3] < 0))


if __name__ == '__main__':
    unittest.main()
