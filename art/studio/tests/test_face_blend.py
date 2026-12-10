"""Native source softening must not alter the opening or nose definitions."""
import unittest
from recon.face_blend import soften_face_sources, apply_source_edits


class FaceBlendTests(unittest.TestCase):
    def test_primitive_edits_are_explicit_unique_and_leave_the_input_unchanged(self):
        old=dict(part='mouth',kind='stencil',op='carve',params=dict(plane='xz',depth=[-1,1],outline=[[0,0],[1,0],[0,1]]))
        edit=dict(match={'part':'mouth','kind':'stencil','params.plane':'xz'},params=dict(old['params'],depth=[-2,2]))
        actual=apply_source_edits(dict(parts=[old]),[edit])
        self.assertEqual(old['params']['depth'],[-1,1])
        self.assertEqual(actual['parts'][0]['params']['depth'],[-2,2])
        with self.assertRaisesRegex(ValueError,'exactly one'):
            apply_source_edits(dict(parts=[old,old]),[edit])

    def test_pad_blend_can_retain_the_aperture_while_muzzle_support_softens(self):
        params=dict(center=[.015,-.257,.390],radii=[.016,.021,.016])
        spec=dict(parts=[dict(part='mouth',kind='mass',op='add-after',blend=.008,params=params),dict(part='mouth',kind='mass',blend=.016,params=params)])
        actual=soften_face_sources(spec,2.5,pad_blend_factor=1.)
        self.assertEqual(actual['parts'][0],spec['parts'][0])
        self.assertEqual(actual['parts'][1]['blend'],.04)

    def test_only_positive_face_masses_change_and_input_is_preserved(self):
        mass=dict(part='mouth',kind='mass',op='add-after',blend=.008,params=dict(center=[.015,-.257,.390],radii=[.016,.021,.016]))
        carve=dict(part='mouth',kind='mass',op='carve-after',blend=.003,params=dict(center=[.04,-.24,.38],radii=[.01,.02,.008]))
        nose=dict(part='nose',kind='mass',blend=.002,params=dict(center=[0,-.28,.40],radii=[.02,.01,.01]))
        spec=dict(parts=[mass,carve,nose,dict(part='chin',kind='sweep',op='add-after',blend=.006,params={})])
        actual=soften_face_sources(spec,2.5,True)
        self.assertEqual(actual['parts'][1:],spec['parts'][1:])
        self.assertEqual(mass['blend'],.008)
        self.assertEqual(actual['parts'][0]['blend'],.020)
        self.assertGreater(actual['parts'][0]['params']['radii'][0],mass['params']['radii'][0])
        self.assertLess(actual['parts'][0]['params']['radii'][1],mass['params']['radii'][1])
