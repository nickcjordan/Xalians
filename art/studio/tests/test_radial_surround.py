"""The replacement profile has one crest and a monotone outer cushion."""
import unittest
import numpy as np
from recon.radial_surround import height_profile, joined_tail_profile, sections, section_field, smooth_angular_heights
from recon.surround_smoothness import slope_features, ring_second_differences, coherent_shelves


class RadialSurroundTests(unittest.TestCase):
    def test_angular_average_excludes_missing_neighbors_and_preserves_constant_height(self):
        lengths = np.linspace(12., 25., 16)
        distance = np.array([np.linspace(0., length, 101) for length in lengths])
        height = np.ones_like(distance)
        actual = smooth_angular_heights(distance, height, lengths, np.ones(16))
        np.testing.assert_allclose(actual, height, atol=1e-12)

    def test_angular_bridge_holds_crest_outer_edge_and_unselected_sections(self):
        distance = np.tile(np.linspace(0., 20., 201), (72,1))
        height = np.ones_like(distance)
        height[30] -= .2
        weights = np.zeros(72);weights[30] = 1.
        actual = smooth_angular_heights(distance, height, np.full(72,20.), weights)
        self.assertGreater(actual[30,80], height[30,80])
        np.testing.assert_array_equal(actual[:30], height[:30])
        np.testing.assert_array_equal(actual[31:], height[31:])
        np.testing.assert_array_equal(actual[:,:41], height[:,:41])
        np.testing.assert_array_equal(actual[:,-1], height[:,-1])

    def test_joined_fall_retains_held_tail_and_removes_intermediate_shoulder(self):
        for length, fraction, half_width in [(.012, .4, .0038), (.020, .15, .003), (.031, .15, .003)]:
            x = np.arange(0., length*1000, .01)
            cfg = dict(tailJoin=.014, fallHalfWidth=half_width, innerStartSlope=.6)
            h = joined_tail_profile(x/1000, np.asarray(length), cfg, fraction)*1000
            held = height_profile(x/1000, length, shoulder_fraction=fraction, inner_slope=.6)*1000
            self.assertTrue(np.array_equal(h[x >= 14.], held[x >= 14.]))
            self.assertTrue(np.all(np.diff(h[x >= 4.]) <= 1e-6))
            self.assertAlmostEqual(float(np.interp(4.+half_width*1000, x, h)), 1.4, places=4)
            result = slope_features(x, h, 4.)
            self.assertEqual(result['shelfMinima'], 0)
            self.assertEqual(result['inflectionPairs'], 0)

    def test_incompatible_half_width_and_tail_are_rejected_instead_of_adding_a_ridge(self):
        with self.assertRaisesRegex(ValueError, 'monotone profile'):
            joined_tail_profile(np.arange(0., .031, .0001), np.asarray(.031),
                                dict(tailJoin=.014, fallHalfWidth=.0038, innerStartSlope=.6), .4)

    def test_calibration_rejects_noise_isolated_events_and_remote_face_forms(self):
        def event(angle, **changes):
            return dict(eye='left', angle=angle, sameSign=True, slopeDip=.05, halfWidthMm=2.,
                        integratedDeficitMm=.2, sMm=10., crestMm=4., outerEndMm=25., **changes)
        good = [event(a) for a in [355, 0, 5]]
        small = dict(event(90), integratedDeficitMm=.05)
        remote = [dict(event(a), sMm=20.) for a in [170,175,180]]
        selected = coherent_shelves(good+[event(45), small]+remote)
        self.assertEqual([r['angle'] for r in selected], [355, 0, 5])

    def test_natural_cheek_tangent_is_not_a_shelf_or_an_inflection_pair(self):
        x = np.arange(4., 25.01, .1)
        h = .015*(x-12.)**2
        measured = slope_features(x, h, 4.)
        self.assertEqual(measured['slopeMinima'], 1)
        self.assertEqual(measured['tangentCrossings'], 1)
        self.assertEqual(measured['shelfMinima'], 0)
        self.assertEqual(measured['inflectionPairs'], 0)
        self.assertEqual(measured['unpairedInflections'], 0)

    def test_local_outer_join_preserves_crest_geometry_and_outer_position(self):
        contact_r = np.full(8, .035); contact_f = np.full(8, .02)
        base = dict(fallHalfWidth=.0030)
        original, frame = sections(contact_r, contact_f, np.full(8, .055), np.full(8, .02), base)
        changed, _ = sections(contact_r, contact_f, np.full(8, .055), np.full(8, .02),
                              dict(base, outerSlopes=[.5]*8, outerCurvatures=[30.]*8, outerJoinWidth=.003))
        distance = (original[0]-[.035, .02])@frame['tangent'][0]
        self.assertTrue(np.array_equal(original[0, distance <= .017], changed[0, distance <= .017]))
        np.testing.assert_allclose(original[:, -1], changed[:, -1], atol=1e-12)
        self.assertLess(np.max(np.linalg.norm(changed-original, axis=-1)), .0003)

    def test_continuous_fall_removes_the_old_shoulder_shelf_without_narrowing_crest(self):
        x = np.linspace(0., 25., 2501)
        old = height_profile(x/1000, .025)*1000
        new = height_profile(x/1000, .025, fall_half_width=.0034)*1000
        self.assertGreater(slope_features(x, old, 4.)['slopeMinima'], 0)
        measured = slope_features(x, new, 4.)
        self.assertEqual(measured['slopeMinima'], 0)
        self.assertEqual(measured['inflectionPairs'], 0)
        self.assertTrue(np.all(np.diff(new[x >= 4.]) <= 1e-12))
        self.assertGreaterEqual(x[np.flatnonzero(new >= 1.4)[-1]], x[np.flatnonzero(old >= 1.4)[-1]])

    def test_periodic_ring_detector_exposes_an_angular_step(self):
        phi = np.arange(72)*2*np.pi/72
        smooth = np.sin(phi)[:, None]*np.ones((1, 20))
        stepped = smooth.copy(); stepped[36:] += 1.
        a = ring_second_differences(smooth)['maxSecondDifferenceMm']
        b = ring_second_differences(stepped)['maxSecondDifferenceMm']
        self.assertLess(a, .008)
        self.assertGreater(b, .99)

    def test_cubic_angular_interpolation_has_continuous_periodic_derivative(self):
        phi = np.arange(16)*2*np.pi/16
        curves, _ = sections(np.full(16, .035), np.full(16, .02), np.full(16, .055), .02+.001*np.sin(phi), {})
        eps = 1e-5
        angles = np.array([-eps, 0., eps])
        values = section_field(np.full(3, .041), np.full(3, .025), angles, curves, angular_smooth=True)
        self.assertAlmostEqual((values[1]-values[0])/eps, (values[2]-values[1])/eps, delta=1e-6)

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
