"""Closed numerical slivers can be removed without hiding material defects."""
import unittest
import numpy as np
from parts.mesh_cleanup import prune_closed_slivers


class MeshCleanupTests(unittest.TestCase):
    def setUp(self):
        self.tetra = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])
        self.faces = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]

    def test_removes_only_small_closed_component_and_preserves_retained_geometry(self):
        points = np.vstack([self.tetra*.01, self.tetra*.0001+[.02, 0, 0]])
        faces = self.faces+[tuple(i+4 for i in face) for face in self.faces]
        actual, retained, report = prune_closed_slivers(points, faces, 16, .001)
        np.testing.assert_array_equal(actual, points[:4])
        self.assertEqual(retained, self.faces)
        self.assertEqual(report['removedVertices'], 4)
        self.assertEqual(report['retainedComponents'], 1)

    def test_open_piece_and_large_closed_piece_remain_for_topology_gate(self):
        points = np.vstack([self.tetra*.01, self.tetra*.0001+[.02, 0, 0], self.tetra*.005+[.03, 0, 0]])
        faces = self.faces+[(4, 5, 6)]+[tuple(i+8 for i in face) for face in self.faces]
        actual, retained, report = prune_closed_slivers(points, faces, 16, .001)
        np.testing.assert_array_equal(actual, points)
        self.assertEqual(retained, faces)
        self.assertEqual(report['removedVertices'], 0)

    def test_largest_component_is_retained_even_with_permissive_limits(self):
        actual, retained, report = prune_closed_slivers(self.tetra*.0001, self.faces, 100, 1.)
        np.testing.assert_array_equal(actual, self.tetra*.0001)
        self.assertEqual(retained, self.faces)
        self.assertEqual(report['retainedComponents'], 1)
