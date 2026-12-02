import unittest

import numpy as np

from recon.profile_calibration import (calibrate_surface, front_crossings, inverse_depth_shift,
                                       material_envelope, silhouette_profile)
from recon.profile_calibration import ridge_displacement, vertical_displacement
from recon.sheet_depth import smoothstep


class ProfileCalibrationTests(unittest.TestCase):
    def test_profile_registration_excludes_background_and_outside_interval(self):
        gray = np.full((8, 12), 255)
        gray[4, 0] = 0
        gray[4, 3:8] = 100
        scale = {'col0': 8, 'ground': 6, 'mPerPx': .01}
        profile = silhouette_profile(gray, scale, np.array([.02, .04]), interval=(-.06, 0))
        self.assertAlmostEqual(profile[0], -.05)
        self.assertTrue(np.isnan(profile[1]))

    def test_gain_recovers_known_relief_without_moving_lateral_anchors(self):
        x, z = np.linspace(-.08, .08, 161), np.linspace(.32, .42, 101)
        surface = -.23-.02*np.exp(-(x[:, None]/.02)**2)*np.ones((1, len(z)))
        target = np.full(len(z), -.27)
        calibrated, gain, offset, reference = calibrate_surface(surface, x, z, target)
        np.testing.assert_allclose(calibrated[80], target, atol=1e-10)
        np.testing.assert_array_equal(calibrated[0], surface[0])
        np.testing.assert_array_equal(calibrated[-1], surface[-1])
        np.testing.assert_allclose(calibrated, calibrated[::-1], atol=1e-15)
        self.assertTrue(np.all(gain > 1.99))

    def test_envelope_does_not_mistake_hidden_cavity_for_side_outline(self):
        x, z = np.linspace(-.08, .08, 161), np.linspace(.32, .42, 101)
        surface = np.full((len(x), len(z)), -.23)
        surface[80] = -.20
        surface[60] = surface[100] = -.26
        calibrated, *_ = calibrate_surface(surface, x, z, np.full(len(z), -.28))
        np.testing.assert_allclose(calibrated.min(axis=0), -.28)
        self.assertTrue(np.all(calibrated[80] > -.20))

    def test_front_crossing_uses_subvoxel_interpolation_and_missing_rays(self):
        field = np.array([[[2, 1], [-1, 2], [-4, 3]]], float)
        result = front_crossings(field, np.array([-.30, -.27, -.24]))
        self.assertAlmostEqual(result[0, 0], -.28)
        self.assertTrue(np.isnan(result[0, 1]))

    def test_inverse_shift_keeps_deep_cavity_fixed_and_round_trips_large_forward_shift(self):
        y = np.linspace(-.33, -.16, 100)
        shift = -.05
        q = inverse_depth_shift(y, shift, -.210, .065)
        np.testing.assert_allclose(q+shift*(1-smoothstep((q+.210)/.065)), y, atol=2e-11)
        np.testing.assert_allclose(q[y >= -.145], y[y >= -.145])
        q = inverse_depth_shift(np.array([-.13]), shift, -.210, .065)
        np.testing.assert_allclose(q, [-.13], atol=2e-11)
        with self.assertRaises(ValueError):
            inverse_depth_shift(y, .05, -.210, .065)

    def test_missing_envelope_rows_stay_missing(self):
        surface = np.array([[-.25, np.nan], [-.20, np.nan]])
        envelope = material_envelope(surface, np.array([True, True]))
        self.assertEqual(envelope[0], -.25)
        self.assertTrue(np.isnan(envelope[1]))

    def test_pad_drop_preserves_lower_lip_nose_and_eyes(self):
        cfg = {'verticalShiftM': -.006, 'zLow': .362, 'lowFade': .014,
               'zHigh': .389, 'highFade': .023,
               'protectNose': {'centerZ': .399, 'radii': [.018, .012], 'fade': .6}}
        self.assertAlmostEqual(float(vertical_displacement(.023, -.27, .380, cfg)), -.006)
        self.assertEqual(float(vertical_displacement(0, -.27, .342, cfg)), 0)
        self.assertEqual(float(vertical_displacement(0, -.28, .397, cfg)), 0)
        self.assertEqual(float(vertical_displacement(.05, -.22, .430, cfg)), 0)

    def test_valley_warp_follows_measured_rows_without_moving_center_chin(self):
        cfg = {'ridgeShiftM': -.006, 'ridgeX': [.015, .030], 'ridgeZ': [.336, .347]}
        self.assertAlmostEqual(float(ridge_displacement(.015, .336, cfg)), -.006)
        self.assertEqual(float(ridge_displacement(0, .336, cfg)), 0)
        self.assertEqual(float(ridge_displacement(.05, .347, cfg)), 0)
        self.assertEqual(float(ridge_displacement(.015, .336, cfg)), float(ridge_displacement(-.015, .336, cfg)))
        self.assertLess(abs(float(ridge_displacement(.015, .36, cfg))), 1e-15)


if __name__ == '__main__':
    unittest.main()
