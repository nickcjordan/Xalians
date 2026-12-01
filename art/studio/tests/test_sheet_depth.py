import unittest

import numpy as np

from recon.sheet_depth import affine_fit, depth_at, local_weight, sheet_pixels, smoothstep


class SheetDepthTests(unittest.TestCase):
    def test_registration_and_bilinear_depth(self):
        scale = {'col0': 2, 'ground': 4, 'mPerPx': 0.5}
        col, row = sheet_pixels(scale, 0.25, 0.75)
        self.assertEqual((col, row), (2.5, 2.5))
        depth = np.arange(36, dtype=float).reshape(6, 6)
        self.assertAlmostEqual(float(depth_at(depth, scale, np.array(0.25), np.array(0.75))), 17.5)

    def test_affine_fit_rejects_gross_outlier(self):
        depth = np.linspace(100, 300, 100)
        surface = -0.001*depth+0.02
        surface[25] += 0.4
        fit = affine_fit(depth, surface, np.ones(100, bool))
        self.assertAlmostEqual(fit['a'], -0.001, places=6)
        self.assertAlmostEqual(fit['b'], 0.02, places=4)

    def test_missing_and_masked_samples_are_excluded(self):
        depth = np.arange(6, dtype=float)
        surface = 2*depth+3
        surface[0] = np.nan
        surface[5] = 100
        mask = np.array([True, True, True, True, True, False])
        fit = affine_fit(depth, surface, mask)
        self.assertEqual(fit['samples'], 4)
        self.assertAlmostEqual(fit['a'], 2)
        self.assertAlmostEqual(fit['b'], 3)

    def test_degenerate_fit_fails(self):
        with self.assertRaises(ValueError):
            affine_fit(np.ones(5), np.zeros(5), np.ones(5, bool))

    def test_fade_is_bounded_and_smooth_at_ends(self):
        np.testing.assert_allclose(smoothstep(np.array([-1, 0, 0.5, 1, 2])), [0, 0, 0.5, 1, 1])
        self.assertLess(float(smoothstep(0.0001)), 0.0000001)

    def test_local_patch_preserves_held_skin_and_deep_cavity(self):
        axes = [np.array([-0.05, -0.03, 0, 0.03, 0.05]),
                np.array([-0.30, -0.26, -0.20]), np.array([0.33, 0.35, 0.38])]
        w = local_weight(axes, {'center': [0.03, 0.35], 'radii': [0.012, 0.012],
                                'yRange': [-0.28, -0.23]})
        self.assertEqual(w[1, 1, 1], 1)
        np.testing.assert_array_equal(w[0], 0)
        np.testing.assert_array_equal(w[2], 0)
        np.testing.assert_array_equal(w[:, 0], 0)
        np.testing.assert_array_equal(w[:, 2], 0)
        np.testing.assert_array_equal(w[1], w[3])


if __name__ == '__main__':
    unittest.main()
