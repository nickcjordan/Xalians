"""Mouth math and authored target regeneration, independent of Blender."""
import unittest

import numpy as np

from recon.closed_mouth import apply
from recon.mouth_corrective import jaw_transform, jaw_weights
from readiness.mouth_rig import inverse_jaw
from recon.mouth_surface import generate
from recon.mouth_tongue import split_jaw_weights, clearance_amount, clearance_weights
from recon.mouth_relaxed import relax


class MouthRigTests(unittest.TestCase):
    def test_transient_clearance_leaves_wide_smile_and_both_closed_targets_intact(self):
        for closure in [-1., 0., 1.]:
            for tension in np.linspace(0., 1., 11):
                self.assertEqual(clearance_amount(closure, tension), 0.)
        for closure in np.linspace(-1., 1., 41):
            self.assertEqual(clearance_amount(closure, 1.), 0.)
        self.assertEqual(clearance_amount(.5, 0.), 1.)

    def test_transient_clearance_holds_tongue_attachment_and_other_anatomy(self):
        p = np.array([[0., -.210, .351], [0., -.211, .351],
                      [0., -.215, .351], [0., -.250, .351]])
        edges = np.array([[0, 1], [1, 2], [2, 3]])
        labels = np.array([0, 1, 1, 1])
        weight = clearance_weights(p, edges, labels, ['mouth', 'tongue'])
        self.assertEqual(weight[0], 0.)
        self.assertEqual(weight[1], 0.)
        self.assertGreater(weight[2], 0.)
        self.assertEqual(weight[3], 0.)

    def test_relaxation_holds_remote_anatomy_and_does_not_mutate_tense(self):
        p = np.array([[0., -.27, .375], [0., -.28, .40], [.08, -.25, .36],
                      [0., -.16, .36], [0., -.25, .29]])
        before = p.copy()
        result = relax(p, {'retract': .002, 'depthCompression': .45})
        np.testing.assert_array_equal(p, before)
        np.testing.assert_array_equal(result[1:], before[1:])
        self.assertGreater(result[0, 1], p[0, 1])

    def test_relaxation_field_has_positive_jacobian_in_whole_support(self):
        x, y, z = np.meshgrid(np.linspace(-.065, .065, 17),
                              np.linspace(-.29, -.18, 23), np.linspace(.29, .40, 25))
        p = np.column_stack([x.ravel(), y.ravel(), z.ravel()])
        cfg = {'retract': .002, 'drop': .0015, 'chinDrop': -.0015,
               'lowerSetback': .001, 'depthCompression': .45, 'depthPlane': -.237, 'floor': .295}
        columns = []
        for axis in np.eye(3):
            columns.append((relax(p+axis*1e-7, cfg)-relax(p-axis*1e-7, cfg))/2e-7)
        jacobian = np.stack(columns, axis=2)
        self.assertGreater(np.linalg.det(jacobian).min(), .15)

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
               'cornerFairing': 5, 'chinFairing': 8, 'chinFairingPosed': True,
               'chinFairingCeiling': .365}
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
