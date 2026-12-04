import unittest
import numpy as np
from recon.orbital_surround import rim_and_caps, iris_frame,opening_curve,opening_coordinates
from recon.eyelids import section_lid_motion
from recon.orbital_surface import annular_surface


class OrbitalSurroundTests(unittest.TestCase):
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
