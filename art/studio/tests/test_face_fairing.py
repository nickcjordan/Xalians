"""Physical fairing checks independent of a creature-specific mask."""
import unittest
import numpy as np
from recon.face_fairing import fair_depth, graph_mean_curvature


class FaceFairingTests(unittest.TestCase):
    def test_held_samples_are_exact_and_an_affine_plane_does_not_move(self):
        x,z = np.mgrid[-15:16, -15:16]
        depth = .2*x+.3*z+4
        free = (x*x+z*z) < 100
        actual = fair_depth(depth, free, 1., 6.)
        np.testing.assert_array_equal(actual[~free], depth[~free])
        np.testing.assert_allclose(actual, depth, atol=1e-11)

    def test_shared_field_removes_an_interior_ring_without_changing_held_core(self):
        x,z = np.mgrid[-30:31, -30:31]
        r = np.hypot(x,z)
        depth = -.02*(x*x+z*z)+2*np.exp(-((r-12)/1.3)**2)
        free = (r > 6)&(r < 25)
        actual = fair_depth(depth, free, 1., 10.)
        np.testing.assert_array_equal(actual[~free], depth[~free])
        self.assertLess(np.max(abs(actual[r > 7]+.02*(x*x+z*z)[r > 7])), .2)

    def test_plane_has_zero_mean_curvature(self):
        x,z = np.mgrid[-20:21, -20:21]
        h = graph_mean_curvature(.2*x+.3*z, 1.)
        self.assertLess(abs(h[6:-6,6:-6]).max(), 1e-12)
