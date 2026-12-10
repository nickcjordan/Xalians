import unittest
import numpy as np
from recon.orbital_frames import rest_frames


class OrbitalFramesTest(unittest.TestCase):
    def test_new_margin_and_held_outer_endpoint(self):
        count = 72
        reference = dict(center=[0, 0, 0], axis=[1, 0, 0], forward=[0, -1, 0],
                         up=[0, 0, 1], offset=0, contactRadius=[.03]*count,
                         contactDepth=[.02]*count, tangent=[[1, 0]]*count,
                         normal=[[0, 1]]*count, length=[.02]*count)
        upper = dict(axis=[1, 0, 0], forward=[0, -1, 0], up=[0, 0, 1],
                     profile=[[-.06, 1., 0.], [.06, 1., 0.]])
        lower = dict(upper, profile=[[-.06, -1., 0.], [.06, -1., 0.]])
        frames = rest_frames(reference, upper, lower, .2)
        for i, frame in enumerate(frames):
            b, t, n = [np.asarray(frame[k]) for k in ['base', 'tangent', 'normal']]
            phi = i*2*np.pi/count
            outer = np.array([.05*np.cos(phi), -.02, .05*np.sin(phi)])
            np.testing.assert_allclose(b+t*frame['length'], outer, atol=1e-12)
            self.assertAlmostEqual(np.linalg.norm(n), 1.)
            self.assertAlmostEqual(float(n@t), 0., places=12)
        self.assertLess(frames[count//4]['base'][2], .03)
