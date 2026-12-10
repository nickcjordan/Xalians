"""A single rising extrusion stays connected and retains its front section."""
import unittest
import numpy as np
from parts import stencil


class StencilDepthLiftTests(unittest.TestCase):
    def setUp(self):
        self.params = dict(plane='xz', outline=[[-1, -1], [1, -1], [1, 1], [-1, 1]],
                           depth=[-2, 2], round=0.)

    def test_lift_moves_the_rear_section_without_a_second_cavity(self):
        params = dict(self.params, depthLift=[[-1., 0.], [1., 1.]])
        points = np.array([[0, -1, 0], [0, 1, 1], [0, 1, -.5], [0, 0, .5]])
        actual = stencil.sdf(params, points)
        np.testing.assert_allclose(actual[[0, 1, 3]], [-1, -1, -1])
        self.assertGreater(actual[2], 0.)
        lo, hi = stencil.bounds(params)
        np.testing.assert_array_equal(lo, [-1, -2, -1])
        np.testing.assert_array_equal(hi, [1, 2, 2])

    def test_zero_lift_preserves_the_original_field(self):
        points = np.array([[.2, -.3, .4], [1.2, .1, -.3]])
        np.testing.assert_array_equal(stencil.sdf(self.params, points),
            stencil.sdf(dict(self.params, depthLift=[[-1, 0], [1, 0]]), points))

    def test_roof_only_lift_preserves_the_floor_and_cannot_fold(self):
        params = dict(self.params, depthLift=[[-1, 0], [1, .2]], depthLiftRange=[0, 1])
        points = np.array([[0, 1, -.8], [0, 1, 1.2]])
        self.assertAlmostEqual(stencil.sdf(params, points)[0], -.2)
        self.assertAlmostEqual(stencil.sdf(params, points)[1], 0., places=12)
        lo, hi = stencil.bounds(params)
        self.assertEqual(lo[2], -1.)
        self.assertEqual(hi[2], 1.2)
        with self.assertRaises(ValueError):
            stencil.bounds(dict(params, depthLiftRange=[0, .1]))
        with self.assertRaises(ValueError):
            stencil.sdf(dict(self.params, depthLiftRange=[0, 1]), points)

    def test_invalid_profiles_are_rejected(self):
        for profile in [[[0, 1]], [[1, 0], [0, 1]], [[0, 0], [1, float('nan')]]]:
            with self.assertRaises(ValueError):
                stencil.bounds(dict(self.params, depthLift=profile))
