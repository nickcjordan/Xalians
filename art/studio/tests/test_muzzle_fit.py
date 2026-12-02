"""Regression checks for fitted assembly symmetry, held parts and field evaluation."""
import copy
import unittest

import numpy as np

import parts
from recon.muzzle_fit import CachedField, SEED, apply, assembly, retained, tapered_notch, front_ray, hinge_warp
from recon.grid_warp import region_forward


class MuzzleFitTests(unittest.TestCase):
    def test_hinge_lowers_and_recedes_jaw_without_moving_eye_band(self):
        points = np.array([[0, -.25, .34], [.05, -.22, .44]])
        moved = region_forward(hinge_warp(), points)
        self.assertLess(moved[0, 2], points[0, 2])
        self.assertGreater(moved[0, 1], points[0, 1])
        np.testing.assert_array_equal(moved[1], points[1])

    def test_ray_hits_first_surface_and_rejects_missing_material(self):
        inst = parts.instances({'parts': [{'part': 'test', 'kind': 'mass',
            'params': {'center': [0, 0, 0], 'radii': [.01, .01, .01]}}]})
        self.assertAlmostEqual(front_ray(inst, 0, 0, -.03, .03), -.01, places=7)
        with self.assertRaises(ValueError):
            front_ray(inst, .02, 0, -.03, .03)

    def test_exact_operation_order(self):
        base = {'parts': [
            {'part': 'head', 'kind': 'mass', 'blend': .01,
             'params': {'center': [0, -.21, .40], 'radii': [.08, .07, .10]}},
            {'part': 'eyes', 'kind': 'mass', 'op': 'carve-after', 'blend': .003,
             'params': {'center': [.05, -.25, .44], 'radii': [.025, .02, .03]}}]}
        rng = np.random.default_rng(71)
        points = rng.uniform([-.05, -.29, .32], [.05, -.20, .42], (200, 3))
        cached = CachedField(base, points)(SEED)
        full = parts.union_at(parts.instances({'parts': base['parts']+assembly(SEED, False)}), points)
        np.testing.assert_allclose(cached, full, atol=1e-9)

    def test_symmetry(self):
        rng = np.random.default_rng(19)
        points = rng.uniform([-.06, -.30, .32], [.06, -.19, .42], (120, 3))
        inst = parts.instances({'parts': assembly(SEED)})
        np.testing.assert_allclose(parts.union_at(inst, points),
                                   parts.union_at(inst, points*[-1, 1, 1]), atol=1e-10)

    def test_jaw_support_reaches_backward_without_filling_above_lip(self):
        support = next(p for p in assembly(SEED) if p['kind'] == 'sweep'
                       and p['params'].get('up') == [0, 1, 0])
        controls = support['params']['points']
        middle = np.array(controls[len(controls)//2][:3])
        inst = parts.Instance(support)
        # Ten millimeters behind the spine is solid, six millimeters above is air.
        self.assertLess(inst.sdf([middle+[0, .010, 0]])[0], 0)
        self.assertGreater(inst.sdf([middle+[0, 0, .006]])[0], 0)

    def test_retained_head_and_eyes_are_not_mutated(self):
        base = {'parts': [{'part': 'head', 'kind': 'mass', 'params': {}},
                          {'part': 'eyes', 'kind': 'mass', 'params': {}},
                          {'part': 'mouth', 'kind': 'mass', 'params': {}},
                          {'part': 'nose', 'kind': 'mass', 'params': {}}]}
        before = copy.deepcopy(base)
        result = apply(base, {'values': SEED.tolist()})
        self.assertEqual(base, before)
        self.assertEqual(result['parts'][:2], before['parts'][:2])
        self.assertEqual(len(retained(base)['parts']), 3)

    def test_cavity_preserves_front_cover_and_widens_behind_it(self):
        d = tapered_notch(SEED, np.array([[.05, -.245, .374], [.05, -.225, .374],
                                         [-.05, -.225, .374], [.05, -.225, .410]]))
        self.assertGreater(d[0], 0)
        self.assertLess(d[1], 0)
        self.assertAlmostEqual(d[1], d[2])
        self.assertGreater(d[3], 0)


if __name__ == '__main__':
    unittest.main()
