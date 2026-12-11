"""The internal roof split has compact support and opposite center sides."""
import unittest
import numpy as np
from readiness.hypnopet_motion_clearance import roof_delta


class RoofClearanceTests(unittest.TestCase):
    def test_duplicate_center_vertices_follow_their_own_surface_side(self):
        p = np.array([[0., -.213, .383], [-.001, -.213, .383],
                      [0., -.213, .383], [.001, -.213, .383],
                      [0., -.27, .38], [.05, -.213, .383]])
        edges = np.array([[0, 1], [2, 3], [1, 4], [3, 5]])
        delta = roof_delta(p, edges)
        self.assertLess(delta[0, 0], 0.)
        self.assertGreater(delta[2, 0], 0.)
        self.assertLessEqual(abs(delta).max(), .00005)
        np.testing.assert_array_equal(delta[:, 1:], 0.)
        np.testing.assert_array_equal(delta[4:], 0.)


if __name__ == '__main__':
    unittest.main()
