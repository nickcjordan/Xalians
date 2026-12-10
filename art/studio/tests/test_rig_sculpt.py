"""Check dense tongue isolation and the refitted rig's stance and anatomical limits."""
import unittest
import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    'rig_sculpt', Path(__file__).resolve().parents[1]/'blockout/hypnopet/rig_sculpt.py')
rig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rig)
from readiness.weight_rules import (attachment_fade, contact_masks, ownership_summary,
                                   part_chain_weights, planted_surface, root_blend_weights, smooth_region_weights)


class RigSculptTests(unittest.TestCase):
    def test_turn_blades_descend_and_reflect_without_moving_root(self):
        skeleton = rig.skeleton()
        bones = rig.mirrored(skeleton['bones'])
        rest = rig.fk(bones, [])
        poses = {side: rig.fk(bones, skeleton['poses']['head-turn-'+side]) for side in ['left', 'right']}
        for side in ['L', 'R']:
            opposite = 'R' if side == 'L' else 'L'
            for i in range(1, 5):
                left = np.asarray(poses['left'][f'ear{i}_{side}'])
                right = np.asarray(poses['right'][f'ear{i}_{opposite}'])
                np.testing.assert_allclose(left*[-1, 1, 1], right, atol=1e-9)
                self.assertLess(left[1, 2], left[0, 2])
            head_only = rig.fk(bones, skeleton['poses']['head-turn-left'][:3])
            np.testing.assert_allclose(poses['left'][f'ear1_{side}'][0], head_only[f'ear1_{side}'][0])
            distal = np.asarray(poses['left'][f'ear4_{side}'])
            direction = distal[1]-distal[0]
            native = np.asarray(rest[f'ear4_{side}'])
            native_direction = native[1]-native[0]
            # Audit-6 rest is unchanged. Allow five degrees beyond its tilt.
            native_tilt = np.arccos(-native_direction[2]/np.linalg.norm(native_direction))
            self.assertLess(np.arccos(-direction[2]/np.linalg.norm(direction)), native_tilt+np.deg2rad(5))
        for steps in skeleton['poses'].values():
            for bone, axis, angle in steps:
                if axis == 'move':
                    continue
                bounds = skeleton['limits'][bone.removesuffix('_L').removesuffix('_R')].get(axis[-1])
                if bounds:
                    self.assertTrue(bounds[0] <= angle <= bounds[1], (bone, axis, angle))

    def test_sided_surface_diffusion_releases_opposite_thigh_weight(self):
        points = np.array([[x, 0, 0] for x in [-.04, -.02, 0, .02, .04]])
        weights = np.tile([.3, .3, .4], (5, 1))
        edges = np.array([[i, i+1] for i in range(4)])
        regions = [{'chain': ['left', 'right'], 'parent': 'core', 'iterations': 2,
                    'box': [[-.1, .1], [-.1, .1], [-.1, .1]], 'fade': .01,
                    'sideFade': {'width': .03, 'signs': {'left': 1, 'right': -1}}}]
        result = smooth_region_weights(points, weights, ['left', 'right', 'core'], edges, regions)
        np.testing.assert_allclose(result.sum(1), 1)
        np.testing.assert_array_equal(result[:3, 0], 0)
        np.testing.assert_array_equal(result[2:, 1], 0)
        np.testing.assert_allclose(result[:, 0], result[::-1, 1])

    def test_surface_diffusion_smooths_a_seam_and_protects_distal_skin(self):
        points = np.array([[x, 0, 0] for x in range(7)], float)
        weights = np.zeros((7, 3))
        weights[:, 1] = .8
        weights[:, 2] = .2
        weights[3, :2] = [.8, 0]
        edges = np.array([[i, i+1] for i in range(6)])
        region = {'chain': ['thigh'], 'parent': 'pelvis', 'box': [[.5, 5.5], [-1, 1], [-1, 1]],
                  'fade': .5, 'iterations': 10}
        result = smooth_region_weights(points, weights, ['thigh', 'pelvis', 'ear'], edges, [region])
        np.testing.assert_allclose(result.sum(1), weights.sum(1))
        np.testing.assert_array_equal(result[[0, 6]], weights[[0, 6]])
        np.testing.assert_array_equal(result[:, 2], weights[:, 2])
        self.assertLess(result[3, 0], weights[3, 0])
        self.assertGreater(result[2, 0], 0)
        np.testing.assert_allclose(result[:, 0], result[::-1, 0])
        self.assertTrue((result >= 0).all())

    def test_conservative_root_taper_preserves_joint_ratios_and_does_not_recruit_skin(self):
        points = np.array([[0, 0, .5], [0, 0, .5]])
        weights = np.array([[.6, .3, .1], [0, 0, 1.]])
        fields = [{'chain': ['thigh', 'shin'], 'parent': 'pelvis', 'root': 'thigh',
                   'preserveChain': True, 'blend': [], 'field': [{'axis': 2, 'range': [1, 0]}]}]
        result = root_blend_weights(points, weights, ['thigh', 'shin', 'pelvis'], fields)
        np.testing.assert_allclose(result.sum(1), 1)
        self.assertAlmostEqual(result[0, 0]/result[0, 1], 2)
        np.testing.assert_allclose(result[0], [1/3, 1/6, .5])
        np.testing.assert_array_equal(result[1], weights[1])

    def test_root_fields_reject_repeated_transfer_blending(self):
        with self.assertRaisesRegex(ValueError, 'fresh weights'):
            root_blend_weights(np.zeros((1, 3)), np.ones((1, 1)), ['root'], [{'root': 'root'}], transferred=True)

    def test_core_only_region_preserves_mass_without_a_moving_root(self):
        result = root_blend_weights(np.zeros((1, 3)), np.array([[.25, .75]]), ['spine', 'arm'],
                                    [{'chain': ['arm'], 'parent': 'spine', 'blend': []}])
        np.testing.assert_array_equal(result, [[1, 0]])

    def test_root_blend_preserves_other_anatomy_and_distal_joints(self):
        bones = rig.mirrored(rig.bones())
        names = [b['name'] for b in bones]
        points = np.array([[.08, .19, .20], [.12, .08, .02], [.21, .03, .20]])
        weights = np.zeros((3, len(names)))
        weights[:, names.index('thigh_L')] = .6
        weights[:, names.index('pelvis')] = .3
        weights[:, names.index('ear4_L')] = .1
        fields = [{'chain': ['thigh_L'], 'parent': 'pelvis', 'root': 'thigh_L',
                   'blend': [{'axis': 2, 'range': [.13, .17]},
                             {'axis': 0, 'absolute': True, 'range': [.18, .155]}],
                   'field': [{'axis': 2, 'range': [.29, .125]}]}]
        result = root_blend_weights(points, weights, names, fields)
        np.testing.assert_allclose(result.sum(1), weights.sum(1))
        np.testing.assert_array_equal(result[:, names.index('ear4_L')], weights[:, names.index('ear4_L')])
        np.testing.assert_array_equal(result[1:], weights[1:])
        self.assertLess(result[0, names.index('thigh_L')], .6)
        self.assertTrue((result >= 0).all())

    def test_haunch_field_is_symmetric_and_continuous_at_midline(self):
        names = [b['name'] for b in rig.mirrored(rig.bones())]
        points = np.array([[.08, .19, .20], [-.08, .19, .20], [0, .19, .20], [1e-6, .19, .20]])
        weights = np.zeros((4, len(names)))
        weights[:, names.index('pelvis')] = 1
        fields = [{'chain': [f'thigh_{side}'], 'parent': 'pelvis', 'root': f'thigh_{side}',
                   'blend': [], 'field': [{'axis': 0, 'scale': sign, 'range': [0, .105]}]}
                  for side, sign in [('L', 1), ('R', -1)]]
        result = root_blend_weights(points, weights, names, fields)
        self.assertAlmostEqual(result[0, names.index('thigh_L')], result[1, names.index('thigh_R')])
        self.assertEqual(result[0, names.index('thigh_R')], 0)
        self.assertEqual(result[2, names.index('thigh_L')], 0)
        self.assertLess(result[3, names.index('thigh_L')], 1e-8)

    def test_stance_goals_are_feasible_after_refit(self):
        poses, limits, report = rig.poses_and_limits()
        for name, error in report.items():
            if name != 'rest angles':
                self.assertLess(error, 0.0001, name)
        for pose, steps in poses.items():
            for bone, axis, degrees in steps:
                if axis == 'move':
                    continue
                bounds = limits[bone.removesuffix('_L').removesuffix('_R')].get(axis[-1])
                if bounds:
                    self.assertTrue(bounds[0] <= degrees <= bounds[1], (pose, bone, degrees, bounds))

    def test_tongue_weights_cannot_own_upper_lip(self):
        bones = rig.bones()
        names = [b['name'] for b in bones]
        p = np.array([[0, -.243, .351], [0, -.243, .380], [0, -.213, .364]])
        w = np.zeros((3, len(names)))
        w[:, names.index('jaw')] = 1
        result = part_chain_weights(p, w, names, bones, np.array([1, 0, 1]), ['mouth', 'tongue'])
        np.testing.assert_array_equal(result[1], w[1])
        np.testing.assert_array_equal(result[2], w[2])
        self.assertGreater(result[0, names.index('tongue2')], .9)
        np.testing.assert_allclose(result.sum(1), 1)

    def test_crouch_hind_foot_keeps_its_rest_frame(self):
        bones = rig.mirrored(rig.bones())
        poses, _, _ = rig.poses_and_limits()
        rest, posed = rig.fk(bones, []), rig.fk(bones, poses['crouch'])
        for side in ('L', 'R'):
            for bone in ('foot', 'toes'):
                np.testing.assert_allclose(posed[f'{bone}_{side}'], rest[f'{bone}_{side}'], atol=0.0001)

    def test_surface_measurement_checks_both_lifting_and_sinking(self):
        rest = np.array([[0, 0, 0], [0, 1, 0]], float)
        posed = rest+[[0, 0, -.002], [0, 0, .003]]
        self.assertAlmostEqual(planted_surface(rest, posed, {'foot': np.ones(2, bool)})['foot'], .003)

    def test_surface_measurement_detects_slide_and_accepts_authored_offset(self):
        rest = np.array([[0, 0, 0]], float)
        posed = rest+[[0, .01, 0]]
        masks = {'foot': np.array([True])}
        self.assertAlmostEqual(planted_surface(rest, posed, masks)['foot'], .01)
        self.assertAlmostEqual(planted_surface(rest, posed, masks, {'foot': [0, .01, 0]})['foot'], 0)

    def test_attached_tongue_edges_do_not_fold_with_the_free_tip(self):
        points = np.array([[0, 0, 0], [0, .003, 0], [0, .006, 0], [0, .012, 0]])
        edges = np.array([[0, 1], [1, 2], [2, 3]])
        fade = attachment_fade(points, edges, np.array([False, True, True, True]))
        self.assertEqual(fade[1], 0)
        self.assertAlmostEqual(fade[2], .5)
        self.assertEqual(fade[3], 1)

    def test_authored_chain_replaces_existing_weights_idempotently(self):
        bones = rig.bones()
        names = [b['name'] for b in bones]
        p = np.array([[0, -.229, .356]])
        w = np.zeros((1, len(names)))
        w[0, names.index('head')] = .6
        w[0, names.index('jaw')] = .4
        once = part_chain_weights(p, w, names, bones, np.array([0]), ['tongue'])
        twice = part_chain_weights(p, once, names, bones, np.array([0]), ['tongue'], base_weights=w)
        np.testing.assert_allclose(once, twice)

    def test_generic_measurements_allow_other_anatomy_and_empty_regions(self):
        points = np.array([[0, 0, 1]], float)
        weights = np.ones((1, 1))
        self.assertEqual(contact_masks(points, weights, ['tail'], {'crouch': ['hind_L']}), {})
        summary = ownership_summary(points, weights, ['tail'], np.array([0]), ['mouth'],
                                    {'lip': {'part': 'mouth', 'box': [[0, 1], [-1, -.1], [0, 1]]}},
                                    {'head': ['head']})
        self.assertEqual(summary['lip']['vertices'], 0)
        self.assertIsNone(summary['lip']['headMax'])



if __name__ == '__main__':
    unittest.main()
