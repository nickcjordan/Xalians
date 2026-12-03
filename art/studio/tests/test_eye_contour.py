import unittest

import numpy as np

from recon.eye_contour import aperture_from_mask, periodic, rim_geometry, form_patch, add_contact_roll, fair_region
from recon.grid_warp import trilinear


class EyeContourTests(unittest.TestCase):
    def test_outward_fairing_fills_a_dent_with_a_bound_and_pinned_contact(self):
        origin = np.array([-.06, -.30, .37])
        voxel = .002
        axes = [origin[k]+np.arange(n)*voxel for k, n in enumerate((61, 61, 71))]
        x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
        field = (-.24+.012*np.exp(-((x-.02)/.006)**2-((z-.42)/.006)**2)-y
                 +np.zeros((61, 61, 71))).astype(np.float32)
        config = {'patches': [{'sigma': .005, 'region': {'center': [.02, -.24, .42],
                               'radii': [.016, .02, .018], 'fade': .65}}],
                  'holdBelow': .408, 'noseBehind': -.262,
                  'eyeCenter': [.043, -.199, .436], 'eyeRadius': .0375,
                  'outwardOnly': True, 'maximumFill': .002}
        result, _, _ = fair_region(origin, voxel, field, np.zeros_like(field), config)
        self.assertLess(float(np.min(result-field)), -.0001)
        self.assertTrue(np.all(result <= field))
        self.assertGreaterEqual(float(np.min(result-field)), -.00200001)
        np.testing.assert_array_equal(result[:, :, axes[2] <= .408], field[:, :, axes[2] <= .408])
        np.testing.assert_array_equal(result[:, axes[1] <= -.262, :], field[:, axes[1] <= -.262, :])
        distance = np.sqrt((abs(x)-.043)**2+(y+.199)**2+(z-.436)**2)
        np.testing.assert_array_equal(result[distance <= .0415], field[distance <= .0415])

    def test_upper_bound_pins_crown_when_the_fairing_kernel_crosses_it(self):
        origin = np.array([-.06, -.30, .37])
        voxel = .002
        axes = [origin[k]+np.arange(n)*voxel for k, n in enumerate((61, 61, 71))]
        x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
        field = (-.23-.008*np.exp(-(x/.02)**2-((z-.495)/.008)**2)-y
                 +np.zeros((61, 61, 71))).astype(np.float32)
        config = {'patches': [{'sigma': .006, 'region': {'center': [0, -.23, .495],
                               'radii': [.05, .04, .025], 'fade': .65}}],
                  'holdBelow': .458, 'holdAbove': .498, 'upperFade': .007,
                  'noseBehind': -.262, 'eyeCenter': [.043, -.199, .436], 'eyeRadius': .0375}
        result, _, _ = fair_region(origin, voxel, field, np.zeros_like(field), config)
        self.assertGreater(float(np.max(abs(result-field))), .0001)
        np.testing.assert_array_equal(result[:, :, axes[2] >= .498], field[:, :, axes[2] >= .498])

    def test_bridge_fairing_rounds_a_peak_and_pins_anatomy_and_contact(self):
        origin = np.array([-.06, -.30, .37])
        voxel = .002
        axes = [origin[k]+np.arange(n)*voxel for k, n in enumerate((61, 61, 71))]
        x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
        front = -.23-.01*np.exp(-(x/.006)**2-((z-.42)/.006)**2)
        field = (front-y+np.zeros((61, 61, 71))).astype(np.float32)
        config = {'patches': [{'sigma': .0045, 'region': {'center': [0, -.245, .42],
                               'radii': [.032, .035, .025], 'fade': .65}}],
                  'holdBelow': .408, 'noseBehind': -.262,
                  'eyeCenter': [.043, -.199, .436], 'eyeRadius': .0375}
        result, _, _ = fair_region(origin, voxel, field, np.zeros_like(field), config)
        self.assertGreater(result[30, 30, 25]-field[30, 30, 25], .0002)
        np.testing.assert_array_equal(result[:, :, axes[2] <= .408], field[:, :, axes[2] <= .408])
        np.testing.assert_array_equal(result[:, axes[1] <= -.262, :], field[:, axes[1] <= -.262, :])
        distance = np.sqrt((abs(x)-.043)**2+(y+.199)**2+(z-.436)**2)
        np.testing.assert_array_equal(result[distance <= .0415], field[distance <= .0415])
        np.testing.assert_array_equal(result[:, :, axes[2] >= .46], field[:, :, axes[2] >= .46])

    def test_clearance_does_not_cut_away_the_intended_under_ball_tuck(self):
        origin = np.array([.02, -.238, -.008])
        voxel = .0005
        field = np.full((51, 61, 33), .05, np.float32)
        coverage = np.ones_like(field)
        phi = np.arange(48)*2*np.pi/48
        theta = np.full(48, np.radians(50.))
        center = np.array([0., -.199, 0.])
        config = {'eyeCenter': center.tolist(), 'eyeRadius': .0375,
                  'rim': {'lowerRadius': .0014, 'upperRadius': .0018, 'overlap': .0008,
                           'blend': .0015}}
        points, _, _, _ = rim_geometry(phi, theta, center, .0375, config['rim'])
        direction = (points[0]-center)/np.linalg.norm(points[0]-center)
        query = (center+direction*(.0375-.0006))[None, :]
        cut_back, _, _ = add_contact_roll(origin, voxel, field, coverage, phi, theta, config)
        config.update(clearance=-.0012, contactBlend=.0003)
        tucked, _, _ = add_contact_roll(origin, voxel, field, coverage, phi, theta, config)
        self.assertGreater(trilinear(origin, voxel, cut_back, query, 1000.)[0], 0.)
        self.assertLess(trilinear(origin, voxel, tucked, query, 1000.)[0], 0.)

    def test_contact_clip_exposes_the_roll_without_changing_remote_parent_skin(self):
        origin = np.array([-.06, -.27, -.06])
        voxel = .002
        axes = [origin[k]+np.arange(61)*voxel for k in range(3)]
        x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
        screen = np.sqrt(x*x+z*z)
        field = np.maximum(-.240-y, .027-screen)+np.zeros((61, 61, 61))
        coverage = np.ones_like(field)
        phi = np.arange(48)*2*np.pi/48
        config = {'eyeCenter': [0, -.199, 0], 'eyeRadius': .0375,
                  'rim': {'lowerRadius': .0014, 'upperRadius': .0018, 'blend': .0015},
                  'contactClip': {'outerFade': .00125, 'gap': .0015, 'blend': .002}}
        result, _, _ = add_contact_roll(origin, voxel, field.astype(np.float32), coverage,
                                        phi, np.full(48, np.arcsin(.027/.0375)), config)
        self.assertLess(field[44, 16, 30], 0.)
        self.assertGreater(result[44, 16, 30], 0.)
        self.assertAlmostEqual(result[30, 16, 55], field[30, 16, 55], places=6)

    def test_contact_roll_changes_only_its_covered_neighborhood(self):
        origin = np.array([-.09, -.27, .37])
        voxel = .003
        axes = [origin[k]+np.arange(n)*voxel for k, n in enumerate((61, 51, 51))]
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
        head = np.linalg.norm(points-[0, -.16, .44], axis=-1)-.09
        folded = points.copy()
        folded[..., 0] = abs(folded[..., 0])
        ball = np.linalg.norm(folded-[.04, -.20, .436], axis=-1)
        field = np.maximum(head, .0377-ball).astype(np.float32)
        coverage = np.ones_like(field)
        coverage[:, :, axes[2] < .395] = 0.
        phi = np.arange(48)*2*np.pi/48
        config = {'eyeCenter': [.04, -.20, .436], 'eyeRadius': .0375,
                  'rim': {'lowerRadius': .0014, 'upperRadius': .0018}}
        result, _, _ = add_contact_roll(origin, voxel, field, coverage, phi,
                                        np.full(48, np.radians(50.)), config)
        np.testing.assert_array_equal(result[coverage == 0], field[coverage == 0])
        np.testing.assert_array_equal(result[:, :, axes[2] > .49], field[:, :, axes[2] > .49])
        self.assertGreater(float(np.max(abs(result-field))), .00001)

    def test_capsule_patch_preserves_remote_and_protected_fields(self):
        origin = np.array([-.09, -.27, .37])
        voxel = .01
        axes = [origin[k]+np.arange(n)*voxel for k, n in enumerate((19, 15, 16))]
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
        native = (np.linalg.norm((points-[0, -.16, .44])/[.1, .09, .08], axis=-1)-1.).astype(np.float32)*.08
        phi = np.arange(48)*2*np.pi/48
        theta = np.full(48, np.radians(50.))
        config = {'eyeCenter': [.04, -.20, .436], 'eyeRadius': .0375,
                  'rim': {'lowerRadius': .0014, 'upperRadius': .0018},
                  'holdBelow': .395,
                  'protect': [{'box': [[-.05, .04], [-.35, -.245], [.30, .43]],
                               'ramp': [.008, .008, .008]}]}
        # This test uses the coarse grid only to inspect the region support.
        result, coverage, _ = form_patch(origin, voxel, native, native, phi, theta, config)
        np.testing.assert_array_equal(result[coverage == 0], native[coverage == 0])
        np.testing.assert_allclose(result, result[::-1], atol=1e-6)
        self.assertTrue(np.all(coverage[:, :, axes[2] < .395] == 0))

    def test_render_contour_uses_the_connected_aperture_and_fills_highlights(self):
        y, x = np.indices((161, 161))
        mask = ((x-80)/43.)**2+((y-80)/54.)**2 < 1.
        mask[65:72, 85:92] = False
        mask[3:8, 3:8] = True
        phi, theta, component, _ = aperture_from_mask(mask, [80, 80], 60.)
        self.assertTrue(component[68, 88])
        self.assertFalse(component[5, 5])
        radii = 60.*np.sin(theta)
        self.assertAlmostEqual(radii[0], 43., delta=1.)
        self.assertAlmostEqual(radii[len(phi)//4], 54., delta=1.)
        curve = periodic(phi, theta)
        self.assertAlmostEqual(float(curve(0)), float(curve(2*np.pi)), places=12)
        self.assertAlmostEqual(float(curve(0, 1)), float(curve(2*np.pi, 1)), places=12)

    def test_rim_center_offset_preserves_inner_projected_edge_and_ball_contact(self):
        phi = np.arange(48)*2*np.pi/48
        theta = np.full(48, np.radians(50.))
        points, tube, _, radius = rim_geometry(phi, theta, [0, 0, 0], .0375,
                                              {'lowerRadius': .0014, 'upperRadius': .0018})
        projected_inner = np.linalg.norm(points[:, [0, 2]], axis=1)-tube
        np.testing.assert_allclose(projected_inner, .0375*np.sin(theta), atol=1e-12)
        np.testing.assert_allclose(radius-tube, .0373, atol=1e-12)
