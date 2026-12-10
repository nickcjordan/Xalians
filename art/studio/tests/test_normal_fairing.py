import unittest
from types import SimpleNamespace
from unittest.mock import patch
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
        rng = np.random.default_rng(73)
        # Avoid the undefined angle derivative at exactly coincident normals.
        p[:, 2] += .001*rng.normal(size=len(p))
        direction = rng.normal(size=p.shape)
        h = 1e-6
        for fine, coarse in [(8, 128), (0, 8)]:
            with self.subTest(fine=fine, coarse=coarse):
                obj = NormalVariationObjective(f, len(p), np.zeros(len(p), int),
                                               np.zeros(len(p)), 0., fine, coarse)
                value, gradient = obj.value_gradient(p)
                numerical = (obj.value_gradient(p+h*direction)[0]-obj.value_gradient(p-h*direction)[0])/(2*h)
                self.assertAlmostEqual(float(np.sum(gradient*direction)), numerical, places=7)

    def test_fine_scale_solve_reduces_grain_with_exact_border_hold(self):
        p, f = self.grid()
        p[:, 2] += .04*np.sin(p[:, 0]*2)*np.cos(p[:, 1]*2)
        support = ((abs(p[:, 0]) < 8)&(abs(p[:, 1]) < 8)).astype(float)
        n = np.tile([0., 0., 1.], (len(p), 1))
        cells = np.zeros(len(p), int)
        baseline = np.zeros(len(p))
        obj = NormalVariationObjective(f, len(p), cells, baseline, 0., 0, 8)
        q, report = bounded_normal_fairing(p, f, n, support, cells, baseline,
                                           .2, 0., 25, smoothing_steps=0, fine=0, coarse=8)
        self.assertLess(obj.value_gradient(q)[0], obj.value_gradient(p)[0])
        np.testing.assert_array_equal(q[support == 0], p[support == 0])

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

    def test_joint_scales_reduce_both_losses(self):
        p, f = self.grid()
        p[:, 2] += .04*np.sin(p[:, 0]*2)*np.cos(p[:, 1]*2)
        support = ((abs(p[:, 0]) < 8)&(abs(p[:, 1]) < 8)).astype(float)
        n = np.tile([0., 0., 1.], (len(p), 1))
        cells = np.zeros(len(p), int)
        baseline = np.zeros(len(p))
        meso = NormalVariationObjective(f, len(p), cells, baseline, 0., 8, 128)
        fine = NormalVariationObjective(f, len(p), cells, baseline, 0., 0, 8)
        q, _ = bounded_normal_fairing(p, f, n, support, cells, baseline,
                                      .2, 0., 40, smoothing_steps=0,
                                      additional_scales=[dict(fine=0, coarse=8, baseline=baseline)])
        self.assertLess(meso.value_gradient(q)[0], meso.value_gradient(p)[0])
        self.assertLess(fine.value_gradient(q)[0], fine.value_gradient(p)[0])
        np.testing.assert_array_equal(q[support == 0], p[support == 0])

    def test_joint_scales_retain_the_control_vector_motion_cost(self):
        p, f = self.grid()
        support = np.ones(len(p))
        n = np.tile([0., 0., 1.], (len(p), 1))
        cells = np.zeros(len(p), int)
        baseline = np.zeros(len(p))

        def inspect(evaluate, initial, **kwargs):
            controls = np.linspace(-.11, .09, len(initial))
            loss, gradient = evaluate(controls)
            self.assertAlmostEqual(loss, 1e-8*np.mean(controls**2), places=18)
            np.testing.assert_allclose(gradient, 2e-8*controls/len(controls),
                                       rtol=1e-12, atol=1e-20)
            return SimpleNamespace(x=controls, nit=1, success=True,
                                   message='Checked motion cost', fun=loss)

        with patch.object(NormalVariationObjective, 'value_gradient',
                          lambda self, points: (0., np.zeros_like(points))), \
                patch('scipy.optimize.minimize', inspect):
            bounded_normal_fairing(p, f, n, support, cells, baseline,
                                    additional_scales=[dict(fine=0, coarse=8, baseline=baseline)])
