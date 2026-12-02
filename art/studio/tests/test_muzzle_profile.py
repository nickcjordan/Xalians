"""Regression checks for rounded nose shape and held anatomy."""
import copy
import unittest

import numpy as np

from recon.muzzle_profile import apply, nose_field


class MuzzleProfileTests(unittest.TestCase):
    def test_nose_replacement_preserves_source_and_held_anatomy(self):
        source = {'parts': [{'part': 'eyes', 'kind': 'mass', 'params': {'center': [0, 0, 0]}},
                            {'part': 'body', 'kind': 'grid', 'params': {'file': 'held.npz'}},
                            {'part': 'nose', 'kind': 'mass', 'params': {'center': [0, 1, 0]}}]}
        before = copy.deepcopy(source)
        replacement = {'part': 'nose', 'kind': 'mass', 'params': {'center': [0, 2, 0]}}
        result = apply(source, {'nosePart': [replacement]})
        self.assertEqual(source, before)
        self.assertEqual(result['parts'][:2], before['parts'][:2])
        self.assertEqual(result['parts'][2], replacement)
        result['parts'][2]['params']['center'][1] = 3
        self.assertEqual(replacement['params']['center'][1], 2)

    def test_nose_has_broad_top_and_narrow_underside_with_round_profile(self):
        config = {'center': [0, -.279, .399], 'radii': [.015, .010, .0075], 'taper': .4}
        points = np.array([[.012, -.279, .40275], [.012, -.279, .39525],
                           [0, -.289, .399], [0, -.279, .4065]])
        distance = nose_field(points, config)
        self.assertLess(distance[0], 0)
        self.assertGreater(distance[1], 0)
        np.testing.assert_allclose(distance[2:], 0, atol=1e-12)
        np.testing.assert_allclose(distance, nose_field(points*[-1, 1, 1], config))
