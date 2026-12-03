import unittest

import numpy as np

from recon.fitted_blade import connected_blade, fit_sheet, replace_blade, sheet_points, smoothstep


class FittedBladeTests(unittest.TestCase):
    def test_low_order_fit_removes_section_waves(self):
        rng = np.random.default_rng(19)
        sections = []
        for t in np.linspace(.05, 1., 32):
            u = np.linspace(-1., 1., 51)
            points = np.stack([.15+.1*t+.02*np.sqrt(t)*u*u,
                               .02-.03*t+.04*np.sqrt(t)*u], axis=1)
            points += rng.normal(0., .0008, points.shape)
            sections.append({'z': .1+.4*t, 'u': u, 'points': points})
        fit = fit_sheet(sections, .1, .5, degree=(2, 2))
        u, t = np.meshgrid(np.linspace(-1., 1., 25), np.linspace(.05, 1., 25))
        expected = np.stack([.15+.1*t+.02*np.sqrt(t)*u*u,
                             .02-.03*t+.04*np.sqrt(t)*u, .1+.4*t], axis=-1)
        self.assertLess(float(np.sqrt(np.mean((sheet_points(fit, u, t)-expected)**2))), .00012)

    def test_detached_component_does_not_select_neighbor(self):
        a = np.ones((12, 12, 12))
        a[2:4, 2:4, 1:10] = -1
        a[7:9, 2:4, 1:10] = -1
        a[2:9, 2:4, 9] = -1
        mask = connected_blade(a, np.zeros(3), 1., [2, 2, 2], 7.)
        self.assertEqual(int(mask.sum()), 28)
        self.assertFalse(mask[7, 2, 2])

    def test_root_and_unrelated_solid_stay_bitwise_held(self):
        v = .004
        shape = (30, 30, 30)
        o = np.array([-.06, -.06, 0.])
        x, y, z = np.meshgrid(*[o[i]+v*np.arange(shape[i]) for i in range(3)], indexing='ij')
        blade = np.sqrt(x*x+(y-.024)**2)-.008
        neighbor = np.sqrt(x*x+(y+.024)**2)-.008
        a = np.minimum(blade, neighbor).astype(np.float32)
        mask = (blade < 0) & (z < .10)
        fit = {'tip': .01, 'top': .115, 'terms': [(0, 0), (0, 1)],
               'coefficients': [[0., .024], [.02, 0.]]}
        out, weight = replace_blade(a, mask, o, v, fit, .006, .06, .09, spacing=.002)
        self.assertTrue(np.array_equal(a[z >= .09], out[z >= .09]))
        self.assertTrue(np.array_equal(a[neighbor < .003], out[neighbor < .003]))
        self.assertTrue(np.any(a != out))
        self.assertTrue(np.array_equal(a[weight == 0], out[weight == 0]))

    def test_taper_converges_to_one_rounded_tip(self):
        fit = {'tip': .01, 'top': .4, 'terms': [(0, 0), (0, 1)],
               'coefficients': [[.2, .02], [.02, .06]]}
        tips = sheet_points(fit, np.linspace(-1, 1, 20), 0.)
        self.assertTrue(np.allclose(tips, [.2, .02, .01]))
        self.assertTrue(np.array_equal(smoothstep(np.array([-1., 0., 1., 2.])), [0., 0., 1., 1.]))
