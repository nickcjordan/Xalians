"""Dependency and coordinate checks for current-source face construction."""
import unittest
import tempfile
from pathlib import Path
import numpy as np

import parts
from recon.face_construction import split_source, staged_field, periodic, apply_orbit, orbital_profiles, sample_current_field


class FaceConstructionTests(unittest.TestCase):
    def test_single_aperture_does_not_keep_an_independent_side_air_pocket(self):
        def cavity(plane):
            return dict(part='mouth', kind='stencil', op='carve',
                        params=dict(plane=plane, outline=[[0, 0], [1, 0], [0, 1]], depth=[-1, 1]))
        source = dict(parts=[cavity('xz'), cavity('yz')])
        config = dict(skullSupport=False, singleAperture=True, edits=[dict(
            part='mouth', kind='stencil', op='carve', plane='yz', params=dict(depth=[-2, 2]))])
        _, face = split_source(source, config)
        self.assertEqual([p['params']['plane'] for p in face['parts']], ['xz'])
        _, unchanged = split_source(source, dict(skullSupport=False))
        self.assertEqual(len(unchanged['parts']), 2)

    def test_last_lattice_slice_cannot_become_a_meter_of_air(self):
        from recon.grid_warp import trilinear, smooth01
        origin = np.array([-.14, -.325, .300])
        values = np.full((3, 3, 251), -.002, np.float32)
        points = np.array([[origin[0], origin[1], origin[2]+250*.001],
                           [origin[0], origin[1], .55001]])
        self.assertEqual(trilinear(origin, .001, values, points[:1], 1.)[0], 1.)
        actual = sample_current_field(origin, .001, values, points)
        self.assertAlmostEqual(actual[0], -.002, places=8)
        self.assertEqual(actual[1], 1.)
        # Zero coverage at the endpoint still blends its bad value into the
        # preceding cell, cutting solid horn support before any native fairing.
        collar = .5*smooth01(np.array([.001/.015]))[0]
        old_mid = .5*(-.002+1.)
        fixed_mid = .5*(-.002+actual[0])
        self.assertGreater((1-collar)*(-.002)+collar*old_mid, 0.)
        self.assertLess((1-collar)*(-.002)+collar*fixed_mid, 0.)

    def test_old_results_and_eye_cuts_are_removed_but_ear_input_is_explicit(self):
        def p(key, kind='mass', op='add', **extra):
            return dict(part=key, kind=kind, op=op,
                        params=dict(center=[0, 0, 0], radii=[1, 1, 1]), **extra)
        ear = p('body', 'grid', 'replace-after')
        source = dict(parts=[p('body'), ear, p('head', op='carve'), p('eyes', op='carve-after'),
            p('lids', 'sweep'), p('lids', 'grid', 'replace-after'), p('mouth', 'grid', 'add-after'),
            p('nose', 'grid', 'add-after'), p('mouth'), p('chin'), p('tongue', op='add-after')])
        base, face = split_source(source, dict(skullSupport=False))
        self.assertEqual([p['part'] for p in base['parts']], ['body', 'body'])
        self.assertEqual(base['parts'][-1], ear)
        self.assertEqual([p['part'] for p in face['parts']], ['mouth', 'chin', 'tongue'])
        self.assertEqual(source['parts'][8]['part'], 'mouth')

    def test_facial_add_is_evaluated_after_ear_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'ear.npz'
            np.savez(path, origin=[-2., -2., -2.], voxel=1.,
                     values=np.full((5, 5, 5), .2), coverage=np.ones((5, 5, 5)))
            base = parts.instances(dict(parts=[dict(part='body', kind='grid', op='replace-after', blend=0.,
                params=dict(file=str(path), clip=dict(center=[0, 0, 0], radii=[5, 5, 5])))]))
            face = parts.instances(dict(parts=[dict(part='mouth', kind='mass', blend=0.,
                params=dict(center=[0, -1, 0], radii=[.5, .5, .5]))]))
            point = np.array([[0, -1.25, 0]])
            self.assertGreater(parts.union_at(base+face, point)[0], 0)
            self.assertLess(staged_field(base, face, point)[0], 0)

    def test_periodic_interpolation_has_no_angle_seam(self):
        phi = np.array([-1e-9, 2*np.pi-1e-9, 0., 2*np.pi])
        value = periodic(np.array([1., 2., 3., 4.]), phi)
        np.testing.assert_allclose(value, 1., atol=1e-8)

    def test_aperture_roof_comes_from_current_pad_volume(self):
        base = parts.instances(dict(parts=[dict(part='head', kind='mass', blend=0.,
            params=dict(center=[0, 0, 0], radii=[2, 2, 2]))]))
        pad = dict(part='mouth', kind='mass', op='add', blend=0., role='aperture-roof-support',
                   params=dict(center=[0, -1, .5], radii=[.3, .3, .3]))
        cavity = dict(part='mouth', kind='mass', op='carve', blend=0.,
                      params=dict(center=[0, -1, 0], radii=[.8, .8, .8]))
        points = np.array([[0, -1, .5], [0, -1, -.5]])
        value = staged_field(base, parts.instances(dict(parts=[pad, cavity])), points)
        self.assertLess(value[0], 0.)
        self.assertGreater(value[1], 0.)

    def test_baked_face_is_cut_from_body_without_cutting_ear_or_horn_inputs(self):
        body = dict(part='body', kind='grid', params=dict(file='body.npz', cuts=[]))
        ear = dict(part='body', kind='grid', op='replace-after', params=dict(file='ear.npz'))
        horn = dict(part='horn', kind='mass', params=dict(center=[0, 0, 1], radii=[.1, .1, .1]))
        base, face = split_source(dict(parts=[body, ear, horn]), dict(cleanBodyFace=True))
        self.assertEqual(len(base['parts'][0]['params']['cuts']), 1)
        self.assertEqual(base['parts'][1], ear)
        self.assertEqual(base['parts'][2], horn)
        self.assertEqual(body['params']['cuts'], [])
        self.assertEqual(sum(p['part']=='head' for p in face['parts']), 2)

    def test_baked_muzzle_cannot_survive_as_hidden_positive_support(self):
        with tempfile.TemporaryDirectory() as folder:
            origin = np.array([-.05, -.30, .35])
            q = np.stack(np.meshgrid(*[origin[k]+np.arange(21)*.005 for k in range(3)],
                                     indexing='ij'), -1)
            values = np.linalg.norm((q-[0., -.25, .395])/[.03, .02, .025], axis=-1)-1
            path = Path(folder)/'body.npz'
            np.savez(path, origin=origin, voxel=.005, values=values*.02)
            body = dict(part='body', kind='grid', params=dict(file=str(path),
                clip=dict(center=[0., -.20, .40], radii=[.5, .5, .5]), cuts=[]))
            point = np.array([[0., -.265, .395]])
            original = parts.union_at(parts.instances(dict(parts=[body])), point)
            base, _ = split_source(dict(parts=[body]), dict(cleanBodyFace=True))
            cleaned = parts.union_at(parts.instances(base), point)
            self.assertLess(original[0], 0.)
            self.assertGreater(cleaned[0], 0.)

    def test_root_underturn_uses_polygon_instead_of_radial_interpolation(self):
        n = 144
        ref = dict(center=[0, 0, 0], axis=[1, 0, 0], forward=[0, -1, 0], up=[0, 0, 1],
                   offset=.0025, contactRadius=[.035]*n, contactDepth=[.025]*n,
                   outerRadius=[.047]*n, outerDepth=[.060]*n,
                   config=dict(height=.0028, crest=.004, shoulder=.009, innerStartSlope=.6))
        profile = orbital_profiles(ref, lambda q: -q[:, 1]-.060, {})
        polygon = profile['polygons'][0]
        self.assertTrue(np.any(np.diff(polygon[:, 0]) < 0))
        points = np.column_stack([polygon[:24, 0], -polygon[:24, 1],
                                  np.full(24, ref['offset'])])
        # The production orbit is on the front of a head at positive height.
        points[:, 2] += .435
        ref['center'][2] = .435
        value = apply_orbit(np.full(24, .02), points, profile)
        np.testing.assert_allclose(value, 0., atol=1e-9)


if __name__ == '__main__':
    unittest.main()
