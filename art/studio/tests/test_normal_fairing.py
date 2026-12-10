import unittest
import numpy as np
from recon.normal_fairing import NormalVariationObjective, bounded_normal_fairing
from recon.skin_smoothness import normal_variation


class NormalFairingTests(unittest.TestCase):
    def test_empty_support_is_an_exact_hold(self):
        p, f = self.grid()
        q, report = bounded_normal_fairing(p, f, p, np.zeros(len(p)),
                                           np.zeros(len(p), int), np.zeros(len(p)))
        np.testing.assert_array_equal(q, p)
        self.assertEqual(report['iterations'], 0)

    def grid(self):
        x, y = np.meshgrid(np.linspace(-10, 10, 17), np.linspace(-10, 10, 17))
        p = np.c_[x.ravel(), y.ravel(), np.exp(-(x.ravel()/2)**2)]
        i = np.arange(16)[:, None]*17+np.arange(16)
        f = np.concatenate([np.stack([i, i+1, i+17], -1).reshape(-1, 3),
                            np.stack([i+1, i+18, i+17], -1).reshape(-1, 3)])
        return p, f

    def test_analytic_gradient_matches_finite_differences(self):
        p, f = self.grid()
        obj = NormalVariationObjective(f, len(p), np.zeros(len(p), int), np.zeros(len(p)), 0.)
        value, gradient = obj.value_gradient(p)
        rng = np.random.default_rng(73)
        direction = rng.normal(size=p.shape)
        h = 1e-5
        numerical = (obj.value_gradient(p+h*direction)[0]-obj.value_gradient(p-h*direction)[0])/(2*h)
        self.assertAlmostEqual(float(np.sum(gradient*direction)), numerical, places=7)

    def test_bounded_solve_reduces_ridge_without_moving_held_border(self):
        p, f = self.grid()
        support = ((abs(p[:, 0]) < 8)&(abs(p[:, 1]) < 8)).astype(float)
        n = np.tile([0., 0., 1.], (len(p), 1))
        cells = np.zeros(len(p), int)
        baseline = np.zeros(len(p))
        obj = NormalVariationObjective(f, len(p), cells, baseline, 0.)
        q, report = bounded_normal_fairing(p, f, n, support, cells, baseline, .2, 0., 25)
        self.assertLess(obj.value_gradient(q)[0], obj.value_gradient(p)[0])
        np.testing.assert_array_equal(q[support == 0], p[support == 0])
        self.assertLessEqual(np.linalg.norm(q-p, axis=1).max(), .20000001)
