import unittest
import numpy as np
from recon.warped_part import distances


class WarpedPartTests(unittest.TestCase):
    PART = {'part': 'tail', 'kind': 'mass', 'op': 'carve',
            'params': {'center': [0, 0, .1], 'radii': [.02, .02, .02]}}
    WARP = {'kind': 'scale', 'pivot': [0, 0, 0], 'factors': [.8, 1, .8],
            'region': {'box': [[-.5, .5], [-.5, .5], [-.5, .5]], 'ramp': [.1, .1, .1]}}

    def test_part_follows_surrounding_scale(self):
        points = np.array([[0, 0, .08], [0, 0, .096], [0, 0, .11]])
        d = distances(self.PART, self.WARP, points)
        self.assertLess(d[0], 0)
        self.assertAlmostEqual(d[1], 0, places=6)
        self.assertGreater(d[2], 0)
        self.assertEqual(self.PART['op'], 'carve')

    def test_half_grid_warp_applies_symmetrically(self):
        warp = {**self.WARP, 'region': {'box': [[0, .5], [-.5, .5], [-.5, .5]],
                                       'ramp': [.01, .1, .1]}}
        d = distances(self.PART, warp, np.array([[.02, 0, .08], [-.02, 0, .08]]), True)
        self.assertAlmostEqual(d[0], d[1])

    def test_unsupported_map_rejected(self):
        with self.assertRaises(ValueError):
            distances(self.PART, {**self.WARP, 'kind': 'slab'}, np.zeros((1, 3)))
