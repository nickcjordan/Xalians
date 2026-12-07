"""A local source edit can retain the native grid without clipping new skin."""
import unittest
import numpy as np
import parts


class FieldBoundsTests(unittest.TestCase):
    def test_local_blend_edit_retains_fixed_world_lattice_and_remote_values(self):
        body=dict(part='body',kind='mass',blend=.01,params=dict(center=[0,0,0],radii=[1,1,1]))
        addition=dict(part='face',kind='mass',blend=.4,params=dict(center=[.7,0,0],radii=[.3,.3,.3]))
        bounds=dict(origin=[-1.5,-1.5,-1.5],dims=[31,31,31])
        a,old,_=parts.build_field(parts.instances(dict(parts=[body])),.1,fixed_bounds=bounds)
        b,new,_=parts.build_field(parts.instances(dict(parts=[body,addition])),.1,fixed_bounds=bounds)
        np.testing.assert_array_equal(a,b)
        np.testing.assert_array_equal(old[:10],new[:10])
        self.assertLess(new[25,15,15],old[25,15,15])

    def test_fixed_bounds_cannot_silently_cut_through_skin(self):
        spec=dict(parts=[dict(part='body',kind='mass',blend=0,params=dict(center=[0,0,0],radii=[1,1,1]))])
        with self.assertRaisesRegex(ValueError,'exclude|intersect'):
            parts.build_field(parts.instances(spec),.1,fixed_bounds=dict(origin=[-.5,-.5,-.5],dims=[11,11,11]))

    def test_fixed_bounds_reject_fractional_dimensions_and_outside_components(self):
        body=dict(part='body',kind='mass',blend=0,params=dict(center=[0,0,0],radii=[.3,.3,.3]))
        outside=dict(part='outside',kind='mass',blend=0,params=dict(center=[3,0,0],radii=[.2,.2,.2]))
        with self.assertRaisesRegex(ValueError,'dimensions'):
            parts.build_field(parts.instances(dict(parts=[body])),.1,fixed_bounds=dict(origin=[-1,-1,-1],dims=[21.9,21,21]))
        with self.assertRaisesRegex(ValueError,'exclude'):
            parts.build_field(parts.instances(dict(parts=[body,outside])),.1,fixed_bounds=dict(origin=[-1,-1,-1],dims=[21,21,21]))
