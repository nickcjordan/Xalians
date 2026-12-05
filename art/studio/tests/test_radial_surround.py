"""The replacement profile has one crest and a monotone outer cushion."""
import unittest
import numpy as np
from recon.radial_surround import height_profile, sections, section_field


class RadialSurroundTests(unittest.TestCase):
    def test_one_crest_and_flat_ends_for_multiple_outer_lengths(self):
        for length in [.012, .020, .035]:
            s = np.linspace(0., length, 2001)
            h = height_profile(s, length)
            crest = np.argmax(h)
            self.assertTrue(np.all(np.diff(h[:crest+1]) >= -1e-12))
            self.assertTrue(np.all(np.diff(h[crest:]) <= 1e-12))
            self.assertAlmostEqual(h[0], 0.)
            self.assertAlmostEqual(h[-1], 0.)
            self.assertLess(abs((h[-1]-h[-2])/(s[-1]-s[-2])), .001)

    def test_section_frame_retains_same_normal_height_on_sloping_faces(self):
        r0 = np.array([.035, .035]);f0 = np.array([.02, .02])
        curves, frame = sections(r0, f0, np.array([.05, .05]), np.array([.02, .035]), {})
        for i in range(2):
            height = (curves[i]-[r0[i], f0[i]])@frame['normal'][i]
            self.assertAlmostEqual(float(height.max()), .0028, delta=.000002)

    def test_periodic_polygon_is_solid_below_crest_and_empty_above(self):
        curves, _ = sections(np.full(8, .035), np.full(8, .02), np.full(8, .052), np.full(8, .02), {})
        d = section_field(np.array([.039, .039, .030]), np.array([.021, .03, .01]), np.array([0., 2*np.pi, 1.]), curves)
        self.assertLess(d[0], 0.)
        self.assertGreater(d[1], 0.)
        self.assertGreater(d[2], 0.)

    def test_rounded_inner_turn_joins_the_roll_without_an_exposed_right_angle(self):
        curves, frame = sections(np.full(8, .035), np.full(8, .02), np.full(8, .052), np.full(8, .02), {'creaseRadius': .0009})
        p = curves[0]
        before = p[16]-p[15];after = p[17]-p[16]
        before /= np.linalg.norm(before);after /= np.linalg.norm(after)
        self.assertGreater(float(before@after), .995)
        self.assertTrue(np.all(p[:16, 1] < .02))

    def test_fuller_lower_tail_and_rounded_rise_still_have_only_one_crest(self):
        s = np.linspace(0., .02, 4001)
        for fraction in [.15, .4]:
            h = height_profile(s, .02, shoulder_fraction=fraction, inner_slope=.6)
            crest = np.argmax(h)
            self.assertTrue(np.all(np.diff(h[:crest+1]) >= -1e-12))
            self.assertTrue(np.all(np.diff(h[crest:]) <= 1e-12))
            epsilon = 1e-8
            near = height_profile(np.array([0., epsilon]), .02, shoulder_fraction=fraction, inner_slope=.6)
            self.assertAlmostEqual((near[1]-near[0])/epsilon, .6, delta=.00001)
