import unittest
import numpy as np
from recon.subtractive_sdf import shave


class SubtractiveSdfTests(unittest.TestCase):
    def test_rounded_cut_never_adds_material(self):
        q = np.random.default_rng(13).uniform(-2, 2, (5000, 3))
        base = np.linalg.norm(q, axis=1)-1
        brush = dict(params=dict(center=[0, -1, 0], radii=[.8, .3, .8]), rounding=.15)
        result = shave(base, q, [brush])
        self.assertTrue(np.all(result >= base))
        self.assertTrue(np.all(base[result < 0] < 0))
        self.assertGreater(int(((base < 0)&(result > 0)).sum()), 0)

    def test_remote_field_is_exact(self):
        q = np.array([[0., 0, 0], [0, 0, 3]])
        base = np.array([-.5, .5])
        result = shave(base, q, [dict(params=dict(center=[0, -5, 0], radii=[1, 1, 1]))])
        np.testing.assert_array_equal(result, base)
