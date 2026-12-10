import unittest
import numpy as np
from recon.orbital_surround import rim_and_caps, iris_frame,opening_curve,opening_coordinates
from recon.eyelids import section_lid_motion
from recon.orbital_surface import annular_surface
from recon.orbital_finish import lateral_delta
from parts.eyelid import sdf as lid_sdf
from parts.sweep import sdf as sweep_sdf


class OrbitalSurroundTests(unittest.TestCase):
    def test_medial_inset_keeps_lateral_contour_and_radial_inverse(self):
        phi=np.linspace(-np.pi,np.pi,721)
        h,v,_=opening_curve(phi,.0355,.0365,.0025,.003,.003,.006,.0008)
        original,_,_=opening_curve(phi,.0355,.0365,.0025,.003,.003,.006)
        np.testing.assert_array_equal(h[np.cos(phi)>=0],original[np.cos(phi)>=0])
        e,_=opening_coordinates(h,v,.0355,.0365,.0025,.003,.006,.003,.0008)
        np.testing.assert_allclose(e,1.,atol=3e-6)

    def test_closed_shared_sweep_is_identical_to_union_of_its_moving_halves(self):
        caps,_,ring=rim_and_caps([.0413,-.2083,.4358],.0425,[.342,-.939,.035],dict(
            rimRadius=.0017,sharedClosedRim=True))
        params=caps[0]['params']
        probes=np.concatenate([ring,ring+[0,.001,0],ring+[.001,0,.001]])
        full=dict(points=params['sharedRim'],samples=3,closed=True)
        whole=sweep_sdf(full,probes)
        halves=[sweep_sdf(dict(full,segmentRange=p['params']['rimSegments']),probes) for p in caps]
        np.testing.assert_array_equal(whole,np.minimum(*halves))

    def test_shared_upper_contour_inverts_at_all_angles_without_corner_taper(self):
        phi=np.linspace(-np.pi,np.pi,721)
        a,b,offset=.0355,.0365,.0025
        h,v,_=opening_curve(phi,a,b,offset,.003,.002,.006)
        for scale in (.9,1.,1.1):
            e,_=opening_coordinates(h*scale,offset+(v-offset)*scale,a,b,offset,.003,.006,.002)
            np.testing.assert_allclose(e,scale,atol=3e-6)
        c=np.array([.0413,-.2083,.4358])
        caps,_,points=rim_and_caps(c,.0425,[.342,-.939,.035],dict(
            openingRadii=[a,b],openingUp=offset,lowerRaise=.003,
            upperLidInset=.002,lateralExtension=.006,rimRadius=.0017,
            rimOutset=.0006,clearance=.00035,boundLateralRoot=True))
        np.testing.assert_allclose(np.linalg.norm(points-c,axis=1),.04455,atol=1e-12)
        for cap in caps:
            self.assertEqual(set(p['r'] for p in cap['params']['rim']),{.0017})
        np.testing.assert_allclose(caps[0]['params']['rim'][0]['p'],caps[1]['params']['rim'][-1]['p'])
        np.testing.assert_allclose(caps[0]['params']['rim'][-1]['p'],caps[1]['params']['rim'][0]['p'])

    def test_bounded_upper_root_removes_outboard_shell_sliver_and_keeps_roll(self):
        center=[.04129094575870946,-.20830441206343112,.4358251070891219]
        config=dict(openingRadii=[.0355,.0365],openingUp=.0025,lowerRaise=.003,
                    upperLidInset=.002,lateralExtension=.006,rimRadius=.0017,
                    rimOutset=.0006,clearance=.00035,lidThickness=.0012,
                    seamDrop=.006,seamGap=.0004,poleTaper=dict(start=.92,radius=.0005))
        caps,_,_=rim_and_caps(center,.0425,[.3420201433256687,-.9396926207859084,.035],config)
        probe=np.array([[.085,-.205,.440]])
        self.assertLess(float(lid_sdf(caps[0]['params'],probe)[0]),0.)
        config['boundLateralRoot']=True
        bounded,_,_=rim_and_caps(center,.0425,[.3420201433256687,-.9396926207859084,.035],config)
        self.assertGreater(float(lid_sdf(bounded[0]['params'],probe)[0]),0.)
        self.assertNotIn('sectionMaximum',bounded[1]['params'])
        np.testing.assert_array_equal(bounded[0]['params']['rim'],caps[0]['params']['rim'])
        points=np.array([p['p'] for p in bounded[0]['params']['rim']])
        self.assertTrue(np.all(lid_sdf(bounded[0]['params'],points)<0.))

    def test_lateral_contour_preserves_medial_edge_and_radial_inverse(self):
        phi=np.linspace(-np.pi,np.pi,337)
        h,v,n=opening_curve(phi,.0355,.0365,.0025,.003,lateral_extension=.004)
        bh,bv,_=opening_curve(phi,.0355,.0365,.0025,.003)
        np.testing.assert_array_equal(h[np.cos(phi)<=0],bh[np.cos(phi)<=0])
        np.testing.assert_array_equal(v,bv)
        np.testing.assert_allclose(np.linalg.norm(n,axis=1),1.)
        self.assertAlmostEqual(float(h.max()),.0395,places=8)
        for scale in (.8,1.,1.5):
            e,_=opening_coordinates(h*scale,.0025+(v-.0025)*scale,.0355,.0365,.0025,.003,.004)
            np.testing.assert_allclose(e,scale,atol=2e-6)

    def test_lateral_delta_holds_forehead_and_midline(self):
        origin=np.array([-.12,-.30,.38]);voxel=.004
        points=np.stack(np.meshgrid(*[origin[k]+np.arange(n)*voxel for k,n in enumerate((61,45,32))],indexing='ij'),axis=-1)
        values=(np.linalg.norm(points-[.05,-.21,.44],axis=-1)-.055).astype(np.float32)
        result,weight=lateral_delta(values,values,values+.001,origin,voxel,[.0413,-.2083,.4358],[.342,-.939,.035])
        held=(points[...,2]>=.482)|(abs(points[...,0])<=.024)
        np.testing.assert_array_equal(result[held],values[held])
        np.testing.assert_array_equal(result[weight==0],values[weight==0])
        self.assertGreater(float(abs(result-values).max()),.0001)

    def test_upper_lip_inset_preserves_lower_edge_and_seated_clearance(self):
        phi=np.linspace(-np.pi,np.pi,337)
        h,v,n=opening_curve(phi,.0355,.0365,.0025,.003,.002)
        bh,bv,_=opening_curve(phi,.0355,.0365,.0025,.003)
        np.testing.assert_array_equal(v[phi<=0],bv[phi<=0])
        np.testing.assert_array_equal(h,bh)
        np.testing.assert_allclose(np.linalg.norm(n,axis=1),1.)
        self.assertAlmostEqual(float(v.max()),.037,places=8)
        c=np.array([.0413,-.2083,.4358])
        caps,_,_=rim_and_caps(c,.0425,[.342,-.939,.035],dict(upperLidInset=.002))
        for cap in caps:
            points=np.array([p['p'] for p in cap['params']['rim']])
            np.testing.assert_allclose(np.linalg.norm(points-c,axis=1),.0441,atol=1e-12)

    def test_tapered_poles_fit_beneath_the_static_root_contact(self):
        center=np.array([.0413,-.2083,.4358]);radius=.0425;clearance=.00035
        config=dict(rimRadius=.0017,rimOutset=.0006,clearance=clearance,
            lidThickness=.0012,rootOverlap=.0002,poleTaper=dict(start=.92,radius=.0005))
        caps,_,_=rim_and_caps(center,radius,[.342,-.939,.035],config)
        contact=radius+clearance+config['lidThickness']+config['rootOverlap']
        for cap in caps:
            for p in (cap['params']['rim'][0],cap['params']['rim'][-1]):
                self.assertLess(np.linalg.norm(np.array(p['p'])-center)+p['r'],contact)
            self.assertEqual(max(p['r'] for p in cap['params']['rim']),.0017)

    def test_raised_lower_curve_shares_radial_coordinates_and_holds_upper_arc(self):
        phi=np.linspace(-np.pi,np.pi,337);a,b,offset=.0355,.0365,.0025
        h,v,n=opening_curve(phi,a,b,offset,.003)
        original_h,original_v,_=opening_curve(phi,a,b,offset)
        np.testing.assert_allclose(h[phi>=0],original_h[phi>=0],atol=1e-12)
        np.testing.assert_allclose(v[phi>=0],original_v[phi>=0],atol=1e-12)
        np.testing.assert_allclose(np.linalg.norm(n,axis=1),1.,atol=1e-12)
        for scale in (.8,1.,1.5):
            e,_=opening_coordinates(h*scale,offset+(v-offset)*scale,a,b,offset,.003)
            np.testing.assert_allclose(e,scale,atol=2e-6)
        self.assertAlmostEqual(float(v.min()),offset-b+.003,places=9)

    def test_missing_native_boundary_is_rejected_before_surface_construction(self):
        with self.assertRaisesRegex(ValueError, 'beyond the sampled native face'):
            annular_surface(np.ones((4,4,4)),np.array([-.02,-.02,-.02]),.01,
                np.zeros((2,2,2,3)),[.04,-.208,.436],.0425,[.342,-.939,.035],{})

    def test_larger_opening_does_not_expand_the_fixed_outer_footprint(self):
        origin=np.array([-.15,-.35,.30]);voxel=.01
        points=np.stack(np.meshgrid(*[origin[k]+np.arange(31)*voxel for k in range(3)],indexing='ij'),axis=-1)
        native=-(points[...,1]+.24)
        config=dict(openingRadii=[.0355,.0365],openingUp=.0025,
            footprintRadii=[.0335,.033],footprintUp=.005)
        values,weight,_=annular_surface(native,origin,voxel,points,[.04,-.208,.436],.0425,[0,-1,0],config)
        h=abs(points[...,0])-.04;v=points[...,2]-.436-.005
        phi=np.arctan2(v/.033,h/.0335)
        extent=1.5-.25*np.maximum(0,-np.sin(phi))**2
        outside=np.sqrt((h/.0335)**2+(v/.033)**2)>extent+.03
        np.testing.assert_array_equal(weight[outside],0.)
        np.testing.assert_allclose(values[outside],native[outside],atol=1e-8)
        self.assertGreater(float(weight.max()),.9)
        config['tailStart']=.4
        softened,soft_weight,_=annular_surface(native,origin,voxel,points,[.04,-.208,.436],.0425,[0,-1,0],config)
        upper=points[...,2]-.436>=.018
        np.testing.assert_array_equal(softened[upper],values[upper])
        np.testing.assert_array_equal(soft_weight[outside],0.)
        self.assertGreater(float(abs(softened-values).max()),.0001)

    def test_uniform_rim_sits_on_sphere_and_closes_to_shared_seam(self):
        c=np.array([.0413,-.2083,.4358]); gaze=[.342,-.939,.035]; radius=.0425
        caps,geometry,_=rim_and_caps(c,radius,gaze,{})
        for cap in caps:
            params=cap['params']; points=np.array([p['p'] for p in params['rim']])
            np.testing.assert_allclose(np.linalg.norm(points-c,axis=1),radius+.0016,atol=1e-12)
            self.assertEqual(set(p['r'] for p in params['rim']),{.001})
            rig=next(r for r in geometry['rig']['lids'] if r['object']==cap['name'])
            for amount in (0,.25,.5,.75,1):
                moved=section_lid_motion(points,c,rig['profileMotion'],amount)
                np.testing.assert_allclose(np.linalg.norm(moved-c,axis=1),np.linalg.norm(points-c,axis=1),atol=1e-12)
            closed=section_lid_motion(points,c,rig['profileMotion'],1.)
            axis,forward,up=iris_frame(gaze); h=(closed-c)@axis; angle=np.arctan2((closed-c)@up,(closed-c)@forward)
            profile=np.array(rig['profileMotion']['profile'])
            np.testing.assert_allclose(angle,np.interp(h,profile[:,0],profile[:,2]),atol=1e-10)

    def test_motion_rejects_nonorthogonal_frame(self):
        with self.assertRaises(ValueError): section_lid_motion([[1,0,0]],[0,0,0],{'axis':[1,0,0],'forward':[1,0,0],'up':[0,0,1],'profile':[[0,0,1]]})

    def test_right_lid_is_an_exact_motion_mirror(self):
        c=np.array([.0413,-.2083,.4358]); flip=np.array([-1,1,1])
        caps,geometry,_=rim_and_caps(c,.0425,[.342,-.939,.035],{})
        points=np.array([p['p'] for p in caps[0]['params']['rim']])
        left=next(r for r in geometry['rig']['lids'] if r['object']=='lid-upper-left')
        right=next(r for r in geometry['rig']['lids'] if r['object']=='lid-upper-right')
        for amount in (0,.5,1):
            a=section_lid_motion(points,c,left['profileMotion'],amount)
            b=section_lid_motion(points*flip,c*flip,right['profileMotion'],amount)
            np.testing.assert_allclose(a*flip,b,atol=1e-12)
