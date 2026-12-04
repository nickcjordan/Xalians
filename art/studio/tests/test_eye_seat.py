import unittest
import numpy as np
from recon.eye_seat import translate_eyes, tuck_lids, taper_lid_poles, convex_face, face_back, preflight
from recon.eyelids import rotate_lid


class EyeSeatTests(unittest.TestCase):
    def test_final_application_keeps_analytic_source_cuts_fixed(self):
        c = [.043, -.199, .436]
        spec = {'parts': [
            {'part': 'eyes', 'kind': 'mass', 'name': 'eye-left', 'separate': True, 'params': {'center': c}},
            {'part': 'head', 'kind': 'mass', 'op': 'carve', 'params': {'center': c}},
            {'part': 'eyes', 'kind': 'mass', 'op': 'carve-after', 'params': {'center': [.049, -.224, .435]}}]}
        moved = translate_eyes(spec, [0., -.014, 0.], move_cuts=False)
        self.assertEqual(moved['parts'][1:], spec['parts'][1:])
        np.testing.assert_allclose(moved['parts'][0]['params']['center'], [.043, -.213, .436])

    def test_independent_parts_move_but_skin_does_not(self):
        spec = {'parts': [
            {'part': 'body', 'kind': 'grid', 'params': {'file': 'held'}},
            {'part': 'eyes', 'kind': 'mass', 'name': 'eye-left', 'separate': True,
             'params': {'center': [.043, -.199, .436]}, 'pivot': [.043, -.199, .436]},
            {'part': 'lids', 'kind': 'eyelid', 'separate': True,
             'params': {'center': [.043, -.199, .436], 'rim': [{'p': [.04, -.23, .45]}]}},
            {'part': 'lids', 'kind': 'grid', 'params': {'file': 'held-socket'}}],
            'eyelids': {'eyeCenter': [.043, -.199, .436], 'rig': {'lids': [
                {'pivot': [.043, -.199, .436]}, {'pivot': [-.043, -.199, .436]}]}}}
        moved = translate_eyes(spec, [.003, -.01, 0])
        self.assertEqual(moved['parts'][0], spec['parts'][0])
        self.assertEqual(moved['parts'][3], spec['parts'][3])
        np.testing.assert_allclose(moved['parts'][1]['params']['center'], [.046, -.209, .436])
        np.testing.assert_allclose(moved['eyelids']['rig']['lids'][1]['pivot'], [-.046, -.209, .436])
        self.assertEqual(spec['parts'][1]['params']['center'], [.043, -.199, .436])

    def test_remote_and_brow_samples_are_held(self):
        points = np.array([[.043, -.25, .49], [0., -.25, .435], [.15, -.2, .43], [.04, -.27, .32]])
        native = np.array([.001, -.002, .003, -.004])
        for mode in ('fill', 'rear-shell'):
            result, weight = convex_face(native, points, [.043, -.209, .436], mode)
            np.testing.assert_array_equal(result, native)
            np.testing.assert_array_equal(weight, 0.)

    def test_back_plane_removes_front_skin(self):
        points = np.array([[.03, -.25, .42]])
        result, _ = face_back(np.array([-.01]), points, [.043, -.199, .436], [0, -1, 0], .0375)
        self.assertGreater(result[0], 0.)

    def test_preflight_detects_air_pocket_and_solid_island(self):
        a = np.ones((9, 9, 9)); a[2:7, 2:7, 2:7] = -1.; a[4, 4, 4] = 1.; a[0, 0, 0] = -1.
        check = preflight(a)
        self.assertEqual(check['solid']['components'], 2)
        self.assertEqual(len(check['air']['enclosed']), 1)

    def test_tucked_open_lip_keeps_the_closed_meeting_line(self):
        c = [.043, -.213, .436]; axis = [.7521, .65905, 0.]
        rim = [[.02, -.234, .46], [.04, -.226, .473]]
        spec = {'parts': [{'part': 'lids', 'kind': 'eyelid', 'separate': True,
            'params': {'center': c, 'upper': True, 'axis': axis,
                       'profile': [[-.05, 1.24], [.05, 1.24]],
                       'rim': [{'p': p, 'r': .002} for p in rim]}}],
            'eyelids': {'rig': {'lids': [{'object': 'lid-upper-left', 'closedDegrees': 87.}]}}}
        adjusted = tuck_lids(spec, 8.)
        new_rim = [p['p'] for p in adjusted['parts'][0]['params']['rim']]
        np.testing.assert_allclose(rotate_lid(new_rim, c, axis, 95.),
                                   rotate_lid(rim, c, axis, 87.), atol=1e-12)

    def test_pole_taper_retains_central_lip_and_ball_clearance(self):
        spec = {'parts': [{'kind': 'eyelid', 'separate': True, 'params': {
            'center': [0., 0., 0.], 'radius': .0375, 'clearance': .0006,
            'thickness': .0028, 'axis': [1., 0., 0.], 'lengthRadians': 3.,
            'rim': [{'p': [0., -.0407, 0.], 'r': .0026},
                    {'p': [-.0407, 0., 0.], 'r': .0026}]}}]}
        result = taper_lid_poles(spec)
        params = result['parts'][0]['params']
        self.assertEqual(params['rim'][0], spec['parts'][0]['params']['rim'][0])
        pole = params['rim'][1]
        self.assertAlmostEqual(np.linalg.norm(pole['p'])-pole['r'], .0381)
        self.assertGreaterEqual(min(map(min, params['outerProfile']['radii'])), .0393)


if __name__ == '__main__': unittest.main()
