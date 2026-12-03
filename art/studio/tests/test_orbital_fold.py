"""The stationary orbital fold preserves native skin and moving lid clearance."""
import unittest

import numpy as np

from recon.orbital_fold import fold_field, discard_unfused_additions


class OrbitalFoldTests(unittest.TestCase):
    def setUp(self):
        self.config = {'eyeCenter': [.043, -.199, .436],
                       'phi': np.linspace(0, 2*np.pi, 65, endpoint=False).tolist(),
                       'openingRadii': [.029]*65, 'openingAdvance': .0004,
                       'innerRadius': .0438, 'outerRadius': .047,
                       'width': .010, 'edgeBlend': .0014, 'skinBlend': .003,
                       'outerFade': [.005, .011], 'radialFade': [.052, .057],
                       'holdBelow': .397, 'lowerFade': .005,
                       'holdAbove': .483, 'upperFade': .004}

    def test_union_is_additive_and_clears_the_rotating_lips(self):
        rng = np.random.default_rng(438)
        direction = rng.normal(size=(20000, 3))
        direction /= np.linalg.norm(direction, axis=1)[:, None]
        radius = rng.uniform(.037, .055, len(direction))
        points = direction*radius[:, None]+self.config['eyeCenter']
        native = rng.uniform(-.005, .005, len(points))
        result, _ = fold_field(points, native, self.config)
        self.assertTrue(np.all(result <= native))
        empty = np.full(len(points), .1)
        added, _ = fold_field(points, empty, self.config)
        self.assertTrue(np.all(added[radius < .0437] >= 0.))
        self.assertTrue(np.any(added < 0.))
        positive_native = np.full(len(points), .0001)
        fused, _ = fold_field(points, positive_native, self.config)
        self.assertTrue(np.all(fused[radius < .0437] >= 0.))

    def test_opening_protected_anatomy_and_mirror(self):
        center = np.asarray(self.config['eyeCenter'])
        points = center+np.array([[0, -.046, 0], [.030, -.035, 0],
                                  [.012, -.030, -.050], [.012, -.030, .055]])
        native = np.full(len(points), .01)
        result, _ = fold_field(points, native, self.config)
        self.assertEqual(result[0], native[0])
        np.testing.assert_array_equal(result[2:], native[2:])
        reflected, _ = fold_field(points*[-1, 1, 1], native, self.config)
        np.testing.assert_array_equal(result, reflected)

    def test_fillet_has_no_standalone_ring_and_cannot_cross_underside(self):
        config = dict(self.config, filletOnly=True, filletRadius=.003,
                      restoreInnerField=True, outerFade=[.010, .014],
                      backFade=[.020, .012])
        rng = np.random.default_rng(439)
        points = rng.uniform([.005, -.25, .395], [.095, -.17, .48], (20000, 3))
        radius = np.linalg.norm(points-config['eyeCenter'], axis=1)
        empty = np.full(len(points), .1)
        result, _ = fold_field(points, empty, config)
        self.assertTrue(np.all(result >= 0.))
        native = .2*(radius-.043)
        result, _ = fold_field(points, native, config)
        self.assertTrue(np.all(result <= native))
        inside = (radius < config['innerRadius']) & (native > 0)
        self.assertGreater(inside.sum(), 0)
        np.testing.assert_array_equal(result[inside], native[inside])
        self.assertTrue(np.any((native > 0) & (result < 0)))

    def test_only_new_disconnected_material_is_removed(self):
        native = np.ones((9, 9, 9))
        native[2:4, 2:4, 2:4] = -1.
        added = native.copy()
        added[4, 2:4, 2:4] = -1.
        added[7, 7, 7] = -1.
        result, count = discard_unfused_additions(added, native)
        self.assertEqual(count, 1)
        self.assertEqual(result[7, 7, 7], native[7, 7, 7])
        np.testing.assert_array_equal(result[2:5, 2:4, 2:4], added[2:5, 2:4, 2:4])


if __name__ == '__main__':
    unittest.main()


