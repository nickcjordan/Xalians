"""Check smooth snout maps for foldovers and movement of held features."""
import unittest

import numpy as np

from recon.snout_fit import apply, forward, inverse


class SnoutFitTests(unittest.TestCase):
    def test_map_is_invertible_symmetric_and_preserves_front_projection(self):
        points = np.random.default_rng(32).uniform(
            [-.11, -.34, .29], [.11, -.13, .46], (4000, 3))
        config = {'recession': .025}
        moved = forward(points, config)
        np.testing.assert_allclose(inverse(moved, config), points, atol=1e-9)
        np.testing.assert_array_equal(moved[:, [0, 2]], points[:, [0, 2]])
        np.testing.assert_allclose(forward(points*[-1, 1, 1], config),
                                   moved*[-1, 1, 1])
        plus = points.copy()
        plus[:, 1] += 1e-6
        self.assertGreater(np.min((forward(plus, config)[:, 1]-moved[:, 1])/1e-6), .5)

    def test_central_nose_pads_and_remote_anatomy_do_not_move(self):
        points = np.array([[0, -.28, .4], [.02, -.26, .39],
                           [.07, -.24, .47], [.12, -.24, .37], [0, 0, .2]])
        np.testing.assert_array_equal(forward(points, {'recession': .025}), points)

    def test_protected_socket_band_is_held_with_a_long_cheek_fade(self):
        points = np.array([[.049, -.245, .440], [.049, -.245, .402],
                           [-.070, -.225, .420]])
        config = {'recession': .018, 'protectEyes': True, 'eyeFade': .8}
        np.testing.assert_array_equal(forward(points, config), points)

    def test_baked_tongue_does_not_reapply_the_old_groove(self):
        source = {'parts': [{'part': 'tongue', 'op': 'carve-after'},
                            {'part': 'nose', 'op': 'carve-after'}]}
        config = {'tongueAngle': -15., 'grids': {'add': {}, 'cut': {}}}
        result = apply(source, config)
        self.assertEqual(result['parts'][0], source['parts'][1])
        self.assertEqual(len(source['parts']), 2)
        self.assertFalse(any(p['part'] == 'tongue' for p in result['parts']))
