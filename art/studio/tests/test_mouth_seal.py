"""Behavioral guards for the continuous residual mouth seal."""
import unittest

import numpy as np

from recon.mouth_seal import seal


class MouthSealTests(unittest.TestCase):
    def test_vertical_order_is_preserved_at_every_transition_depth(self):
        z = np.linspace(.32, .425, 2001)
        for x in [0., .03, .05, .065, .08]:
            for y in [-.28, -.245, -.22, -.20, -.18]:
                p = np.column_stack([np.full(len(z), x), np.full(len(z), y), z])
                q = seal(p, {'chinRetreat': 0.})
                for amount in [0., .1, .5, .9, 1.]:
                    self.assertTrue(np.all(np.diff((p+amount*(q-p))[:, 2]) > 0))

    def test_horizontal_width_and_remote_geometry_are_unchanged(self):
        p = np.array([[.02, -.25, .373], [-.04, -.24, .367],
                      [.09, -.25, .37], [0., -.17, .37], [0., -.28, .42]])
        q = seal(p, {})
        np.testing.assert_array_equal(p[:, 0], q[:, 0])
        np.testing.assert_array_equal(p[2:], q[2:])

    def test_cavity_compresses_without_inverting_roof_and_floor(self):
        p = np.array([[0., -.26, .3635], [0., -.26, .3835]])
        q = seal(p, {'chinRetreat': 0., 'residualGap': .00008})
        self.assertAlmostEqual(q[1, 2]-q[0, 2], .00008, places=10)
        self.assertGreater(q[1, 2], q[0, 2])


if __name__ == '__main__':
    unittest.main()
