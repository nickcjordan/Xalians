"""Regression checks for the C1 mouth treatments."""
import unittest

import numpy as np

from recon.resting_muzzle import OPTIONS, shape


class RestingMuzzleTests(unittest.TestCase):
    def setUp(self):
        x, z = np.meshgrid(np.linspace(-75, 75, 31), np.linspace(280, 420, 29))
        y = -255 + .008*x*x + .002*(z-375)**2
        self.skin = np.stack([x, y, z], axis=-1).reshape(-1, 3)*.001
        self.nose = (abs(x.ravel()) < 16) & (z.ravel() >= 390)
        a = np.arange(x.size).reshape(x.shape)
        self.faces = np.column_stack([v.ravel() for v in (
            a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1])])

    def test_protected_skin_and_inputs(self):
        p = self.skin.copy()
        x, y, z = p.T
        fixed = self.nose | (abs(x) >= .068) | (y >= -.175) | (z >= .412) | (z <= .285)
        for name, options in OPTIONS.items():
            with self.subTest(name=name):
                q = shape(p, p, self.nose, faces=self.faces, **options)
                np.testing.assert_array_equal(p, self.skin)
                np.testing.assert_array_equal(q[fixed], p[fixed])
                self.assertTrue(np.isfinite(q).all())
                self.assertGreater(np.linalg.norm(q-p, axis=1).max(), .001)

    def test_noop_keeps_c1_instead_of_resetting_to_rest(self):
        q = shape(self.skin, self.skin+.001, self.nose)
        np.testing.assert_array_equal(q, self.skin)
        self.assertFalse(np.shares_memory(q, self.skin))

    def test_reflection_and_centerline(self):
        sign = np.array([-1., 1., 1.])
        kw = dict(sweep=.8, drape=6, extend=7, shorten=8, groove=2, support=1)
        p = self.skin
        q = shape(p, p, self.nose, **kw)
        other = shape(p*sign, p*sign, self.nose, **kw)
        np.testing.assert_array_equal(q*sign, other)
        np.testing.assert_array_equal(q[p[:, 0] == 0, 0], 0)

    def test_parting_only_moves_lower_center(self):
        p = np.array([[0, -.254, .375], [0, -.254, .375], [.04, -.254, .375]])
        rest = p.copy()
        rest[1:, 2] = .35
        q = shape(p, rest, [False]*3, part=3)
        np.testing.assert_allclose(q[:, 2], [.375, .372, .375])
        np.testing.assert_array_equal(q[:, :2], p[:, :2])

    def test_requires_matching_indexing_and_faces_for_fairing(self):
        with self.assertRaises(ValueError):
            shape(self.skin, self.skin[:-1], self.nose)
        with self.assertRaises(ValueError):
            shape(self.skin, self.skin, self.nose, smooth=1)
