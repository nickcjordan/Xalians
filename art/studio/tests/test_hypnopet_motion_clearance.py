"""The internal roof split has compact support and opposite center sides."""
import unittest
import numpy as np
from readiness.hypnopet_motion_clearance import roof_delta


class RoofClearanceTests(unittest.TestCase):
    def test_duplicate_center_vertices_follow_their_own_surface_side(self):
        p = np.array([[0., -.213, .383], [-.001, -.213, .383],
                      [0., -.213, .383], [.001, -.213, .383],
                      [0., -.27, .38], [.05, -.213, .383]])
        edges = np.array([[0, 1], [2, 3], [1, 4], [3, 5]])
        delta = roof_delta(p, edges)
        self.assertLess(delta[0, 0], 0.)
        self.assertGreater(delta[2, 0], 0.)
        self.assertLessEqual(abs(delta).max(), .000001)
        np.testing.assert_array_equal(delta[:, 1:], 0.)
        np.testing.assert_array_equal(delta[4:], 0.)


if __name__ == '__main__':
    unittest.main()


class ClosedKeyTests(unittest.TestCase):
    def test_displacement_is_relative_to_bound_rest(self):
        from readiness.hypnopet_face import v39_key
        raw = np.array([[0., -.25, .375], [0., -.125, .25]])
        bound = raw + 2**-25
        target = bound.copy()
        target[0, 2] += .015625
        result = v39_key(raw, bound, target)
        np.testing.assert_array_equal(result-raw, target-bound)
        self.assertEqual(result.dtype, np.float32)
        with self.assertRaises(ValueError):
            v39_key(raw, bound, target[:1])

    def test_split_is_limited_to_the_measured_center_strip(self):
        p = np.array([[.0005, -.213, .383], [.00001, -.213, .386],
                      [.00001, -.224, .383], [.00001, -.206, .383]])
        np.testing.assert_array_equal(roof_delta(p, np.array([[0, 1], [2, 3]])), 0.)

    def test_bare_rig_look_channels_are_bounded_float_placeholders(self):
        from unittest.mock import Mock
        from readiness.hypnopet_face import install_look_controls

        class Armature(dict):
            def id_properties_ui(self, name):
                return metadata[name]

        rig = Armature()
        expected = {'fur_glow': 1., 'horn_glow': 0., 'horn_phase': 0.}
        metadata = {name: Mock() for name in expected}
        install_look_controls(rig)
        self.assertEqual(rig, expected)
        for name, value in rig.items():
            self.assertIs(type(value), float)
            ui = metadata[name].update.call_args.kwargs
            self.assertEqual(ui['default'], value)
            self.assertEqual([ui[k] for k in ('min', 'max', 'soft_min', 'soft_max')], [0., 1., 0., 1.])
            self.assertTrue(ui['description'])
