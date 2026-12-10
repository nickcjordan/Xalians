import unittest
import numpy as np
from recon.orbital_skin import contact_ring, mirrored_contact_displacement
from recon.subtractive_fairing import smoothstep


class OrbitalSkinTests(unittest.TestCase):
    def test_medial_field_is_smooth_odd_and_exact_on_symmetry_plane(self):
        x = np.array([0., 1e-8, 1e-5, .008, .02])
        p = np.c_[x, np.full(len(x), -.24), np.full(len(x), .46)]
        center, forward = [.04, -.208, .435], [0, -1, 0]
        delta = mirrored_contact_displacement(p, center, forward)
        mirrored = mirrored_contact_displacement(p*[-1, 1, 1], center, forward)
        np.testing.assert_allclose(mirrored, delta*[-1, 1, 1])
        self.assertEqual(delta[0, 0], 0.)
        self.assertAlmostEqual(delta[1, 0]/x[1], -.1, places=5)
        np.testing.assert_allclose(delta[-1], -.1*(p[-1]-center)-np.array(forward)*.002)

    def test_quintic_boundary_has_flat_first_and_second_derivatives(self):
        h = 1e-5
        self.assertLess(smoothstep(h)/h, 1e-7)
        self.assertLess(smoothstep(h)/h**2, .001)
        self.assertEqual(smoothstep(-1), 0)
        self.assertEqual(smoothstep(2), 1)

    def test_distance_uses_connectivity_and_does_not_jump_to_near_sheet(self):
        p = np.array([[.02, -.2, 0], [.03, -.2, 0], [.02, -.2, .01],
                      [.02, -.2001, 0], [.03, -.2001, 0], [.02, -.2001, .01]])
        ref = dict(center=[.01, -.2, 0], axis=[1, 0, 0], forward=[0, -1, 0],
                   up=[0, 0, 1], offset=0., contactRadius=[.01], contactDepth=[0.])
        distance, inside = contact_ring(p, [[0, 1, 2], [3, 4, 5]], ref)
        self.assertEqual(distance[0], 0.)
        self.assertAlmostEqual(distance[1], 10.)
        self.assertTrue(np.isinf(distance[3:]).all())
        self.assertFalse(inside[3:].any())
