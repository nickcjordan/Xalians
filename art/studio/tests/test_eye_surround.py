"""Regression checks for the curved aperture and spherical sliding motion."""
import unittest
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

from recon.eye_surround import (frame, opening_latitude, target_field, make_lids,
                               fill_enclosed_air, local_surround_coverage, aperture_support)
from recon.eye_surround import clip_displacement
from recon.eyelids import rotate_lid, triangle_radii, composite_skin_values
from recon.orbital_loft import voxel_inside, sample_loft


class SurroundTests(unittest.TestCase):
    def test_contact_limiter_reaches_permitted_target_and_caps_large_changes(self):
        delta=np.array([-.010,-.003,0.,.003,.010])
        result=clip_displacement(delta,.0045)
        np.testing.assert_allclose(result,[-.0045,-.003,0.,.003,.0045])
        x=np.linspace(.0035,.0055,1001);y=clip_displacement(x,.0045)
        self.assertTrue(np.all(np.diff(y)>=0.))
        self.assertLessEqual(y.max(),.0045)

    def test_rounded_window_has_smooth_oval_height_and_closed_lateral_end(self):
        c=self.config();c['ellipseWindow']=dict(lateralEnd=.6,upperFraction=.79,lowerFraction=.76)
        q=np.linspace(-.999,.599,1000);t=(q+.2)/.8
        for upper,height in [(True,.79),(False,.76)]:
            vertical=np.sqrt(1-q*q)*np.sin(opening_latitude(q,c,upper))
            np.testing.assert_allclose(vertical,height*np.sqrt(1-t*t),atol=1e-12)
            self.assertEqual(opening_latitude(.6,c,upper),0.)
            self.assertTrue(np.isfinite(opening_latitude(-1.,c,upper)))

    def test_triangle_distance_grid_replaces_point_distance_without_changing_sign(self):
        inside=np.zeros((3,3,3),bool);inside[2,2,2]=True
        loft=dict(origin=np.zeros(3),voxel=.01,inside=inside,distanceGrid=np.full((3,3,3),.002),
                  center=np.zeros(3),frame=(np.array([1.,0,0]),np.array([0.,1.,0])))
        points=np.array([[.01,.01,.01],[.02,.02,.02]])
        result=sample_loft(loft,points,np.full(2,100.),dict(skinInnerRadius=.001))
        np.testing.assert_allclose(result,[.002,-.002])

    def test_collision_field_uses_actual_coverage(self):
        native=np.array([.003,.003,.003,np.inf]);patch=np.array([-.003,-.003,-.003,np.inf])
        result=composite_skin_values(native,patch,np.array([0.,.25,1.,0.]))
        np.testing.assert_allclose(result[:3],[.003,.0015,-.003])
        self.assertEqual(result[3],np.inf)

    def test_contact_override_ends_before_held_brow(self):
        from scipy.spatial import cKDTree
        c=self.config();c.update(construction='loft',loftOuterFade=.012,
            browHold=dict(height=.447,heightFade=.008,behind=-.205,depthFade=.012))
        points=np.array([[.043,-.235,.468],[-.043,-.235,.468],[.043,-.235,.480]])
        loft=dict(rimTree=cKDTree(points[:1]),outerAngles=[-np.pi,np.pi],outerRadii=[1.,1.])
        with patch('recon.orbital_loft.sample_loft',return_value=np.zeros(3)):
            _,before=target_field(points,np.zeros(3),c,loft)
            c['contactOverride']=dict(inner=.004,outer=.012,maximum=.0045)
            _,after=target_field(points,np.zeros(3),c,loft)
        np.testing.assert_array_equal(before,0.)
        np.testing.assert_allclose(after,[1.,1.,0.],atol=1e-12)

    def test_lateral_rounding_leaves_front_and_closes_native_endpoint(self):
        c=self.config();before=opening_latitude(np.array([-.9,-.5,0.]),c)
        c['lateralRound']=[.4,.6]
        np.testing.assert_allclose(opening_latitude(np.array([-.9,-.5,0.]),c),before)
        self.assertGreater(opening_latitude(.55,c),opening_latitude(.59,c))
        np.testing.assert_array_equal(opening_latitude(np.array([.6,.8,1.]),c),0.)

    def test_support_uses_lid_aperture_and_preserves_radial_clearance(self):
        c = self.config();h,f=frame(c);center=np.asarray(c['eyeCenter'])
        directions=np.array([f, -f, np.array([0.,0.,-1.])])
        points=center+directions*(c['skinRadius']-.0005)
        values=aperture_support(points,c)
        self.assertGreater(values[0],0.)
        self.assertLess(values[1],0.)
        np.testing.assert_allclose(values,aperture_support(points*[-1,1,1],c))
        self.assertGreater(aperture_support(np.array([center+f*.038]),c)[0],0.)

    def test_fitted_root_stays_inside_static_clearance(self):
        from parts.eyelid import sdf
        c=self.config();c['rootThickness']=[.00345,.00345]
        selection=make_lids(c);center=np.asarray(c['eyeCenter']);h,f=frame(c)
        for row in selection['parts']:
            params=row['params'];sign=1. if params['upper'] else -1.
            angle=float(opening_latitude(0.,c,params['upper']))+.7
            direction=np.cos(angle)*f+sign*np.sin(angle)*np.array([0.,0.,1.])
            limit=params['outerRadiusLimit']
            probes=center+np.array([limit-.0001,limit+.0001])[:,None]*direction
            values=sdf(params,probes)
            self.assertLess(values[0],0.)
            self.assertGreater(values[1],0.)

    def test_native_restore_preserves_remote_bridge_and_brow(self):
        config = dict(eyeCenter=[.043, -.199, .436], contactRadii=[.0435, .049],
                      lowerRegion=dict(center=[.038, -.234, .409],
                                       radii=[.042, .044, .028], fade=.65))
        points = np.array([[.043, -.241, .436], [.016, -.244, .447],
                           [.043, -.238, .480], [.038, -.234, .409],
                           [.070, -.242, .390]])
        weight = local_surround_coverage(points, config)
        np.testing.assert_array_equal(weight, [1., 0., 0., 1., 0.])
        np.testing.assert_array_equal(weight, local_surround_coverage(points*[-1, 1, 1], config))

    def test_enclosed_air_cleanup_preserves_open_air_and_uncovered_pockets(self):
        values = np.full((9, 9, 9), -.001)
        values[0] = .001; values[:, 1, 1] = .001
        values[3, 3, 3] = .001; values[6, 6, 6] = .001
        coverage = np.ones_like(values); coverage[6, 6, 6] = 0.
        result, filled, remaining = fill_enclosed_air(values, coverage)
        self.assertLess(result[3, 3, 3], 0.)
        self.assertEqual(result[6, 6, 6], values[6, 6, 6])
        np.testing.assert_array_equal(result[:, 1, 1], values[:, 1, 1])
        self.assertEqual(len(filled), 1); self.assertEqual(len(remaining), 1)

    def test_repair_keeps_balls_and_remote_parts_and_replaces_lids_once(self):
        path = Path(__file__).resolve().parents[1]/'blockout/hypnopet/sculpt.py'
        loader = importlib.util.spec_from_file_location('surround_sculpt', path)
        sculpt = importlib.util.module_from_spec(loader); loader.loader.exec_module(sculpt)
        fixed = [dict(part='eyes', kind='mass', separate=True, params=dict(center=[.043, -.199, .436])),
                 dict(part='mouth', kind='grid', params=dict(file='held-mouth.npz'))]
        old = dict(part='lids', kind='eyelid', separate=True, params=dict(old=True))
        new = dict(part='lids', kind='eyelid', separate=True, params=dict(new=True))
        replacement = dict(part='lids', kind='grid', op='replace-after')
        selection = dict(parts=[new], replaceAfter=[replacement], geometry=dict(rig=dict(mode='spherical-profile')))
        with patch.object(sculpt, 'Path') as factory:
            factory.return_value.read_text.return_value = json.dumps(selection)
            result = sculpt.eyesurround(dict(parts=[*fixed, old]))
        self.assertEqual(result['parts'], [*fixed, replacement, new])
        self.assertEqual(result['eyelids'], selection['geometry'])

    def test_loft_scan_conversion_matches_analytic_box(self):
        low = np.array([-.0086, -.014, -.0018]); high = np.array([.016, .0058, .0196])
        vertices = np.array([[x, y, z] for x in [low[0], high[0]]
                             for y in [low[1], high[1]] for z in [low[2], high[2]]])
        faces = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5],
                          [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6],
                          [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
        loft = dict(vertices=vertices, faces=faces)
        origin = np.array([-.025, -.025, -.025]); shape = np.array([12, 12, 12]); voxel = .005
        voxel_inside(loft, origin, shape, voxel)
        grid = np.stack(np.meshgrid(*[origin[k]+np.arange(shape[k])*voxel for k in range(3)], indexing='ij'), axis=-1)
        expected = np.all((grid > low) & (grid < high), axis=-1)
        np.testing.assert_array_equal(loft['inside'], expected)

    def config(self):
        return dict(eyeCenter=[.043, -.199, .436], eyeRadius=.0375, yawDegrees=67.6,
                    medialDegrees=39., lateralDegrees=94., profileMid=.32, profileWidth=.254,
                    skinRadius=.0427, skinInnerRadius=.0417, parentPlane=-.020, parentBlend=.010,
                    surroundBlend=.010, edgeBlend=.001,
                    cheek=dict(center=[.043, -.212, .360], radii=[.065, .085, .050]), cheekBlend=.014,
                    influence=[.058, .078], midlineHold=[.003, .012], height=[.390, .483],
                    lowerFade=.016, upperFade=.005, frontHold=-.282, frontFade=.012,
                    lidRim=[.0017, .0015], lidThickness=[.0025, .002], lidClearance=.0007,
                    closingGapDegrees=4., seamDegrees=-10.)

    def test_curved_opening_and_remote_holds(self):
        c = self.config()
        self.assertGreater(opening_latitude(.5, c), opening_latitude(-.5, c))
        points = np.array([[.043, -.240, .436], [-.043, -.240, .436],
                           [.043, -.240, .500], [0., -.240, .436], [.043, -.280, .380]])
        target, coverage = target_field(points, np.zeros(5), c)
        self.assertAlmostEqual(target[0], target[1])
        np.testing.assert_array_equal(coverage[2:], 0.)
        # Opening center is empty and the near-sphere support is active.
        self.assertGreater(target[0], 0.)
        self.assertEqual(coverage[0], 1.)

    def test_sliding_motion_retains_radius_and_axis_coordinate(self):
        rng = np.random.default_rng(52)
        c = self.config(); h, f = frame(c)
        points = rng.normal(size=(1000, 3))
        points *= .040/np.linalg.norm(points, axis=1)[:, None]
        center = np.array(c['eyeCenter']); points += center
        rig = make_lids(c)['geometry']['rig']['lids'][0]
        for amount in np.linspace(0., 1., 9):
            moved = rotate_lid(points, center, h, rig['closedDegrees'], amount, rig['closedProfile'])
            np.testing.assert_allclose(np.linalg.norm(moved-center, axis=1), .040, atol=1e-14)
            np.testing.assert_allclose((moved-center)@h, (points-center)@h, atol=1e-14)

    def test_lid_margins_meet_along_one_shared_curve(self):
        c = self.config(); selection = make_lids(c); h, f = frame(c)
        seam = []
        for row, rig in zip(selection['parts'], selection['geometry']['rig']['lids'][::2]):
            points = np.array([p['p'] for p in row['params']['rim']])
            moved = rotate_lid(points, rig['pivot'], rig['axis'], rig['closedDegrees'], 1., rig['closedProfile'])
            rel = moved-np.array(c['eyeCenter'])
            lat = np.arctan2(rel[:, 2], rel@f)
            seam.append(lat[2:-2])
        # The tube centers straddle the same seam by the authored angular gap.
        np.testing.assert_allclose((seam[0]+seam[1])*.5, np.radians(c['seamDegrees']), atol=2e-4)
        np.testing.assert_allclose(seam[0]-seam[1], np.radians(c['closingGapDegrees']), atol=2e-4)

    def test_mirrored_sliding_blink_matches_left(self):
        c = self.config(); selection = make_lids(c)
        for part, left, right in zip(selection['parts'], selection['geometry']['rig']['lids'][::2],
                                     selection['geometry']['rig']['lids'][1::2]):
            points = np.array([p['p'] for p in part['params']['rim']])
            for amount in np.linspace(0., 1., 9):
                a = rotate_lid(points, left['pivot'], left['axis'], left['closedDegrees'], amount, left['closedProfile'])
                b = rotate_lid(points*[-1., 1., 1.], right['pivot'], right['axis'], right['closedDegrees'], amount, right['closedProfile'])
                np.testing.assert_allclose(a*[-1., 1., 1.], b, atol=1e-14)

    def test_closed_rim_tubes_make_contact(self):
        c = self.config(); selection = make_lids(c); curves = []
        for part, rig in zip(selection['parts'], selection['geometry']['rig']['lids'][::2]):
            points = np.array([p['p'] for p in part['params']['rim']])
            curves.append(rotate_lid(points, rig['pivot'], rig['axis'], rig['closedDegrees'], 1., rig['closedProfile']))
        gap = np.linalg.norm(curves[0]-curves[1], axis=1)-sum(c['lidRim'])
        self.assertLess(gap.max(), 0.)


if __name__ == '__main__':
    unittest.main()
