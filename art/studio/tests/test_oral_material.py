"""Oral shading must not paint exterior cheek strips, lips or the tongue."""
import unittest

import numpy as np

from recon.oral_material import interior_faces
from recon.snout_fit import prepared_source, tongue_front


class OralMaterialTests(unittest.TestCase):
    def setUp(self):
        self.source = {'parts': [
            {'part': 'mouth', 'kind': 'stencil', 'op': 'carve', 'params': {
                'plane': 'xz', 'outline': [[-.04, .34], [.04, .34],
                                          [.04, .392], [-.04, .392]],
                'depth': [-.34, -.193], 'round': .002}},
            {'part': 'tongue', 'kind': 'mass', 'op': 'add-after', 'params': {
                'center': [0, -.234, .358], 'radii': [.018, .020, .008]}}]}

    def test_interior_is_dark_and_exterior_and_tongue_are_light(self):
        points = np.array([[.020, -.220, .370], [.035, -.225, .360],
                           [.028, -.242, .360], [0, -.234, .366],
                           [0, -.240, .410]])
        np.testing.assert_array_equal(interior_faces(points, self.source,
                                      {'recession': 0.}), [True, False, False, False, False])

    def test_tongue_edit_is_coupled_and_does_not_mutate_source(self):
        source = prepared_source(self.source, {'tongueRaise': .002, 'tongueWidth': 1.08})
        self.assertAlmostEqual(source['parts'][1]['params']['center'][2], .360)
        self.assertAlmostEqual(source['parts'][1]['params']['radii'][0], .01944)
        self.assertAlmostEqual(self.source['parts'][1]['params']['center'][2], .358)

    def test_current_aperture_wall_mask_keeps_external_skin_and_tongue_light(self):
        points = np.array([[.0398, -.220, .370], [.043, -.220, .370],
                           [.028, -.250, .360], [0, -.234, .366]])
        config = dict(recession=0., sourceApertureMask=True)
        np.testing.assert_array_equal(interior_faces(points, self.source, config),
                                      [True, False, False, False])

    def test_inner_wall_tag_does_not_override_tongue_protection(self):
        config = {'recession': 0., 'innerWalls': [
            {'part': 'mouth', 'kind': 'mass', 'params': {
                'center': [0, -.230, .365], 'radii': [.030, .040, .030]}}]}
        points = np.array([[0, -.234, .366], [.020, -.220, .370]])
        np.testing.assert_array_equal(interior_faces(points, self.source, config),
                                      [False, True])

    def test_tongue_envelope_leaves_the_visible_lobe_in_front_of_new_walls(self):
        points = np.array([[0, -.2, .358], [.018, -.2, .358], [.03, -.2, .358]])
        front = tongue_front(points, self.source)
        np.testing.assert_allclose(front[:2], [-.254, -.234], atol=1e-10)
        self.assertTrue(np.isneginf(front[2]))
