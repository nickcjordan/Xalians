import unittest
import numpy as np
from recon.eye_variants import surface_variant, relaxed_motion, relaxed_skin


class EyeVariantsTest(unittest.TestCase):
    def test_mirrored_seat_and_remote_holds(self):
        c = np.array([.0413, -.2083, .4358])
        p = np.array([c+[0, -.0425, 0], c+[.004, -.042, .005],
                      [0, -.28, .4], [.04, -.24, .35], [.2, -.1, .5]])
        p = np.vstack([p, p*np.array([-1, 1, 1])])
        q, w = surface_variant(p, c, [0, -1, 0], 'A', .002)
        np.testing.assert_allclose(q[0]-p[0], [0, .002, 0])
        np.testing.assert_array_equal(q[[2, 3, 4]], p[[2, 3, 4]])
        np.testing.assert_allclose(q[5:], q[:5]*[-1, 1, 1])

    def test_size_center_and_ratio(self):
        c = np.array([.0413, -.2083, .4358])
        p = c+np.array([[0, -.0425, 0], [.02, -.035, .01]])
        q, _ = surface_variant(p, c, [0, -1, 0], 'B', .1)
        np.testing.assert_allclose(q-c, (p-c)*.9)

    def test_relaxation_keeps_closed_seam(self):
        original = dict(profile=[[-1, 1., 0.], [1, .8, .1]])
        result = relaxed_motion(original, .2)
        np.testing.assert_allclose(np.array(result['profile'])[:, 1], [.8, .66])
        np.testing.assert_array_equal(np.array(result['profile'])[:, 2], [0, .1])
        self.assertEqual(original['profile'][0][1], 1.)

    def test_anterior_relaxation_holds_rear_skull(self):
        c = np.array([.0413, -.2083, .4358])
        p = c+np.array([[0, .020, .030], [0, -.030, .020]])
        upper = dict(axis=[1, 0, 0], forward=[0, -1, 0], up=[0, 0, 1],
                     profile=[[-.06, .8, 0], [.06, .8, 0]])
        lower = dict(upper, profile=[[-.06, -.8, 0], [.06, -.8, 0]])
        q, _ = relaxed_skin(p, c, [upper, lower], .2, .05, anterior_only=True)
        np.testing.assert_array_equal(q[0], p[0])
        self.assertGreater(np.linalg.norm(q[1]-p[1]), .001)
