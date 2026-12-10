import unittest
import numpy as np
from recon.skin_smoothness import normal_variation, compare_maps, calibrated_allowances


class SkinSmoothnessTests(unittest.TestCase):
    def test_regional_noise_calibration_retains_stated_margin(self):
        p, f = self.grid()
        regions = {'face': np.ones(len(p), bool)}
        baseline = np.zeros(len(p))
        allowances, noise = calibrated_allowances(p, baseline, baseline, regions)
        self.assertEqual(allowances['face'], .75)
        allowances, noise = calibrated_allowances(p, baseline, baseline+.2, regions)
        self.assertAlmostEqual(allowances['face'], .95)
        self.assertFalse(compare_maps(p, baseline, baseline+1.1, regions,
                                      allowance_deg=allowances)['passGate'])

    def grid(self):
        x, y = np.meshgrid(np.linspace(-.03, .03, 81), np.linspace(-.03, .03, 81))
        p = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
        i = np.arange(80)[:, None]*81+np.arange(80)
        f = np.concatenate([np.stack([i, i+1, i+81], -1).reshape(-1, 3),
                            np.stack([i+1, i+82, i+81], -1).reshape(-1, 3)])
        return p, f

    def test_flat_and_rigid_transform_invariance(self):
        p, f = self.grid()
        v = normal_variation(p, f)
        self.assertLess(v.max(), 1e-9)
        q = p[:, [2, 0, 1]]+[1, 2, 3]
        np.testing.assert_allclose(normal_variation(q, f), v, atol=1e-9)

    def test_gate_rejects_ridge_and_terrace_and_accepts_same(self):
        p, f = self.grid()
        base = normal_variation(p, f)
        regions = {'middle': (abs(p[:, 0]) < .02)&(abs(p[:, 1]) < .02)}
        self.assertTrue(compare_maps(p, base, base, regions)['passGate'])
        for z in [.002*np.exp(-(p[:, 0]/.002)**2),
                  .002*np.tanh(p[:, 1]/.0015)]:
            q = p.copy()
            q[:, 2] = z
            result = compare_maps(p, base, normal_variation(q, f), regions)
            self.assertFalse(result['passGate'])
            self.assertGreater(result['worstRegionExcessDegrees'], .75)

    def test_fine_scale_map_detects_orange_peel(self):
        p, f = self.grid()
        q = p.copy()
        q[:, 2] = .0004*np.random.default_rng(71).normal(size=len(p))
        fine = normal_variation(q, f, fine_steps=0, coarse_steps=8)
        regions = {'middle': (abs(p[:, 0]) < .02)&(abs(p[:, 1]) < .02)}
        self.assertFalse(compare_maps(p, np.zeros(len(p)), fine, regions)['passGate'])
