"""The fitted fall meets geometric constraints without a hidden secondary lobe."""
import unittest
import numpy as np
from recon.bernstein_fall import fall_problem, feasible_controls, smooth_controls, evaluate


class BernsteinFallTests(unittest.TestCase):
    def test_concave_wider_fall_has_exact_end_and_half_height(self):
        problem = fall_problem(50, 9.298339, 5.025, 0., -.48662462, -.05723146)
        controls = smooth_controls(problem)
        np.testing.assert_allclose(problem['equality']@controls, problem['target'], atol=1e-7)
        self.assertLess(np.max(np.diff(controls)), 1e-7)
        self.assertLess(np.max(np.diff(controls, n=2)), 1e-7)
        self.assertAlmostEqual(float(evaluate(controls, 5.025/9.298339)), 1.4, places=6)

    def test_narrow_width_conflict_is_reported_instead_of_adding_a_shelf(self):
        problem = fall_problem(50, 9.298339, 3., 0., -.48662462, -.05723146)
        self.assertIsNone(feasible_controls(problem))
        with self.assertRaisesRegex(ValueError, 'Width and endpoint'):
            smooth_controls(problem)

    def test_late_tail_join_preserves_narrow_width_and_one_speed_peak(self):
        problem = fall_problem(20, 15., 3., .12, -.04, .006, peak_control=2)
        controls = smooth_controls(problem)
        np.testing.assert_allclose(problem['equality']@controls, problem['target'], atol=1e-7)
        self.assertLess(np.max(problem['shape']@controls), 1e-7)
        self.assertAlmostEqual(float(evaluate(controls, .2)), 1.4, places=6)
