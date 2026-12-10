"""The roll's section follows the eye surface at every contour position."""
import unittest

import numpy as np

from recon.lid_roll import coordinates, field, roof, tube_distance


class SurfaceRollTests(unittest.TestCase):
    def setUp(self):
        self.radius = .043
        phi = np.linspace(0., 2*np.pi, 192, endpoint=False)
        self.contour = [dict(p=[.032*np.cos(p), -np.sqrt(self.radius**2-.032**2),
                               .032*np.sin(p)], r=.0015) for p in phi]
        self.profile = dict(innerWidth=.0015, outerWidth=.0055, height=.003)

    def test_identical_arc_offsets_are_independent_of_contour_orientation(self):
        base = np.asarray([p['p'] for p in self.contour])/self.radius
        tangent = np.roll(base, -1, axis=0)-np.roll(base, 1, axis=0)
        out = np.cross(tangent, base)
        out /= np.linalg.norm(out, axis=1)[:, None]
        for offset in [-.001, .002, .005]:
            points = (base*np.cos(offset/self.radius)+out*np.sin(offset/self.radius))*self.radius
            arc, radius, _ = coordinates(points, [0., 0., 0.], self.contour, self.radius)
            np.testing.assert_allclose(arc, offset, atol=3e-7)
            np.testing.assert_allclose(radius, self.radius, atol=1e-14)

    def test_outer_flank_reaches_flat_tail_and_inner_lip_is_fuller(self):
        height = roof(np.array([-.00075, .00275, .0055]), self.profile)
        self.assertGreater(height[0], height[1])
        self.assertAlmostEqual(height[2], 0., places=15)
        epsilon = 1e-7
        self.assertLess(float(roof(np.array([.0055-epsilon]), self.profile)[0]/epsilon), .001)

    def test_tube_distance_matches_euclidean_distance_on_both_flanks(self):
        arc = np.array([-.0012, .0004, .0011])
        radius = np.array([.044, .046, .045])
        reference, tube = .04285, .0015
        theta = arc/reference
        point = np.column_stack([radius*np.sin(theta), radius*np.cos(theta), radius*0])
        exact = np.linalg.norm(point-np.array([0., reference+tube, 0.]), axis=1)-tube
        np.testing.assert_allclose(tube_distance(arc, radius, reference, tube), exact, atol=1e-15)

    def test_roll_never_occupies_the_ball_and_halves_cover_the_periodic_join(self):
        params = dict(center=[0., 0., 0.], radius=.0425, clearance=.0005,
                      sharedRim=self.contour, surfaceRoll=self.profile, upper=True)
        point = np.asarray(self.contour[0]['p'])
        ball = point/np.linalg.norm(point)*.0425
        self.assertGreater(float(field(params, ball[None])[0]), 0.)
        point *= (self.radius+.001)/self.radius
        self.assertLess(float(field(params, point[None])[0]), 0.)
        params['upper'] = False
        self.assertLess(float(field(params, point[None])[0]), 0.)


if __name__ == '__main__':
    unittest.main()
