"""Radial root measurements must keep distinct skin intervals and empty rays."""
import unittest

import numpy as np

from recon.lid_root import first_solid_interval


class LidRootTests(unittest.TestCase):
    def test_first_interval_ends_before_another_anatomical_mass(self):
        radii = np.arange(6.)*.001+.04
        values = np.array([[1., -1., -1., 1., -1., -1.],
                           [1., 1., 1., 1., 1., 1.],
                           [-1., -1., -1., -1., -1., -1.]])
        entry, exit_radius, present = first_solid_interval(values, radii)
        np.testing.assert_array_equal(present, [True, False, True])
        self.assertAlmostEqual(entry[0], .041)
        self.assertAlmostEqual(exit_radius[0], .0425)
        self.assertTrue(np.isinf(entry[1]))
        self.assertLess(exit_radius[1], 0.)
        self.assertAlmostEqual(exit_radius[2], .045)


if __name__ == '__main__':
    unittest.main()
