import unittest
import copy
import tempfile
from pathlib import Path
import numpy as np
from recon.grid_patch import soften, edge_displacement, fair_pair


class GridPatchTests(unittest.TestCase):
    def test_fairing_preserves_remote_field_and_envelope(self):
        origin = np.array([-.1, -.1, -.1])
        axis = np.linspace(-.1, .1, 41)
        pts = np.stack(np.meshgrid(axis, axis, axis, indexing='ij'), axis=-1)
        values = np.linalg.norm(pts, axis=-1)-.05
        patch = {'sigma': .01, 'inwardOnly': True,
                 'region': {'center': [.04, 0, 0], 'radii': [.04, .04, .04]}}
        result = soften(origin, .005, values, patch)
        self.assertTrue(np.all(result >= values))
        np.testing.assert_array_equal(result[:20], values[:20])
        self.assertGreater(np.max(result-values), .001)

    def test_edge_motion_holds_root_front_tip_and_thickness(self):
        patch = {'profile': [[.1, 0], [.2, -.02], [.3, -.02], [.4, 0]],
                 'rear': [[.1, .05], [.4, .05]], 'width': .05, 'minX': .1, 'fadeX': .02}
        p = np.array([[.15, .05, .25], [.22, .05, .25], [.15, 0, .25],
                      [.15, .05, .4], [.15, .05, .1], [.09, .05, .25]])
        d = edge_displacement(p, patch)
        np.testing.assert_allclose(d[:2], -.02)
        np.testing.assert_array_equal(d[2:], 0)

    def test_half_grid_fairing_has_no_midline_slope(self):
        origin = np.array([-.01, -.1, -.1])
        x = origin[0]+np.arange(43)*.005
        axis = np.linspace(-.1, .1, 41)
        pts = np.stack(np.meshgrid(x, axis, axis, indexing='ij'), axis=-1)
        values = np.linalg.norm(pts, axis=-1)-.05
        patch = {'sigma': .015, 'mirrorX': True,
                 'region': {'center': [0, 0, 0], 'radii': [.1, .1, .1]}}
        result = soften(origin, .005, values, patch)
        np.testing.assert_allclose(result[1], result[3], atol=1e-12)

    def test_edge_mask_can_follow_the_empty_gap_below_a_root(self):
        patch = {'profile': [[.1, 0], [.42, 0]], 'sineEnvelope': .02,
                 'rear': [[.1, .06], [.42, -.03]], 'width': .1, 'minX': .07, 'fadeX': .006,
                 'minXProfile': [[.1, .16], [.26, .10], [.42, .09]]}
        p = np.array([[.108, .02, .26], [.18, .02, .26], [.09, .02, .26],
                      [.108, .02, .42], [.108, .02, .1]])
        d = edge_displacement(p, patch)
        self.assertLess(d[0], -.015)
        self.assertEqual(d[0], d[1])
        np.testing.assert_allclose(d[2:], 0, atol=1e-15)

    def test_fairing_protects_a_lateral_part_beside_the_trunk(self):
        origin = np.array([-.1, -.1, -.1])
        axis = np.linspace(-.1, .1, 41)
        pts = np.stack(np.meshgrid(axis, axis, axis, indexing='ij'), axis=-1)
        values = np.minimum(np.linalg.norm(pts, axis=-1)-.04,
                            np.linalg.norm(pts-[.075, 0, 0], axis=-1)-.015)
        patch = {'sigma': .01, 'maxXProfile': [[-.1, .055], [.1, .055]],
                 'region': {'center': [0, 0, 0], 'radii': [.15]*3}}
        result = soften(origin, .005, values, patch)
        np.testing.assert_array_equal(result[axis >= .055], values[axis >= .055])
        self.assertGreater(np.max(abs(result-values)), .001)

    def test_final_pair_can_fill_a_patch_and_preserve_remote_surface(self):
        import parts
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'empty.npz'
            np.savez_compressed(path, origin=np.full(3, -.04), voxel=.002,
                                values=np.full((41, 41, 41), parts.BIG, np.float32))
            params = {'file': str(path), 'clip': {'center': [0, 0, 0], 'radii': [.1, .1, .1]}}
            spec = {'parts': [
                {'part': 'body', 'kind': 'mass', 'params': {'center': [0, 0, 0], 'radii': [.02]*3}},
                {'part': 'skin', 'kind': 'grid', 'op': 'add-after', 'blend': 0, 'params': params},
                {'part': 'skin', 'kind': 'grid', 'op': 'carve-after', 'blend': 0, 'params': params}]}
            original = copy.deepcopy(spec)
            patch = {'sigma': .001, 'offset': -.004,
                     'region': {'center': [.02, 0, 0], 'radii': [.015]*3}}
            rows = fair_pair(spec, [1, 2], [patch], Path(temp)/'fair')
            self.assertEqual(spec, original)
            for row in rows:
                spec['parts'][row['index']]['params'] = row['params']
            d = parts.union_at(parts.instances(spec), np.array([[.022, 0, 0], [-.022, 0, 0]]))
            self.assertLess(d[0], 0)
            self.assertAlmostEqual(d[1], .002, places=6)
