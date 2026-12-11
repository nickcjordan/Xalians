"""Geometric regressions for the Hypnopet supported bite."""
import unittest

import numpy as np

from recon.supported_bite import (
    arch, bite_angle, blend_clear, contact_height, crown_height, possible_contacts,
    rotate, seam_cover, shape,
)


class BiteTests(unittest.TestCase):
    def test_hinge_and_chin_travel(self):
        angle = bite_angle()
        np.testing.assert_allclose(rotate([-172, 385], angle), [-172, 385])
        np.testing.assert_allclose(rotate([-249, 359], angle), arch(0))
        self.assertAlmostEqual(np.degrees(angle), 9.453409, places=5)
        chin = [-228.5, 321.3145]
        self.assertAlmostEqual(rotate(chin, angle)[1], 331.4593, places=3)
        np.testing.assert_allclose(rotate(arch(0), -angle), [-249, 359])

    def test_nose_to_contact_height(self):
        self.assertAlmostEqual(contact_height([-228.5, 321.3145], 392.0236),
                               60.5643, places=3)

    def test_cover_uses_rearward_edge_of_seam(self):
        upper = [[-263, 382], [-260, 378]]
        lower = [[-259.5, 377], [-262, 372]]
        cover, gap, top, bottom = seam_cover(upper, lower, 0)
        np.testing.assert_equal(top, upper[1])
        np.testing.assert_equal(bottom, lower[0])
        self.assertAlmostEqual(gap, np.hypot(.5, 1))
        self.assertAlmostEqual(cover, 259.5+arch(0)[0])
        with self.assertRaises(ValueError):
            seam_cover(upper, lower, 25)
        with self.assertRaises(ValueError):
            seam_cover([], lower, 0)

    def test_symmetric_bite(self):
        x = np.arange(25)
        np.testing.assert_array_equal(arch(x), arch(-x))
        self.assertTrue((np.diff(arch(x), axis=0) > 0).all())
        self.assertAlmostEqual(crown_height(24), .7)
        self.assertAlmostEqual(crown_height(0), 2.5)

    def test_protected_skin_and_reflection(self):
        v = np.array([[0, -275, 391], [20, -263, 374], [58, -203, 341],
                      [10, -142, 324], [10, -224, 344], [10, -225, 344],
                      [11, -225, 344], [11, -224, 344]])*.001
        rest = v.copy()
        rest[1, 2] = .378
        faces = np.arange(8).reshape(2, 4)
        source = v.copy()
        q = shape(v, rest, faces)
        np.testing.assert_array_equal(v, source)
        np.testing.assert_array_equal(v[:4], q[:4])
        self.assertTrue(np.all(q[4:, 2] < .335))
        mirror = [-1, 1, 1]
        np.testing.assert_allclose(q*mirror, shape(v*mirror, rest*mirror, faces))

    def test_role_of_lower_roll(self):
        v = np.array([[0, -252.4, 372], [1, -252.4, 372],
                      [1, -252.4, 371], [0, -252.4, 371]])*.001
        q = shape(v, v-[0, 0, .025], np.arange(4)[None])
        self.assertLess(q[:, 1].max(), -.262)
        self.assertGreater(q[:, 2].min(), .370)

    def test_clear_in_front_and_outside_arch(self):
        p = np.array([[0, -258, 360], [1, -258, 365], [2, -258, 355]])
        t = np.array([[0, 1, 2]])
        self.assertTrue(blend_clear(p, p+[0, 0, 15], t))
        p = p+[26, 7, 0]
        self.assertTrue(blend_clear(p, p+[0, 0, 15], t))

    def test_intermediate_contact_with_upper_band(self):
        p = np.array([[0, -260, 373], [1, -260, 373], [0, -260, 374]])
        t = np.array([[0, 1, 2]])
        q = p+[0, 23, 0]
        self.assertTrue(blend_clear(p, p, t))
        self.assertTrue(blend_clear(q, q, t))
        upper, lower = possible_contacts(p, q, t)
        self.assertEqual(upper.tolist(), [0])
        self.assertEqual(lower.tolist(), [])

    def test_swept_lower_arch_hits_stationary_skin(self):
        p = np.array([[0, -250, 364], [1, -250, 364], [0, -250, 365]])
        t = np.array([[0, 1, 2]])
        upper, lower = possible_contacts(p, p, t)
        self.assertEqual(upper.tolist(), [])
        self.assertEqual(lower.tolist(), [0])
        self.assertFalse(blend_clear(p, p, t, refinements=1))

    def test_triangle_interior_and_subdivision(self):
        t = np.array([[0, 1, 2]])
        p = np.array([[-5, -261, 373], [5, -261, 373], [0, -242, 373]])
        self.assertFalse(blend_clear(p, p, t, refinements=1))
        # The coarse box overlaps, but its actual slanted face clears the band.
        p = np.array([[0, -255, 373], [0, -251, 380], [1, -252, 380]])
        self.assertFalse(blend_clear(p, p, t, refinements=0))
        self.assertTrue(blend_clear(p, p, t))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            bite_angle([-170, 340])
        with self.assertRaises(ValueError):
            shape(np.zeros((5, 3)), np.zeros((6, 3)), np.arange(4)[None])
        with self.assertRaises(ValueError):
            possible_contacts(np.zeros((5, 3)), np.zeros((5, 3)), np.arange(4)[None])


if __name__ == '__main__':
    unittest.main()
