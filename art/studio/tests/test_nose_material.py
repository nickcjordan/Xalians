"""Check nose review pigment follows its field without coloring the rear head."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from recon.fitted_transform import write_part
from recon.nose_material import nose_weights


class NoseMaterialTests(unittest.TestCase):
    def test_projected_outline_and_depth_limit(self):
        source = {'part': 'nose', 'kind': 'mass', 'op': 'add-after',
                  'params': {'center': [0, -.27, .4], 'radii': [.016, .011, .008]}}
        transform = {'pivot': [0, -.27, .4], 'matrix': np.eye(3).tolist()}
        with tempfile.TemporaryDirectory() as directory:
            part = write_part(source, transform, Path(directory)/'nose.npz')
            points = np.array([[0, -.28, .4], [.02, -.28, .4], [0, -.20, .4],
                               [.010, -.28, .4], [-.010, -.28, .4], [0, -.28, .42]])
            weights = nose_weights(points, part)
            self.assertGreater(weights[0], .99)
            self.assertEqual(weights[1], 0)
            self.assertEqual(weights[2], 0)
            self.assertEqual(weights[5], 0)
            self.assertAlmostEqual(weights[3], weights[4], places=6)
