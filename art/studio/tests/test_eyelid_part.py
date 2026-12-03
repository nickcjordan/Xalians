"""Independent spherical caps stay clear of the eye under rigid blinking."""
import unittest

import numpy as np

from parts import Instance
from parts.eyelid import sdf, minimum_swept_projection, swept_radius_limit
from recon.eyelids import rotate_lid, triangle_radii


class SphericalCapTests(unittest.TestCase):
    def setUp(self):
        self.params = {'center': [.043, -.199, .436], 'radius': .0375,
            'clearance': .0008, 'thickness': .0024, 'upper': True,
            'lengthRadians': 3., 'profile': [[-.045, 1.1], [.045, 1.1]],
            'rim': [{'p': [.01, -.215, .46], 'r': .0025},
                    {'p': [.043, -.217, .47], 'r': .0025},
                    {'p': [.077, -.215, .46], 'r': .0025}]}

    def test_closed_cap_part_validates_and_contains_no_ball(self):
        part = Instance({'part': 'lids', 'kind': 'eyelid', 'params': self.params,
                         'separate': True, 'name': 'lid-upper-left', 'material': 'clay'})
        rng = np.random.default_rng(20)
        direction = rng.normal(size=(3000, 3))
        direction /= np.linalg.norm(direction, axis=1)[:, None]
        points = self.params['center']+direction*rng.uniform(0., .0375, (3000, 1))
        self.assertTrue(np.all(part.sdf(points) > 0.))

    def test_rotation_preserves_edges_and_complete_triangle_clearance(self):
        center = np.asarray(self.params['center'])
        triangles = center+np.array([[[0., -.0384, 0.], [.001, -.0384, 0.], [0., -.0384, .001]],
                                      [[.01, -.0378, 0.], [.011, -.0378, 0.], [.01, -.0378, .001]]])
        before = triangle_radii(triangles, center)
        original_edges = np.linalg.norm(triangles[:, 1]-triangles[:, 0], axis=1)
        for amount in np.linspace(0., 1., 11):
            moved = rotate_lid(triangles.reshape(-1, 3), center, [.94, .342, 0.], 130., amount).reshape(-1, 3, 3)
            np.testing.assert_allclose(triangle_radii(moved, center), before, atol=1e-14)
            np.testing.assert_allclose(np.linalg.norm(moved[:, 1]-moved[:, 0], axis=1), original_edges, atol=1e-14)

    def test_two_rims_with_same_shape_meet_after_rigid_rotations(self):
        center = np.asarray(self.params['center'])
        x = np.linspace(-.035, .035, 41)
        radial = np.sqrt(.041**2-x*x)
        latitude = .12*np.cos(x/.035)
        def rim(angle):
            return center+np.column_stack([x, -radial*np.cos(latitude+angle), radial*np.sin(latitude+angle)])
        upper, lower = rim(1.15), rim(-1.1)
        closed_upper = rotate_lid(upper, center, [1., 0., 0.], np.degrees(2.0))
        closed_lower = rotate_lid(lower, center, [1., 0., 0.], -np.degrees(.25))
        np.testing.assert_allclose(closed_upper, closed_lower, atol=1e-14)

    def test_cap_root_is_solid_and_open_front_has_no_membrane(self):
        center = np.asarray(self.params['center'])
        radius = .0394
        interior = center+np.array([[0., -radius*np.cos(1.7), radius*np.sin(1.7)]])
        aperture = center+np.array([[0., -radius, 0.]])
        self.assertLess(sdf(self.params, interior)[0], 0.)
        self.assertGreater(sdf(self.params, aperture)[0], 0.)

    def test_root_flare_leaves_lip_and_inner_clearance_unchanged(self):
        params = self.params
        params['outerProfile'] = {'q': [-1., 1.], 'offset': [0., 1., 2., 3.],
                                  'radii': [[.0407, .0407, .05, .05]]*2}
        center = np.asarray(params['center'])
        def point(offset, radius):
            angle = 1.1+offset
            return center+np.array([[0., -radius*np.cos(angle), radius*np.sin(angle)]])
        self.assertGreater(sdf(params, point(.2, .045))[0], 0.)
        self.assertLess(sdf(params, point(2., .045))[0], 0.)
        self.assertGreater(sdf(params, point(2., .0375))[0], 0.)
        lo, hi = Instance({'part': 'lids', 'kind': 'eyelid', 'params': params}).bounds()
        self.assertTrue(np.all(hi-center >= .053-1e-12))

    def test_sweep_limit_holds_midline_at_intermediate_rotations(self):
        params = self.params
        params['sweepHold'] = {'axis': [.752, .659, 0.], 'closedDegrees': 87., 'minimumX': .0005}
        rng = np.random.default_rng(21)
        directions = rng.normal(size=(300, 3))
        directions /= np.linalg.norm(directions, axis=1)[:, None]
        limits = np.minimum(.06, swept_radius_limit(params, directions))
        points = np.array(params['center'])+directions*limits[:, None]
        for amount in np.linspace(0., 1., 101):
            moved = rotate_lid(points, params['center'], params['sweepHold']['axis'], 87., amount)
            self.assertGreaterEqual(float(moved[:, 0].min()), .0005-1e-12)

    def test_swept_projection_matches_dense_search_for_both_directions(self):
        vectors = np.array([[.3, -.5, .8], [-.7, .2, .5]])
        for degrees in (87., -45., 450.):
            exact = minimum_swept_projection(vectors, [.7, .7, 0.], [1., 0., 0.], degrees)
            sampled = np.array([rotate_lid(vectors, [0., 0., 0.], [.7, .7, 0.], degrees, t)[:, 0]
                                for t in np.linspace(0., 1., 4001)]).min(0)
            self.assertTrue(np.all(exact <= sampled+1e-12))
            np.testing.assert_allclose(exact, sampled, atol=2e-6)

    def test_nearly_collinear_triangle_does_not_project_onto_distant_plane(self):
        triangle = np.array([[[.04, 0., 0.], [.04, .00001, 0.],
                              [.040000001, .00002, 0.]]])
        self.assertAlmostEqual(float(triangle_radii(triangle, [0., 0., 0.])[0]), .04)


if __name__ == '__main__':
    unittest.main()
