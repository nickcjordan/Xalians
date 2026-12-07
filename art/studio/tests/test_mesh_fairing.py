import unittest
import numpy as np
from recon.mesh_fairing import fair_mesh, fair_mesh_normal, curvature_operator, blend_replacement, replacement_halo, extend_surface_displacement


class MeshFairingTests(unittest.TestCase):
    def test_inverse_surface_motion_holds_an_interpolation_stencil_and_remote_anatomy(self):
        x,z=np.mgrid[-8:9,-8:9]
        source=np.column_stack([x.ravel(),np.zeros(x.size),z.ravel()]).astype(float)
        target=source.copy();target[:,1]=2.
        queries=np.array([[0.,0.,0.],[1.,1.,1.],[7.,2.,0.],[7.,40.,0.]])
        motion=extend_surface_displacement(source,target,queries,held_points=np.zeros((1,3)))
        np.testing.assert_array_equal(motion[:2],np.zeros((2,3)))
        np.testing.assert_allclose(motion[2],[0.,2.,0.],atol=1e-12)
        np.testing.assert_array_equal(motion[3],np.zeros(3))

    def test_field_restoration_preserves_the_effective_field_with_partial_coverage(self):
        base=np.array([-.2,.1,.3,-.1])
        values=np.array([.8,.7,-.6,.9]);coverage=np.array([1.,.5,0.,1.])
        held=np.array([.2,-.3,.4,-.5]);held_coverage=np.array([0.,.25,1.,1.]);weight=np.array([1.,.4,.7,0.])
        v,c=blend_replacement(values,coverage,held,held_coverage,weight)
        expected=(1-weight)*(base*(1-coverage)+values*coverage)+weight*(base*(1-held_coverage)+held*held_coverage)
        np.testing.assert_allclose(base*(1-c)+v*c,expected,atol=1e-15)
        self.assertEqual(c[0],0.)

    def test_interpolation_halo_never_replaces_covered_samples(self):
        coverage=np.zeros((9,9,9));coverage[4,4,4]=1.
        halo=replacement_halo(coverage,3)
        self.assertFalse(halo[4,4,4]);self.assertTrue(halo[4,4,7]);self.assertFalse(halo[4,4,8])
        self.assertEqual(coverage.sum(),1.)

    def test_connected_fairing_removes_a_join_and_keeps_anchors_exact(self):
        x,z=np.mgrid[-12:13,-12:13]
        p=np.column_stack([x.ravel(),np.exp(-((x.ravel()-3)/.8)**2),z.ravel()]).astype(float)
        q=np.arange(x.size).reshape(x.shape);a=q[:-1,:-1].ravel();b=q[1:,:-1].ravel();c=q[:-1,1:].ravel();d=q[1:,1:].ravel()
        f=np.concatenate([np.column_stack([a,b,c]),np.column_stack([b,d,c])])
        free=(abs(x.ravel())<9)&(abs(z.ravel())<9)
        actual,info=fair_mesh(p,f,free,4.)
        np.testing.assert_array_equal(actual[~free],p[~free])
        self.assertLess(actual[np.argmin((p[:,0]-3)**2+p[:,2]**2),1],.5)
        self.assertGreater(info['freeVertices'],0)

    def test_normal_field_fills_a_concave_join_and_never_retracts_or_slides(self):
        x,z=np.mgrid[-10:11,-10:11]
        p=np.column_stack([x.ravel(),np.exp(-(x.ravel()/1.5)**2),z.ravel()]).astype(float)
        q=np.arange(x.size).reshape(x.shape);a=q[:-1,:-1].ravel();b=q[1:,:-1].ravel();c=q[:-1,1:].ravel();d=q[1:,1:].ravel()
        f=np.concatenate([np.column_stack([a,b,c]),np.column_stack([b,d,c])])
        free=(abs(x.ravel())<8)&(abs(z.ravel())<8)
        actual,info=fair_mesh_normal(p,f,free,4.,2.)
        _,_,normal=curvature_operator(p,f)
        delta=actual-p;distance=np.sum(delta*normal,axis=1)
        np.testing.assert_array_equal(actual[~free],p[~free])
        self.assertGreaterEqual(distance.min(),-1e-12)
        np.testing.assert_allclose(delta,normal*distance[:,None],atol=1e-12)
        self.assertLess(actual[np.argmin(p[:,0]**2+p[:,2]**2),1],.8)
        self.assertTrue(info['solverConverged'])
