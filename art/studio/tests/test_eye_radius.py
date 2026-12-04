import math
import unittest

import numpy as np

from recon.eye_radius import color_stops, definition, resize_socket_vertices


class EyeRadiusTests(unittest.TestCase):
    def test_native_socket_contact_scales_while_held_anatomy_is_exact(self):
        center = np.array([.043, -.199, .436])
        eye = definition(center, [.342, -.94, .035], .0375, .045)
        contact = center+np.array([.8, -.6, 0])*.0375
        held = np.array([[.043, -.2235, .475], [.025, -.2284, .475],
                         [0, -.225, .49], [0, -.288, .4], [.09, -.174, .4], [.025, -.271, .389]])
        points = np.vstack([contact, held, contact*[-1, 1, 1]])
        moved, weight = resize_socket_vertices(points, center, eye)
        self.assertEqual(weight[0], 1.)
        self.assertAlmostEqual(np.linalg.norm(moved[0]-eye['center']), .045)
        np.testing.assert_array_equal(moved[1:-1], held)
        np.testing.assert_allclose(moved[-1], moved[0]*[-1, 1, 1])

    def test_socket_deformation_has_no_fold_in_sampled_orbital_volume(self):
        center = np.array([.043, -.199, .436])
        axes = [np.linspace(a, b, 21) for a, b in [(0., .12), (-.27, -.14), (.39, .49)]]
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1).reshape(-1, 3)
        for radius, keep_front in [(.04, True), (.0425, True), (.045, True), (.0425, False)]:
            eye = definition(center, [.342, -.94, .035], .0375, radius, keep_front)
            eps = 1e-6
            jacobian = np.stack([(resize_socket_vertices(points+np.eye(3)[k]*eps, center, eye)[0]
                                  -resize_socket_vertices(points-np.eye(3)[k]*eps, center, eye)[0])/(2*eps)
                                 for k in range(3)], axis=-1)
            self.assertGreater(np.linalg.det(jacobian).min(), .1)

    def test_pole_and_gaze_are_preserved_for_every_requested_radius(self):
        c = np.array([.051, -.199, .436])
        g = np.array([.342, -.94, .035]); g /= np.linalg.norm(g)
        for radius in [.0375, .04, .0425, .045]:
            eye = definition(c, g, .0375, radius)
            np.testing.assert_allclose(np.array(eye['center'])+g*radius, c+g*.0375, atol=1e-15)
            np.testing.assert_allclose(eye['gaze'], g)
        np.testing.assert_array_equal(definition(c, g, .0375, .0425, False)['center'], c)

    def test_all_color_transitions_keep_physical_diameter(self):
        shade = dict(pupilDeg=35.09, irisDeg=63., rimDeg=68.)
        original = color_stops(shade)
        for radius in [.0375, .04, .0425, .045]:
            resized = color_stops(dict(shade, referenceRadius=.0375, radius=radius))
            np.testing.assert_allclose([radius*math.sin(s*math.pi/2) for s in resized],
                                       [.0375*math.sin(s*math.pi/2) for s in original], atol=1e-15)



if __name__ == '__main__':
    unittest.main()
