"""Cheek chart continuity, compact support, symmetry, and globe clearance."""
import unittest
import copy
import tempfile
from pathlib import Path

import numpy as np

from recon.undereye import chart_sample, cheek_target, orbital_target, validate_bounds, cheek_pullback, validate_warp, prepare, preserve_front_air


class UnderEyeTests(unittest.TestCase):
    def setUp(self):
        self.config = dict(center=[.043, -.199, .436], axis=[1., 0., 0.],
                           forward=[0., -1., 0.], anchorRadius=.0417,
                           cavityRadius=.0405, lowerAngleDegrees=65.,
                           cheekBlend=.023, fullRadius=.052, radialFade=.016,
                           upperHold=.001, upperFade=.010, backHold=-.055,
                           backFade=.016, frontFull=.065, frontFade=.015,
                           midlineHold=.004, midlineFade=.007,
                           bottomHold=.378, bottomFade=.012)
        self.chart = dict(origin=[-.10, -.10], step=.01,
                          depth=np.full((21, 21), .044))

    def test_chart_interpolates_a_plane(self):
        chart = dict(origin=[0., 0.], step=1.,
                     depth=np.array([[0., 3.], [2., 5.]]))
        np.testing.assert_allclose(chart_sample(chart, [.25, .75], [.5, .2]), [2., 2.1])

    def test_shelf_retracts_to_the_lid_and_recovers_cheek(self):
        center = np.asarray(self.config['center'])
        sine = np.sin(np.radians(65.))
        z = -self.config['anchorRadius']*sine
        front = self.config['anchorRadius']*np.cos(np.radians(65.))
        target, weight = cheek_target([center+[0., -front, z]], self.config, self.chart)
        self.assertAlmostEqual(target[0], 0., places=10)
        self.assertEqual(weight[0], 1.)
        # Away from the opening, the target recovers the native cheek chart.
        target, _ = cheek_target([center+[0., -.044, -.07]], self.config, self.chart)
        self.assertAlmostEqual(target[0], 0., places=10)

    def test_spherical_interior_stays_empty(self):
        rng = np.random.default_rng(23)
        offsets = rng.normal(size=(1000, 3))
        offsets *= rng.uniform(0., .0404, (1000, 1))/np.linalg.norm(offsets, axis=1)[:, None]
        target, _ = cheek_target(offsets+self.config['center'], self.config, self.chart)
        self.assertTrue(np.all(target > 0.))

    def test_remote_holds_and_reflection(self):
        points = np.array([[.043, -.20, .49], [.043, -.20, .37],
                           [0., -.23, .40], [.15, -.15, .43]])
        _, weight = cheek_target(points, self.config, self.chart)
        np.testing.assert_array_equal(weight, 0.)
        points = np.array([[.025, -.235, .401], [.061, -.224, .413]])
        target, weight = cheek_target(points, self.config, self.chart)
        mirrored_target, mirrored_weight = cheek_target(points*[-1., 1., 1.], self.config, self.chart)
        np.testing.assert_array_equal(target, mirrored_target)
        np.testing.assert_array_equal(weight, mirrored_weight)

    def test_protected_anatomy_has_a_smooth_zero_influence_region(self):
        self.config['protect'] = [dict(center=[.043, -.22, .40],
                                       radii=[.01, .01, .01], fade=.5)]
        points = np.array([[.043, -.22, .40], [.048, -.22, .40],
                           [.053, -.22, .40], [.053001, -.22, .40]])
        _, weight = cheek_target(points, self.config, self.chart)
        np.testing.assert_allclose(weight[:3], 0., atol=1e-12)
        self.assertLess(weight[-1], 1e-6)

    def test_sample_box_cannot_clip_an_active_patch(self):
        self.config['bounds'] = [[-.16, -.30, .37], [.16, -.10, .449]]
        validate_bounds(self.config, self.chart)
        self.config['upperHold'] = -.018
        with self.assertRaisesRegex(ValueError, 'sampling-box face'):
            validate_bounds(self.config, self.chart)

    def test_orbital_support_fills_tissue_and_aperture_cuts_old_shelf(self):
        config = dict(self.config, mode='orbital', supportRadius=.043,
                      supportBlend=.011, upperCenter=.003, upperSideRise=.018,
                      aperture=dict(azimuth=[0., np.pi], screenRadius=[.032, .032]))
        center = np.asarray(config['center'])
        # Missing tissue outside the ball and outside the aperture is supplied.
        p = center+np.array([0., -.012, -.040])
        target, _ = orbital_target([p], [.030], config)
        self.assertLess(target[0], 0.)
        # A native shelf in front of the lower eye is removed by that same cut.
        p = center+np.array([0., -.055, -.034])
        target, _ = orbital_target([p], [-.020], config)
        self.assertGreater(target[0], 0.)

    def test_support_only_cut_preserves_native_tissue_and_guards_the_iris(self):
        config = dict(self.config, mode='orbital', supportRadius=.043,
                      supportBlend=.011, upperCenter=.003, upperSideRise=.018,
                      apertureOrder='support-only', apertureGuard=.002,
                      aperture=dict(azimuth=[0., np.pi], screenRadius=[.032, .032]))
        center = np.asarray(config['center'])
        # The support's aperture cannot excavate the existing cheek in front.
        target, _ = orbital_target([center+[0., -.055, -.034]], [-.020], config)
        self.assertLess(target[0], 0.)
        # Every ray within the accepted front aperture keeps the native field.
        points = center+np.array([[0., -.050, -.020], [0., -.030, -.025]])
        _, weight = orbital_target(points, [0., 0.], config)
        np.testing.assert_array_equal(weight, 0.)
        # No support enters the spherical lid interior.
        target, _ = orbital_target([center+[0., -.02, -.02]], [-.02], config)
        self.assertGreater(target[0], 0.)

    def test_crest_warp_retracts_compactly_and_reflects_exactly(self):
        config = dict(self.config, warp=dict(center=[0., .040, -.038],
                      radii=[.050, .028, .022], amount=.004, fade=.7))
        center = np.asarray(config['center'])
        points = center+np.array([[0., -.040, -.038], [.03, 0., -.02]])
        moved = cheek_pullback(points, config)
        np.testing.assert_allclose(moved[0]-points[0], [0., -.004, 0.])
        np.testing.assert_array_equal(moved[1], points[1])
        np.testing.assert_allclose(cheek_pullback(points*[-1., 1., 1.], config),
                                   moved*[-1., 1., 1.])

    def test_spherical_band_exists_behind_the_lower_rim_and_at_the_corner(self):
        config = dict(self.config, mode='orbital', construction='spherical-band',
                      supportRadius=.043, supportBlend=.011,
                      upperCenter=.006, upperSideRise=.018,
                      bandAngleDegrees=-67., bandLengthRadians=2.4,
                      sideBandStart=.036,
                      aperture=dict(azimuth=[0., np.pi], screenRadius=[.032, .032]))
        center = np.asarray(config['center'])
        beta = np.radians(-80.)
        points = center+np.array([[0., -.043, 0.],
                   [0., -.0417*np.cos(beta), .0417*np.sin(beta)],
                   [.040, -.012, 0.]])
        target, _ = orbital_target(points, [0., 0., 0.], config)
        self.assertGreater(target[0], 0.)
        self.assertLess(target[1], 0.)
        self.assertLess(target[2], 0.)
        # The authored band does not recut or depend on native cheek values.
        other, _ = orbital_target(points, [-.03, -.02, -.01], config)
        np.testing.assert_array_equal(target, other)

    def test_front_guard_allows_hidden_wrap_behind_the_globe(self):
        config = dict(self.config, mode='orbital', supportRadius=.043,
                      supportBlend=.011, upperCenter=.006, upperSideRise=.018,
                      apertureOrder='support-only', apertureGuard=.002,
                      guardFrontOnly=True, eyeRadius=.0375,
                      aperture=dict(azimuth=[0., np.pi], screenRadius=[.032, .032]))
        center = np.asarray(config['center'])
        points = center+np.array([[0., -.050, -.020], [0., .020, -.020]])
        _, weight = orbital_target(points, [0., 0.], config)
        self.assertEqual(weight[0], 0.)
        self.assertEqual(weight[1], 1.)

    def test_medial_band_reaches_the_measured_cup_angle_without_widening_outer_band(self):
        config = dict(self.config, mode='orbital', construction='spherical-band',
                      supportRadius=.043, supportBlend=.011,
                      upperCenter=.006, upperSideRise=.018,
                      bandAngleDegrees=-67., medialBandAngleDegrees=-35.,
                      bandLengthRadians=2.4, sideBandStart=.036,
                      aperture=dict(azimuth=[0., np.pi], screenRadius=[.032, .032]))
        rho = np.sqrt(.042**2-.020**2)
        beta = np.radians(-45.)
        points = np.asarray(config['center'])+np.array([
            [-.020, -rho*np.cos(beta), rho*np.sin(beta)],
            [.020, -rho*np.cos(beta), rho*np.sin(beta)]])
        target, _ = orbital_target(points, [0., 0.], config)
        self.assertLess(target[0], 0.)
        self.assertGreater(target[1], 0.)

    def test_warp_validation_rejects_a_possible_fold(self):
        config = dict(self.config, warp=dict(center=[0., .040, -.038],
                      radii=[.050, .028, .022], amount=.004, fade=.7))
        self.assertLess(validate_warp(config), 1.)
        config['warp']['amount'] = .040
        with self.assertRaisesRegex(ValueError, 'fold'):
            validate_warp(config)

    def test_complete_fairing_recipe_preserves_frozen_source_and_remote_field(self):
        import parts
        spec = {'parts': [{'part': 'head', 'kind': 'mass', 'blend': 0.,
                'params': {'center': [0., -.18, .41], 'radii': [.10, .08, .08]}}]}
        original = copy.deepcopy(spec)
        config = dict(self.config, mode='orbital', construction='spherical-band',
                      supportRadius=.043, supportBlend=.011, bandUnion=True,
                      upperCenter=.006, upperSideRise=.018,
                      bandAngleDegrees=-67., bandLengthRadians=2.4,
                      sideBandStart=.036, voxel=.01,
                      bounds=[[-.16, -.30, .37], [.16, -.10, .475]],
                      aperture=dict(azimuth=[0., np.pi], screenRadius=[.032, .032]))
        region = dict(center=[.074, -.211, .431], radii=[.04, .04, .031], fade=.4)
        config['nativeFair'] = dict(sigma=.006, region=region)
        config['finalFair'] = dict(sigma=.004, region=region)
        config.update(preserveFrontVisibility=True, apertureGuard=.002, guardFrontOnly=True)
        with tempfile.TemporaryDirectory() as folder:
            patch = prepare(spec, config, Path(folder)/'test')
            source = next(p for p in Path(folder).glob('native-*.npz')
                          if '-metric' not in p.name and '-fair' not in p.name)
            with np.load(patch['params']['file']) as result, np.load(source) as frozen:
                origin, voxel, native = frozen['origin'], float(frozen['voxel']), frozen['values']
                axes = [origin[k]+np.arange(native.shape[k])*voxel for k in range(3)]
                points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1).reshape(-1, 3)
                expected = parts.union_at(parts.instances(spec), points).reshape(native.shape).astype(np.float32)
                np.testing.assert_array_equal(native, expected)
                remote = result['coverage'] == 0.
                np.testing.assert_array_equal(result['values'][remote], native[remote])
                self.assertEqual(spec, original)

    def test_visibility_guard_allows_removing_old_rim_but_blocks_new_iris_occlusion(self):
        original = np.array([-.001, .002, .002])
        candidate = np.array([.003, -.003, -.003])
        visibility = np.array([0., 0., 1.])
        result = preserve_front_air(original, candidate, visibility)
        np.testing.assert_allclose(result, [.003, .002, -.003])
        np.testing.assert_array_equal(original, [-.001, .002, .002])


if __name__ == '__main__':
    unittest.main()
