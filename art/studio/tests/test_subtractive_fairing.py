import unittest
import hashlib
import importlib.util
from pathlib import Path
import tempfile
from unittest.mock import patch
import numpy as np
from recon.subtractive_fairing import retract, region_weights, apply_bound_patch, bounded_retract


class SubtractiveFairingTests(unittest.TestCase):
    def test_bounded_normal_solve_retracts_a_convex_surface(self):
        p = np.array([[0., 0, .01], [0, 0, -.01], [.01, 0, 0], [0, .01, 0], [-.01, 0, 0], [0, -.01, 0]])
        f = np.array([[0, 2, 3], [0, 3, 4], [0, 4, 5], [0, 5, 2], [1, 3, 2], [1, 4, 3], [1, 5, 4], [1, 2, 5]])
        q, info = bounded_retract(p, p/.01, f, np.ones(6), 4., .5, direction='normal')
        self.assertLessEqual(info['maximumRetractionMm'], .5)
        self.assertTrue(np.all(np.linalg.norm(q, axis=1) < .01))
        self.assertTrue(np.isfinite(q).all())

    def test_empty_bounded_domain_is_unchanged(self):
        p = np.array([[0., 0, .01], [.01, 0, 0], [0, .01, 0]])
        q, info = bounded_retract(p, p, [[0, 1, 2]], np.zeros(3))
        np.testing.assert_array_equal(q, p)
        self.assertEqual(info['movedVertices'], 0)

    def test_peak_retracts_and_outer_vertices_stay_exact(self):
        p = np.array([[0, 0, 1.], [-1, -1, 0], [1, -1, 0], [0, 1, 0]])
        n = np.tile([0., 0., 1.], (4, 1))
        f = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 1]])
        q, info = retract(p, n, f, [1, 0, 0, 0], 3, 100)
        self.assertLess(q[0, 2], p[0, 2])
        np.testing.assert_array_equal(q[1:], p[1:])
        self.assertEqual(info['maximumOutwardNormalMm'], 0)

    def test_concavity_is_not_filled(self):
        p = np.array([[0, 0, -1.], [-1, -1, 0], [1, -1, 0], [0, 1, 0]])
        n = np.tile([0., 0., 1.], (4, 1))
        q, _ = retract(p, n, [[0, 1, 2], [0, 2, 3], [0, 3, 1]], [1, 0, 0, 0], 3, 100)
        self.assertLessEqual(q[0, 2], p[0, 2])
        np.testing.assert_array_equal(q[1:], p[1:])

    def test_remote_anatomy_and_oral_vertices_are_held(self):
        p = np.array([[0, -.26, .35], [.05, -.23, .37], [0, -.28, .40], [.06, -.22, .44], [0, -.20, .15]])
        w = region_weights(p, [1, 0, 0, 0, 0], {})
        self.assertEqual(w[0], 0)
        np.testing.assert_array_equal(w[2:], 0)

    def test_blender_patch_loader_needs_no_scipy(self):
        import builtins
        original = builtins.__import__
        def without_scipy(name, *args, **kwargs):
            if name.startswith('scipy'):
                raise ImportError('Blender has no scipy')
            return original(name, *args, **kwargs)
        spec = importlib.util.spec_from_file_location('blender_patch_loader', Path(__file__).parents[1]/'recon/subtractive_fairing.py')
        module = importlib.util.module_from_spec(spec)
        with patch('builtins.__import__', side_effect=without_scipy):
            spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'patch.npz'
            source = np.array([[0., 0, 0], [1., 1, 1]])
            np.savez(path, indices=[0], source=source[:1], target=[[0., .001, 0]])
            binding = dict(subtractiveFacePatch=dict(file=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            result = module.apply_bound_patch(binding, source)
            np.testing.assert_array_equal(result[1], source[1])
            self.assertAlmostEqual(result[0, 1], .001)
            with self.assertRaisesRegex(ValueError, 'source'):
                module.apply_bound_patch(binding, source+1.)
