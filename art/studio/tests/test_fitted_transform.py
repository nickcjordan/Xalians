"""Check retained-part transforms and their sampled silhouettes."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

import parts
from recon.fitted_transform import transform_points, write_part


class FittedTransformTests(unittest.TestCase):
    def test_depth_shear_preserves_projected_width_and_height_and_inverts(self):
        config = {'pivot': [0, -.277, .3995],
                  'matrix': [[1, 0, 0], [0, 1.15, 1.8], [0, 0, 1]],
                  'translation': [0, .014, 0]}
        points = np.random.default_rng(17).normal(size=(100, 3))*.01+config['pivot']
        moved = transform_points(points, config)
        np.testing.assert_array_equal(moved[:, [0, 2]], points[:, [0, 2]])
        np.testing.assert_allclose(transform_points(moved, config, inverse=True), points, atol=1e-15)

    def test_sampled_mirrored_detail_follows_same_transform_without_source_mutation(self):
        part = {'part': 'nose', 'kind': 'mass', 'op': 'carve-after', 'mirror': 'x',
                'blend': .0006, 'params': {'center': [.008, -.28, .398],
                                         'radii': [.002, .003, .0015]}}
        config = {'pivot': [0, -.277, .3995],
                  'matrix': [[1, 0, 0], [0, 1.15, 1.8], [0, 0, 1.1]],
                  'translation': [0, .014, 0]}
        with tempfile.TemporaryDirectory() as directory:
            sampled = write_part(part, config, Path(directory)/'detail.npz')
            inst = parts.Instance(sampled)
            centers = transform_points([[.008, -.28, .398], [-.008, -.28, .398]], config)
            self.assertTrue((inst.sdf(centers) < -.001).all())
            outside = transform_points([[.012, -.28, .398], [-.012, -.28, .398]], config)
            self.assertTrue((inst.sdf(outside) > .001).all())
            self.assertEqual(sampled['op'], 'carve-after')
            self.assertEqual(part['kind'], 'mass')
            self.assertEqual(part['params']['center'], [.008, -.28, .398])
