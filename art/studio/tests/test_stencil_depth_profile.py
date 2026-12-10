"""Tapered cavity caps preserve independent roof and lower-lip widths."""
import unittest
import numpy as np
from parts import stencil


class StencilDepthProfileTests(unittest.TestCase):
    def setUp(self):
        self.params = dict(plane='yz', outline=[[-2., -2.], [2., -2.], [2., 2.], [-2., 2.]],
                           depth=[-.4, .4], round=0.)

    def test_constant_profile_preserves_existing_stencil(self):
        points = np.array([[.3, 0., -.5], [.6, 0., .5], [0., 2.2, 0.]])
        expected = stencil.sdf(self.params, points)
        actual = stencil.sdf(dict(self.params, depthProfile=[[-1., -.4, .4], [1., -.4, .4]]), points)
        np.testing.assert_allclose(actual, expected)

    def test_roof_can_widen_without_widening_lower_lip(self):
        params = dict(self.params, depthProfile=[[-1., -.3, .3], [1., -.7, .7]])
        points = np.array([[.5, 0., -1.], [.5, 0., 1.]])
        values = stencil.sdf(params, points)
        self.assertGreater(values[0], 0.)
        self.assertLess(values[1], 0.)
        lo, hi = stencil.bounds(params)
        self.assertAlmostEqual(lo[0], -.7)
        self.assertAlmostEqual(hi[0], .7)

    def test_invalid_caps_are_rejected_before_meshing(self):
        for profile in ([[0., -.3, .3]], [[0., -.3, .3], [0., -.4, .4]],
                        [[0., .3, -.3], [1., -.4, .4]]):
            with self.assertRaises(ValueError):
                stencil.bounds(dict(self.params, depthProfile=profile))
