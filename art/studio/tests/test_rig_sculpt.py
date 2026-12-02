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
                                   part_chain_weights, planted_surface)


class RigSculptTests(unittest.TestCase):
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
