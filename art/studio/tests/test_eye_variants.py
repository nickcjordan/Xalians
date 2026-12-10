import unittest
import numpy as np
from recon.eye_variants import (surface_variant, relaxed_motion, relaxed_skin,
                                combined_surface, resized_reference)
from recon.eyelids import section_lid_motion


class EyeVariantsTest(unittest.TestCase):
    def test_combo_order_and_protected_anatomy(self):
        c = np.array([.0413, -.2083, .4358])
        p = c+np.array([[0, -.0425, 0], [.02, -.035, .01]])
        hold = np.array([1., 0.])
        q = combined_surface(p, c, [0, -1, 0], hold)
        np.testing.assert_allclose(q[0], c+(p[0]-c)*.9+[0, .002, 0])
        np.testing.assert_array_equal(q[1], p[1])

    def test_bridge_trial_is_symmetric_and_local(self):
        c = np.array([.0413, -.2083, .4358])
        p = np.array([[0, -.23, .48], [.004, -.23, .48], [.02, -.23, .48]])
        p = np.vstack([p, p*[-1, 1, 1]])
        q = combined_surface(p, c, [0, -1, 0], np.ones(len(p)), True)
        np.testing.assert_allclose(q[3:], q[:3]*[-1, 1, 1])
        self.assertEqual(q[0, 0], 0.)
        plain = combined_surface(p, c, [0, -1, 0], np.ones(len(p)))
        np.testing.assert_array_equal(q[[2, 5]], plain[[2, 5]])

    def test_baked_rest_composes_with_remaining_blink(self):
        motion = dict(axis=[1, 0, 0], forward=[0, -1, 0], up=[0, 0, 1],
                      profile=[[-.06, 1., -.1], [.06, .8, .1]])
        p = np.array([[.02, -.03, .02], [-.01, -.02, .03]])
        rest = section_lid_motion(p, [0, 0, 0], motion, .243)
        remaining = relaxed_motion(motion, .243)
        for t in (0, .25, .5, .75, 1):
            actual = section_lid_motion(rest, [0, 0, 0], remaining, t)
            expected = section_lid_motion(p, [0, 0, 0], motion, .243+.757*t)
            np.testing.assert_allclose(actual, expected, atol=1e-14)

    def test_reference_translation_and_uniform_scale(self):
        original = dict(center=[1, 2, 3], offset=.01,
                        **{k: [.02, .03] for k in ('contactRadius', 'contactDepth',
                           'outerRadius', 'outerDepth', 'length')})
        transformed = resized_reference(original, .9, [0, .002, 0])
        np.testing.assert_allclose(transformed['center'], [1, 2.002, 3])
        np.testing.assert_allclose(transformed['contactRadius'], [.018, .027])
        self.assertEqual(original['center'], [1, 2, 3])

    def test_mirrored_seat_and_remote_holds(self):
        c = np.array([.0413, -.2083, .4358])
        p = np.array([c+[0, -.0425, 0], c+[.004, -.042, .005],
                      [0, -.28, .4], [.04, -.24, .35], [.2, -.1, .5]])
        p = np.vstack([p, p*np.array([-1, 1, 1])])
        q, w = surface_variant(p, c, [0, -1, 0], 'A', .002)
        np.testing.assert_allclose(q[0]-p[0], [0, .002, 0])
        np.testing.assert_array_equal(q[[2, 3, 4]], p[[2, 3, 4]])
        np.testing.assert_allclose(q[5:], q[:5]*[-1, 1, 1])

    def test_size_center_and_ratio(self):
        c = np.array([.0413, -.2083, .4358])
        p = c+np.array([[0, -.0425, 0], [.02, -.035, .01]])
        q, _ = surface_variant(p, c, [0, -1, 0], 'B', .1)
        np.testing.assert_allclose(q-c, (p-c)*.9)

    def test_relaxation_keeps_closed_seam(self):
        original = dict(profile=[[-1, 1., 0.], [1, .8, .1]])
        result = relaxed_motion(original, .2)
        np.testing.assert_allclose(np.array(result['profile'])[:, 1], [.8, .66])
        np.testing.assert_array_equal(np.array(result['profile'])[:, 2], [0, .1])
        self.assertEqual(original['profile'][0][1], 1.)

    def test_anterior_relaxation_holds_rear_skull(self):
        c = np.array([.0413, -.2083, .4358])
        p = c+np.array([[0, .020, .030], [0, -.030, .020]])
        upper = dict(axis=[1, 0, 0], forward=[0, -1, 0], up=[0, 0, 1],
                     profile=[[-.06, .8, 0], [.06, .8, 0]])
        lower = dict(upper, profile=[[-.06, -.8, 0], [.06, -.8, 0]])
        q, _ = relaxed_skin(p, c, [upper, lower], .2, .05, anterior_only=True)
        np.testing.assert_array_equal(q[0], p[0])
        self.assertGreater(np.linalg.norm(q[1]-p[1]), .001)
