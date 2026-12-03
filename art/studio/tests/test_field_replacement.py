import copy
import tempfile
import unittest
from pathlib import Path

import numpy as np

import parts
from recon.muzzle_fit import CachedField, SEED


class FinalReplacementTests(unittest.TestCase):
    def test_fractional_coverage_samples_the_replacement_exactly(self):
        with tempfile.TemporaryDirectory() as folder:
            origin = np.full(3, -.06)
            axis = np.arange(61)*.002-.06
            points = np.stack(np.meshgrid(axis, axis, axis, indexing='ij'), axis=-1)
            path = Path(folder)/'fraction.npz'
            values = .04+.02*np.sin(points[..., 0]*1000.)
            np.savez_compressed(path, origin=origin, voxel=.002, values=values,
                                coverage=np.full(values.shape, .5))
            patch = {'part': 'patch', 'kind': 'grid', 'op': 'replace-after', 'blend': 0.,
                     'params': {'file': str(path), 'clip': {'center': [0, 0, 0], 'radii': [.2]*3}}}
            with self.assertRaisesRegex(ValueError, 'without mirror'):
                parts.Instance(dict(patch, mirror='x'))
            spec = {'parts': [{'part': 'body', 'kind': 'mass', 'blend': 0.,
                               'params': {'center': [0, 0, 0], 'radii': [.04]*3}}, patch]}
            insts = parts.instances(spec)
            probes = np.array([[.002, 0, 0], [.006, 0, 0], [.010, 0, 0]])
            grid_origin, field, _ = parts.build_field(insts, .002, stride=4)
            indices = np.rint((probes-grid_origin)/.002).astype(int)
            np.testing.assert_allclose(field[tuple(indices.T)], parts.union_at(insts, probes), atol=1e-6)

    def test_final_patch_can_restore_a_late_cut_and_leave_remote_skin_exact(self):
        with tempfile.TemporaryDirectory() as folder:
            origin = np.full(3, -.06)
            axis = np.arange(61)*.002-.06
            points = np.stack(np.meshgrid(axis, axis, axis, indexing='ij'), axis=-1)
            values = np.linalg.norm(points, axis=-1)-.04
            coverage = ((points[..., 0] > .005) & (points[..., 0] < .055)
                        & (abs(points[..., 1]) < .03) & (abs(points[..., 2]) < .03)).astype(np.float32)
            path = Path(folder)/'patch.npz'
            np.savez_compressed(path, origin=origin, voxel=.002, values=values, coverage=coverage)
            source = {'parts': [
                {'part': 'body', 'kind': 'mass', 'blend': 0.,
                 'params': {'center': [0, 0, 0], 'radii': [.04]*3}},
                {'part': 'cut', 'kind': 'mass', 'op': 'carve-after', 'blend': 0.,
                 'params': {'center': [.035, 0, 0], 'radii': [.02]*3}}]}
            spec = copy.deepcopy(source)
            spec['parts'].append({'part': 'patch', 'kind': 'grid', 'op': 'replace-after', 'blend': 0.,
                                  'params': {'file': str(path), 'clip': {'center': [0, 0, 0],
                                                                      'radii': [.2]*3}}})
            probes = np.array([[.03, 0, 0], [-.03, 0, 0], [.058, 0, 0], [0, .046, 0]])
            before = parts.union_at(parts.instances(source), probes)
            insts = parts.instances(spec)
            after = parts.union_at(insts, probes)
            self.assertGreater(before[0], 0.)
            self.assertAlmostEqual(after[0], -.01, places=6)
            np.testing.assert_array_equal(after[1:], before[1:])
            grid_origin, field, _ = parts.build_field(insts, .002, stride=2)
            indices = np.rint((probes-grid_origin)/.002).astype(int)
            # The sparse builder deliberately leaves the remote far field empty.
            near = indices[[0, 1, 3]]
            np.testing.assert_allclose(field[tuple(near.T)], after[[0, 1, 3]], atol=1e-6)
            np.testing.assert_allclose(CachedField(spec, probes)(SEED), after, atol=1e-6)
            keys = parts.part_keys(spec)
            owner, _ = parts.ownership(insts, keys, probes)
            self.assertEqual(keys[owner[0]], 'patch')
            self.assertEqual(keys[owner[1]], 'body')


if __name__ == '__main__':
    unittest.main()
