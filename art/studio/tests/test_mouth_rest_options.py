"""Preservation and orientation checks for the narrow relaxed lip fields."""
import unittest
import numpy as np
from recon.mouth_rest_options import sculpt_target, OPTIONS


class RestOptionsTests(unittest.TestCase):
    def test_local_edit_pins_nose_pad_crown_remote_skin_and_center_chin(self):
        p = np.array([[0., -.27, .4], [.1, -.25, .37], [0., -.16, .37],
                      [0., -.25, .34], [0., -.28, .39], [.01, -.26, .366]])
        labels = np.array([1, 0, 0, 0, 0, 0])
        saved = p.copy()
        for config in OPTIONS.values():
            q = sculpt_target(p, p, np.empty((0, 2), int), labels,
                              ['skin', 'nose', 'tongue'], config)
            if config.get('compactCompression', True):
                np.testing.assert_array_equal(q[:5], p[:5])
            else:
                # Retained audit7 has a Gaussian lip falloff. Its tiny tails
                # outside the seam must stay below 0.03 mm, with no depth gain.
                np.testing.assert_allclose(q[:5], p[:5], atol=.00003, rtol=0.)
                np.testing.assert_array_equal(q[:5, :2], p[:5, :2])
            np.testing.assert_array_equal(q[:, 0], p[:, 0])
            np.testing.assert_array_equal(p, saved)
            self.assertGreater(np.linalg.norm(q[5]-p[5]), 0.)

    def test_seam_field_keeps_vertical_order_and_mirror_symmetry(self):
        z = np.linspace(.34, .395, 3000)
        for config in OPTIONS.values():
            for x in [0., .01, .02, .03, .045]:
                p = np.column_stack([z*0+x, z*0-.27, z])
                other = p.copy(); other[:, 0] *= -1
                args = (np.empty((0, 2), int), np.zeros(len(p), int),
                        ['skin', 'nose', 'tongue'], config)
                q = sculpt_target(p, p, *args)
                mirror = sculpt_target(other, other, *args)
                self.assertTrue(np.all(np.diff(q[:, 2]) > 0), (config, x))
                np.testing.assert_array_equal(q[:, 1:], mirror[:, 1:])

    def test_identity_settings_reproduce_existing_blend(self):
        p = np.array([[.01, -.27, .37], [.02, -.26, .36]])
        c = p+[0., .001, .002]
        q = sculpt_target(p, c, np.empty((0, 2), int), np.zeros(2, int),
                          ['skin', 'nose', 'tongue'], {'closure': .85})
        np.testing.assert_array_equal(q, p+.85*(c-p))


if __name__ == '__main__':
    unittest.main()
