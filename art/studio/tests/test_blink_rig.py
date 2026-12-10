"""Approved blink frames compose with a head turn without altering the rest mesh."""
import unittest
import numpy as np

from readiness.blink_rig import lid_target, profile_handedness
from readiness.weight_rules import rigid_head_weights, weight_batches, authored_jaw_weights, jaw_ownership
from recon.eyelids import section_lid_motion, rotate_lid
from readiness.mouth_rig import inverse_jaw


class BlinkRigTests(unittest.TestCase):
    def test_wide_closing_fade_keeps_lower_corner_section_in_order(self):
        z = np.linspace(.346, .386, 300)
        points = np.column_stack([np.full_like(z, .027), np.full_like(z, -.237), z])
        weights = jaw_ownership(points, {'jawHalfWidth': .045, 'jawSideFade': .025, 'jawRamp': .028})
        # The inverse of a 12 degree opening is the bounded closing transform.
        closed = inverse_jaw(points, weights, 12)
        self.assertTrue(np.all(np.diff(closed[:, 2]) > 0))

    def test_authored_jaw_preserves_nose_and_upper_lip_head_ownership(self):
        points = np.array([[0, -.275, .399], [0, -.267, .380], [0, -.247, .350], [.15, 0, .25]])
        weights = np.array([[1, 0, 0], [.5, .5, 0], [.5, .5, 0], [.25, .25, .5]])
        result = authored_jaw_weights(points, weights, ['head', 'jaw', 'neck'],
                                      [[-.08, .08], [-.4, -.165], [.29, .415]])
        np.testing.assert_allclose(result[:2], [[1, 0, 0], [1, 0, 0]])
        self.assertGreater(result[2, 1], .9)
        np.testing.assert_allclose(result.sum(1), 1)
        np.testing.assert_array_equal(result[3], weights[3])

    def test_weight_batches_keep_vertex_identity_and_stored_precision(self):
        column = np.array([.32559, 0, .10002, .32561, .00001, .99999, .1])
        for precision in [1000, 10000, None]:
            recovered = np.zeros_like(column)
            for value, indices in weight_batches(column, precision):
                recovered[indices] = value
            expected = np.round(column*precision)/precision if precision else column
            np.testing.assert_array_equal(recovered, expected)
        self.assertEqual(list(weight_batches(np.zeros(10))), [])

    def test_mirrored_profile_rotation_matches_latitude_motion(self):
        for sign in [-1, 1]:
            motion = {'axis': [sign, 0, 0], 'forward': [0, -1, 0], 'up': [0, 0, 1],
                      'profile': [[-.05, .8, .1], [.05, .6, .1]]}
            points = np.array([[.01, -.025, .02], [-.01, -.025, -.02]])
            for amount in [.25, .5, 1]:
                expected = section_lid_motion(points, [0, 0, 0], motion, amount)
                h = points@np.asarray(motion['axis'])
                profile = np.array(motion['profile'])
                delta = np.interp(h, profile[:, 0], profile[:, 2]-profile[:, 1])
                result = np.vstack([rotate_lid(p[None], [0, 0, 0], motion['axis'],
                                              np.degrees(d)*profile_handedness(motion), amount)[0]
                                    for p, d in zip(points, delta)])
                np.testing.assert_allclose(result, expected)

    def test_section_blink_uses_authored_pivot_despite_offset_object_origin(self):
        matrix = np.eye(4); matrix[:3, 3] = [.04, -.208, .436]
        local = np.array([[.01, -.025, .02], [-.01, -.025, -.02]])
        definition = {'pivot': [.04, -.206, .436], 'profileMotion': {
            'axis': [1, 0, 0], 'forward': [0, -1, 0], 'up': [0, 0, 1],
            'profile': [[-.05, .8, .1], [.05, .6, .1]]}}
        for amount in [0, .25, .5, 1]:
            result = lid_target(local, matrix, definition, amount)
            expected = section_lid_motion(local+matrix[:3, 3], definition['pivot'],
                                          definition['profileMotion'], amount)
            np.testing.assert_allclose(result+matrix[:3, 3], expected)
        np.testing.assert_allclose(lid_target(local, matrix, definition, 0), local)

    def test_head_anchor_preserves_mass_and_leaves_ear_and_body_unchanged(self):
        points = np.array([[.04, -.20, .44], [.15, -.1, .44], [0, 0, .3], [0, -.13, .38]])
        weights = np.tile([.1, .2, .3, .4], (4, 1))
        result = rigid_head_weights(points, weights, ['neck', 'head', 'jaw', 'ear'],
                                    {'x': [.125, .095], 'y': [-.105, -.145], 'z': [.365, .395]})
        np.testing.assert_allclose(result.sum(1), weights.sum(1))
        np.testing.assert_allclose(result[0], [0, 1, 0, 0])
        np.testing.assert_array_equal(result[1:3], weights[1:3])
        self.assertGreater(result[3, 1], weights[3, 1])


if __name__ == '__main__':
    unittest.main()
