"""The opening hold must not preserve an unwanted external chin silhouette."""
import unittest
import numpy as np
from recon.mouth_aperture import aperture_vertices, visible_edges


class MouthApertureTests(unittest.TestCase):
    def test_inner_air_contour_is_held_but_outer_chin_flank_is_free(self):
        def wedge(z):
            return [[-.01, -.25, z], [.01, -.25, z], [0, -.24, z+.01], [0, -.26, z+.01]]
        p = np.array(wedge(.370)+wedge(.3335))
        f = np.array([[0, 1, 2], [1, 0, 3], [4, 5, 6], [5, 4, 7]])
        def mass(key, center, radii, op='add'):
            return dict(part=key, kind='mass', op=op, params=dict(center=center, radii=radii))
        facial = dict(parts=[mass('mouth', [0, -.24, .36], [.03, .05, .02], 'carve'),
                             mass('nose', [0, -.28, .4], [.01]*3),
                             mass('tongue', [0, -.24, .35], [.005]*3)])
        held, info = aperture_vertices(p, f, facial, dict(recession=0.), [[0, 1, 0]],
                                      visible_vertices=np.ones(len(p), bool))
        self.assertTrue(held[0] and held[1])
        self.assertFalse(held[4] or held[5])
        self.assertEqual(info['candidateEdges'], 1)

    def test_a_hidden_fold_is_not_a_visible_aperture_hold(self):
        p = np.array([[-.01, -.25, .37], [.01, -.25, .37],
                      [-.01, -.23, .37], [.01, -.23, .37]])
        # A current front skin sheet at y=-.25 occludes the rear fold.
        def ray_cast(origin, direction):
            t = (-.25-origin[1])/direction[1]
            return origin+t*direction
        actual = visible_edges(p, np.array([[0, 1], [2, 3]]), [0, 1, 0], ray_cast)
        np.testing.assert_array_equal(actual, [[0, 1]])
