"""Mouth math and authored target regeneration, independent of Blender."""
import unittest

import numpy as np

from recon.closed_mouth import apply
from recon.mouth_corrective import jaw_transform, jaw_weights
from readiness.mouth_rig import inverse_jaw
from recon.mouth_surface import generate
from recon.mouth_tongue import split_jaw_weights


class MouthRigTests(unittest.TestCase):
    def test_tongue_bones_preserve_total_jaw_weight_and_do_not_own_lips(self):
        p = np.array([[0., -.213, .364], [0., -.243, .351], [0., -.243, .380]])
        jaw = np.array([.5, 1., 0.])
        first, second = split_jaw_weights(p, jaw, np.array([True, True, False]))
        np.testing.assert_array_equal(first+second, jaw)
        self.assertEqual(first[0], .5)
        self.assertAlmostEqual(second[1], 1.)
        self.assertEqual(first[2]+second[2], 0.)

    def test_regeneration_is_independent_of_vertex_numbering(self):
        x, z = np.meshgrid(np.linspace(-.035, .035, 11), np.linspace(.335, .390, 11))
        p = np.column_stack([x.ravel(), -.25+.02*(x.ravel()/.035)**2, z.ravel()])
        edges = np.array([[i, i+d] for i in range(len(p)) for d in [1, 11]
                          if i+d < len(p) and (d == 11 or i//11 == (i+d)//11)])
        labels = np.zeros(len(p), int)
        labels[(abs(p[:, 0]) < .015) & (p[:, 2] < .355)] = 1
        labels[(abs(p[:, 0]) < .010) & (p[:, 2] > .385)] = 2
        cfg = {'method': 'contours', 'surfaceFairing': 12, 'tongueDrop': .002,
               'cornerFairing': 5}
        expected = generate(p, edges, labels, ['mouth', 'tongue', 'nose'], cfg)
        order = np.random.default_rng(27).permutation(len(p))
        inverse = np.argsort(order)
        actual = generate(p[order], inverse[edges], labels[order], ['mouth', 'tongue', 'nose'], cfg)
        np.testing.assert_allclose(actual[inverse], expected, atol=1e-12)
        np.testing.assert_array_equal(expected[labels == 2], p[labels == 2])

    def test_compensation_inverts_partial_jaw_weights(self):
        points = np.array([[0., -.254, z] for z in np.linspace(.310, .395, 100)])
        weights = jaw_weights(points, {})
        for degrees in [-12., 0., 15.]:
            posed = jaw_transform(points, degrees)
            np.testing.assert_allclose(inverse_jaw(posed, weights, degrees), points, atol=1e-12)

    def test_jaw_does_not_move_nose_eyes_or_distant_anatomy(self):
        points = np.array([[0., -.28, .40], [.043, -.199, .436], [0., .20, .25], [.1, -.23, .35]])
        np.testing.assert_array_equal(jaw_transform(points, -12.), points)

    def test_closed_target_is_additive_recipe_without_mutating_standby(self):
        source = {'parts': [{'part': 'head', 'kind': 'mass'}]}
        result = apply(source)
        self.assertEqual(source, {'parts': [{'part': 'head', 'kind': 'mass'}]})
        self.assertEqual([p['role'] for p in result['parts'][1:]],
                         ['closed-mouth-fill', 'closed-mouth-corners', 'closed-mouth-backing', 'closed-mouth-line'])
        self.assertEqual(result, apply(source))


if __name__ == '__main__':
    unittest.main()
