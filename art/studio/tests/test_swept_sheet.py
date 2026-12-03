import unittest

import numpy as np

from recon.swept_sheet import bezier_sheet, replace_sheet


class SweptSheetTests(unittest.TestCase):
    def test_attached_boundaries_and_tangents_are_preserved(self):
        u = np.linspace(-1., 1., 7)
        controls = np.array([np.stack([np.full_like(u, x), u, np.full_like(u, z)], axis=-1)
                             for x, z in [(0., 0.), (0., 1.), (1., 1.), (1., 0.)]])
        np.testing.assert_allclose(bezier_sheet(controls, u, 0.), controls[0])
        np.testing.assert_allclose(bezier_sheet(controls, u, 1.), controls[3])
        h = 1e-6
        tangent = (bezier_sheet(controls, u, h)-bezier_sheet(controls, u, 0.))/h
        np.testing.assert_allclose(tangent, 3.*(controls[1]-controls[0]), atol=4e-6)
        midpoint = bezier_sheet(controls, 0., .5)
        np.testing.assert_allclose(midpoint, [.5, 0., .75])

    def test_sheet_offset_and_zero_coverage_hold(self):
        axis = np.linspace(-.04, .04, 17)
        y, z = np.meshgrid(axis, axis, indexing='ij')
        samples = np.stack([np.zeros(y.size), y.ravel(), z.ravel()], axis=-1)
        values = np.full((17, 17, 17), .07, np.float32)
        weight = np.ones_like(values)
        weight[:3] = 0.
        out = replace_sheet(values, np.full(3, -.04), .005, samples, .01, weight)
        np.testing.assert_array_equal(out[:3], values[:3])
        self.assertAlmostEqual(float(out[8, 8, 8]), -.01, places=7)
        self.assertAlmostEqual(float(out[12, 8, 8]), .01, places=7)

    def test_invalid_coverage_and_controls_are_rejected(self):
        with self.assertRaises(ValueError):
            bezier_sheet(np.zeros((3, 4, 3)), 0., .5)
        with self.assertRaises(ValueError):
            replace_sheet(np.zeros((3, 3, 3)), np.zeros(3), .01,
                          np.zeros((1, 3)), .01, np.ones((2, 2, 2)))
