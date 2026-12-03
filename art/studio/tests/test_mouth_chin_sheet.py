"""Section measurements must distinguish the nose, lip pad, chin and tongue."""
import unittest

import numpy as np

from readiness.mouth_chin_sheet import landmarks, section


class MouthChinSheetTests(unittest.TestCase):
    def test_measurement_excludes_nose_and_tongue_proxies(self):
        points = np.array([[0, -.273, .389], [0, -.273, .390],
                           [0, -.255, .342], [0, -.254, .343],
                           [0, -.290, .388], [0, -.289, .389],
                           [0, -.280, .350], [0, -.279, .351]])
        result = landmarks(points.reshape(-1, 2, 3), np.array([0, 0, 1, 1, 2, 2, 3, 3]), 0, 3)
        self.assertAlmostEqual(result['chinSetbackMm'], 18.)
        self.assertEqual(result['upperLipPad'], points[0].tolist())
        self.assertEqual(result['chin'], points[2].tolist())

    def test_cut_uses_interpolated_surface_and_crossing_provenance(self):
        p = np.array([[-1, -.270, .380], [1, -.274, .390], [1, -.260, .360]])
        seg, parts, labs = section(p, np.array([[0, 1, 2]]), np.array([0, 0, 3]), 3)
        np.testing.assert_allclose(seg, [[[0, -.272, .385], [0, -.265, .370]]])
        np.testing.assert_array_equal(parts, [3])
        np.testing.assert_array_equal(labs, [0, 3])

    def test_plane_through_vertex_is_not_dropped(self):
        p = np.array([[0, -.27, .38], [-1, -.26, .36], [1, -.25, .35]])
        seg, _, _ = section(p, np.array([[0, 1, 2]]), np.zeros(3, int), 3)
        self.assertEqual(seg.shape, (1, 2, 3))
        np.testing.assert_allclose(seg[:, :, 0], 0.)


if __name__ == '__main__':
    unittest.main()
