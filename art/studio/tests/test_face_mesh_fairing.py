"""Native fairing is opt-in and retains an exact remote-mesh collar."""
import unittest
import tempfile
from pathlib import Path
import numpy as np
from recon.face_mesh_fairing import triangles, crop_surface, apply_native_fairing, verify_implementations, sha256


class NativeFaceFairingTests(unittest.TestCase):
    def test_invalid_fairing_strength_is_rejected_before_a_native_solve(self):
        from recon.face_construction import fair_surface
        for scale in [0., -1., float('nan'), float('inf')]:
            with self.assertRaises(ValueError):
                fair_surface(np.empty((0, 3)), [], {}, {}, {}, dict(fairingScale=scale), {})

    def test_other_specs_do_not_start_postprocessing_or_change_points(self):
        p = np.array([[1., 2., 3.]])
        self.assertIs(apply_native_fairing({}, p, [], 'unused'), p)

    def test_quads_keep_their_winding_when_triangulated(self):
        actual = triangles([(0, 1, 2, 3), (4, 5, 6)])
        np.testing.assert_array_equal(actual, [[0, 1, 2], [0, 2, 3], [4, 5, 6]])
        with self.assertRaises(ValueError):
            triangles([(0, 1)])

    def test_head_crop_excludes_remote_and_cross_boundary_faces(self):
        p = np.array([[0, -.2, .4], [.01, -.2, .4], [0, -.2, .41], [0, 0, .1]])
        ids, head, f = crop_surface(p, [[0, 1, 2], [0, 2, 3]])
        np.testing.assert_array_equal(ids, [0, 1, 2])
        np.testing.assert_array_equal(head, p[:3])
        np.testing.assert_array_equal(f, [[0, 1, 2]])

    def test_a_saved_recipe_rejects_a_changed_solver(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'solver.py'
            p.write_text('original')
            expected = {str(p): sha256(p)}
            verify_implementations(expected)
            p.write_text('changed')
            with self.assertRaises(ValueError):
                verify_implementations(expected)

    def test_protected_native_coordinates_survive_unit_roundtrip_exactly(self):
        from recon.face_construction import fair_surface
        p = np.array([[.037164514, -.1551234567, .6101234567],
                      [.038164514, -.1551234567, .6101234567],
                      [.037164514, -.1541234567, .6101234567]])
        def mass(key, center):
            return dict(part=key, kind='mass', params=dict(center=center, radii=[.01]*3))
        facial = dict(parts=[mass('nose', [0, -.28, .4]), mass('tongue', [0, -.24, .35]),
                             dict(mass('mouth', [0, -.24, .37]), op='carve')])
        base = dict(parts=[mass('horn', [.038, -.155, .61])])
        ref = dict(center=[.04, -.21, .435], axis=[1, 0, 0], up=[0, 0, 1], forward=[0, -1, 0],
                   offset=.0025, tangent=[[1, 0]]*4, contactRadius=[.035]*4, contactDepth=[.025]*4)
        result, _, state = fair_surface(p, np.array([[0, 1, 2]]), ref, facial,
                                       dict(recession=0.), {}, base)
        self.assertFalse(state['free'].any())
        np.testing.assert_array_equal(result, p)
