"""Tests for the Hypnopet closed smile and chin transfer."""
import unittest

import numpy as np

from recon.smiling_chin import OPTIONS, shape


class SmilingChinTests(unittest.TestCase):
    def setUp(self):
        self.smile = .001 * np.array([
            [0, -249, 358], [30, -230, 344], [0, -215, 337],
            [0, -273, 388], [35, -252, 378], [65, -230, 345],
            [0, -170, 341], [0, -240, 280], [29, -235, 374],
        ])
        self.donor = self.smile + [.0001, .001, -.0005]

    def test_transplant_and_fade(self):
        q = shape(self.smile, self.donor)
        np.testing.assert_array_equal(q[:3], self.donor[:3])
        # At the central lower lip, the 372 to 376 mm fade is halfway.
        mid = np.array([[0, -.252, .374]])
        np.testing.assert_allclose(shape(mid, mid + .002), mid + .001)

    def test_fixed_features_and_immutable_inputs(self):
        p, d = self.smile.copy(), self.donor.copy()
        for label, config in OPTIONS.items():
            with self.subTest(label=label):
                q = shape(p, d, **config)
                np.testing.assert_array_equal(q[3:], self.smile[3:])
                np.testing.assert_array_equal(p, self.smile)
                np.testing.assert_array_equal(d, self.donor)
                self.assertTrue(np.isfinite(q).all())
                self.assertFalse(np.shares_memory(q, p))

    def test_reflection_and_section_order(self):
        front = np.linspace(-.252, -.19, 201)
        z = np.linspace(.371, .329, len(front))
        p = np.column_stack((np.full_like(z, .019), front, z))
        flip = [-1, 1, 1]
        for config in OPTIONS.values():
            q = shape(p, p, **config)
            np.testing.assert_array_equal(q * flip, shape(p * flip, p * flip, **config))
            np.testing.assert_allclose(q[:, 1] - q[:, 2], front - z, atol=1e-14, rtol=0)
            np.testing.assert_array_equal(q[:, 0], p[:, 0])

    def test_side_feather_preserves_center_and_reduces_side_mass(self):
        a, b = [shape(self.smile, self.donor, **OPTIONS[k]) for k in ('V22', 'V23')]
        np.testing.assert_array_equal(a[[0, 2]], b[[0, 2]])
        np.testing.assert_allclose(b[1] - a[1], [0, .0028, .0028], atol=1e-12)

    def test_shorter_option_raises_underside(self):
        a, b = [shape(self.smile, self.donor, **OPTIONS[k]) for k in ('V22', 'V28')]
        self.assertGreater(b[2, 2] - a[2, 2], .001)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            shape(self.smile, self.donor[:-1])
        with self.assertRaises(ValueError):
            shape(self.smile[:, :2], self.donor[:, :2])
        for parameter in ('width', 'breadth'):
            with self.assertRaises(ValueError):
                shape(self.smile, self.donor, **{parameter: 0})
