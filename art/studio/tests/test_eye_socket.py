import unittest
import copy
import tempfile
from pathlib import Path

import numpy as np

from recon.eye_socket import bounded_coverage, curved_native_coverage, fair_field, redistance, remove_sampled_islands, prepare


class EyeSocketTests(unittest.TestCase):
    def test_curved_native_restoration_pins_inner_skin_and_fades_without_corners(self):
        origin = np.array([-.1, -.02, -.1])
        source = np.full((201, 3, 201), .7, np.float32)
        config = {'center': [0., 0.], 'radii': [.08, .06], 'inner': .5}
        result = curved_native_coverage(origin, .001, source, config)
        self.assertEqual(result[100, 1, 100], 0.)
        self.assertEqual(result[139, 1, 100], 0.)
        self.assertGreater(result[160, 1, 100], 0.)
        self.assertLess(result[160, 1, 100], .7)
        np.testing.assert_array_equal(result[180:, :, :], source[180:, :, :])
        np.testing.assert_allclose(result, result[::-1], atol=1e-7)
        np.testing.assert_array_equal(result[:, 0], result[:, 2])
        self.assertLess(result[141, 1, 100], .002)
        self.assertTrue(np.all(result <= source))

    def test_curved_restoration_keeps_the_existing_upper_brow_exact(self):
        origin = np.array([-.1, -.02, -.1])
        source = np.full((201, 3, 201), .7, np.float32)
        config = {'center': [0., 0.], 'radii': [.08, .06], 'inner': .5,
                  'holdAbove': .01, 'upperFade': .01}
        result = curved_native_coverage(origin, .001, source, config)
        np.testing.assert_array_equal(result[:, :, 110:], source[:, :, 110:])
        self.assertEqual(result[100, 1, 99], 0.)
        self.assertGreater(result[100, 1, 105], 0.)
        self.assertLess(result[100, 1, 105], .7)

    def test_curved_restoration_keeps_the_center_profile_exact(self):
        source = np.ones((201, 3, 201), np.float32)
        config = {'center': [0., 0.], 'radii': [.08, .06], 'inner': .5,
                  'midlineHold': [.006, .012]}
        result = curved_native_coverage(np.array([-.1, -.02, -.1]), .001, source, config)
        np.testing.assert_array_equal(result[94:107], source[94:107])
        self.assertEqual(result[113, 1, 100], 0.)
        self.assertGreater(result[109, 1, 100], 0.)
        self.assertLess(result[109, 1, 100], 1.)

    def test_lateral_native_restoration_is_symmetric_and_keeps_lower_wrap(self):
        source = np.ones((201, 3, 151), np.float32)
        config = {'center': [.08, .47], 'radii': [.035, .055], 'inner': .8,
                  'mirror': True, 'holdAbove': .465, 'upperFade': .003}
        result = curved_native_coverage(np.array([-.1, -.02, .36]), .001, source, config)
        np.testing.assert_allclose(result, result[::-1], atol=1e-7)
        self.assertEqual(result[180, 1, 80], 0.)
        np.testing.assert_array_equal(result[:, :, :55], source[:, :, :55])
        np.testing.assert_array_equal(result[60:141], source[60:141])

    def test_coverage_fades_inside_all_six_edges_without_widening_source(self):
        source = np.ones((21, 21, 21), np.float32)
        source[10, 10, 10] = .3
        region = {'box': [[-.08, .08]]*3, 'ramp': [.04]*3}
        weight = bounded_coverage(np.full(3, -.1), .01, source, region)
        for axis in range(3):
            for edge in (2, 18):
                self.assertLess(np.max(np.take(weight, edge, axis=axis)), 1e-12)
            # The ramp is genuinely fractional and smooth next to each face.
            for first, second in ((3, 4), (17, 16)):
                a = [10]*3
                b = a.copy()
                a[axis], b[axis] = first, second
                self.assertGreater(weight[tuple(a)], 0.)
                self.assertLess(weight[tuple(a)], weight[tuple(b)])
                self.assertLess(weight[tuple(b)], 1.)
        self.assertAlmostEqual(weight[10, 10, 10], .3)
        self.assertTrue(np.all(weight <= source))
        np.testing.assert_array_equal(source[0], np.ones((21, 21)))

    def test_muzzle_protection_pins_native_skin_below_the_bridge(self):
        source = np.ones((21, 21, 21), np.float32)
        region = {'box': [[-.1, .1]]*3, 'ramp': [.02]*3}
        shield = {'box': [[-.05, .05], [-.2, .02], [-.2, .02]],
                  'ramp': [.02]*3}
        weight = bounded_coverage(np.full(3, -.1), .01, source, region, [shield])
        self.assertEqual(weight[10, 6, 6], 0.)
        self.assertEqual(weight[10, 6, 15], 1.)
        self.assertGreater(weight[10, 6, 11], 0.)
        self.assertLess(weight[10, 6, 11], 1.)
        np.testing.assert_allclose(weight, weight[::-1], atol=1e-7)

    def test_source_cache_is_bound_to_the_original_geometry(self):
        with tempfile.TemporaryDirectory() as folder:
            spec = {'parts': [{'part': 'body', 'kind': 'mass', 'blend': 0.,
                               'params': {'center': [0, 0, 0], 'radii': [.04]*3}}]}
            original = copy.deepcopy(spec)
            config = {'voxel': .01, 'bounds': [[-.06]*3, [.06]*3], 'sigma': 0.,
                      'eyeCenter': [.04, 0, 0], 'eyeRadius': .01, 'clearance': 0.,
                      'region': {'center': [.04, 0, 0], 'radii': [.03]*3},
                      'stripOrbit': True, 'cacheSource': True, 'finalPatch': True}
            first = prepare(spec, config, Path(folder)/'first')
            second = prepare(spec, config, Path(folder)/'second')
            a = np.load(first[0]['params']['file'])['values']
            b = np.load(second[0]['params']['file'])['values']
            np.testing.assert_array_equal(a, b)
            self.assertEqual(len(list(Path(folder).glob('source-*.npz'))), 1)
            spec['parts'][0]['params']['radii'] = [.05]*3
            third = prepare(spec, config, Path(folder)/'third')
            c = np.load(third[0]['params']['file'])['values']
            self.assertGreater(np.max(abs(a-c)), .001)
            self.assertEqual(len(list(Path(folder).glob('source-*.npz'))), 2)
            self.assertEqual(original['parts'][0]['params']['radii'], [.04]*3)

    def test_cleanup_removes_only_single_sample_specks_inside_full_coverage(self):
        values = np.ones((17, 17, 17), np.float32)
        values[2:7, 2:7, 2:7] = -1.
        values[12, 12, 12] = -.1
        values[14, 2, 2] = -.1
        coverage = np.ones_like(values)
        coverage[14, 2, 2] = 0.
        result, removed = remove_sampled_islands(values, coverage)
        self.assertEqual(removed, [[12, 12, 12]])
        self.assertGreater(result[12, 12, 12], 0.)
        np.testing.assert_array_equal(result[2:7, 2:7, 2:7], values[2:7, 2:7, 2:7])
        self.assertEqual(result[14, 2, 2], values[14, 2, 2])

    def test_paired_fade_has_a_smooth_midline(self):
        origin = np.array([-.01, -.001, -.001])
        native = np.full((21, 3, 3), .02, np.float32)
        config = {'sigma': 0., 'pairedWeight': True,
                  'region': {'center': [.04, 0, 0], 'radii': [.06, .04, .04], 'fade': .5},
                  'eyeCenter': [.04, 0, 0], 'eyeRadius': .01, 'clearance': 0.}
        _, weight = fair_field(origin, .001, native, config)
        w = weight[:, 1, 1]
        np.testing.assert_allclose(w, w[::-1], atol=1e-12)
        # A cusp scales linearly with step size; this paired fade is quadratic.
        self.assertGreater(abs(w[12]-w[10]), 3*abs(w[11]-w[10]))

    def test_redistance_recovers_depth_in_a_compressed_csg_interior(self):
        origin = np.full(3, -.06)
        axis = np.arange(61)*.002-.06
        points = np.stack(np.meshgrid(axis, axis, axis, indexing='ij'), axis=-1)
        actual = np.linalg.norm(points, axis=-1)-.04
        compressed = np.where(actual < -.002, -.002+.01*(actual+.002), actual).astype(np.float32)
        result = redistance(origin, .002, compressed)
        self.assertAlmostEqual(result[30, 30, 30], -.04, delta=.001)
        self.assertAlmostEqual(result[50, 30, 30], 0., delta=1e-7)
        np.testing.assert_array_equal(result < 0, compressed < 0)

    def test_bounded_fairing_holds_remote_skin_and_mirrors_both_eyes(self):
        origin = np.array([-.10, -.10, -.10])
        voxel = .005
        axes = [origin[k]+np.arange(41)*voxel for k in range(3)]
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
        native = (np.linalg.norm(points, axis=-1)-.07).astype(np.float32)
        config = {'sigma': .008, 'offset': -.002,
                  'region': {'center': [.04, -.04, .02], 'radii': [.035]*3, 'fade': .5},
                  'eyeCenter': [.04, -.04, .02], 'eyeRadius': .02, 'clearance': .0003}
        result, weight = fair_field(origin, voxel, native, config)
        np.testing.assert_array_equal(result[weight == 0], native[weight == 0])
        np.testing.assert_allclose(result, result[::-1], atol=1e-8)
        self.assertGreater(float(np.max(abs(result-native))), .001)

    def test_full_weight_keeps_clearance_inside_the_ball(self):
        origin = np.full(3, -.04)
        native = np.full((41, 41, 41), -.02, np.float32)
        config = {'sigma': .004,
                  'region': {'center': [0, 0, 0], 'radii': [.035]*3, 'fade': .3},
                  'eyeCenter': [0, 0, 0], 'eyeRadius': .02, 'clearance': .0003}
        result, weight = fair_field(origin, .002, native, config)
        axes = [origin[k]+np.arange(41)*.002 for k in range(3)]
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
        inside = np.linalg.norm(points, axis=-1) < .02
        self.assertTrue(np.all(weight[inside] == 1.))
        self.assertTrue(np.all(result[inside] >= .0003-1e-8))

    def test_concentric_wrap_is_open_in_front_and_covers_the_back(self):
        origin = np.full(3, -.06)
        native = np.full((61, 61, 61), .03, np.float32)
        config = {'sigma': 0.,
                  'region': {'box': [[-.08, .08]]*3, 'ramp': [.01]*3},
                  'eyeCenter': [0, 0, 0], 'eyeRadius': .0375, 'clearance': .0002,
                  'wrap': {'thickness': .0025, 'axis': [0, -1, 0],
                           'degrees': 58, 'blend': .010, 'edgeBlend': .0015}}
        result, _ = fair_field(origin, .002, native, config)
        self.assertGreater(result[30, 11, 30], .01)
        self.assertLess(result[30, 49, 30], 0.)
        self.assertGreater(result[30, 30, 30], .037)


if __name__ == '__main__':
    unittest.main()
