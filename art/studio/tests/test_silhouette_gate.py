import unittest
import numpy as np
from recon.silhouette import compare_masks, head_triangles, clipped_volume, below_projected_eye


class SilhouetteGateTests(unittest.TestCase):
    def test_outward_translation_fails(self):
        a = np.zeros((60, 60), bool); a[10:40, 10:40] = True
        b = np.zeros_like(a); b[10:40, 16:46] = True
        m = compare_masks(a, b, .1)
        self.assertAlmostEqual(m['maximumOutwardMm'], .6)
        self.assertFalse(m['outwardPass'])

    def test_inward_change_is_allowed(self):
        a = np.zeros((60, 60), bool); a[10:40, 10:40] = True
        b = np.zeros_like(a); b[12:38, 12:38] = True
        m = compare_masks(a, b, .1)
        self.assertEqual(m['maximumOutwardMm'], 0)
        self.assertLess(m['areaChangePercent'], 0)
        self.assertTrue(m['outwardPass'])

    def test_clipped_cube_has_exact_closed_volume(self):
        p = np.array([[x, y, z] for z in [0, 1.] for y in [0, 1.] for x in [0, 1.]])
        f = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4],
                      [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
        t = head_triangles(p, f, .8, .2, .7)
        self.assertAlmostEqual(clipped_volume(t, .8, .2, .7), .42, places=10)

    def test_board_eye_line_uses_camera_projection(self):
        camera = dict(offset=[0, -1, 1], target=[0, 0, 0], orthoScale=2.)
        a = np.ones((100, 100), bool)
        result = below_projected_eye(a, camera, eye=[0, -.5, .5])
        self.assertFalse(result[49].any())
        self.assertTrue(result[50].all())
