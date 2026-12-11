"""Acting requirements, timing, cyclicity and control range regressions."""
import math
import unittest

from readiness.hypnopet_actions import (BREATH_SECONDS, DEFINITIONS, LEAD_SECONDS,
    REOPEN_SECONDS, body_steps, breath_pose, key_times, sample)


class HypnopetActionTests(unittest.TestCase):
    def test_breath_is_cyclic_open_only_and_closed_jaw_is_still(self):
        self.assertEqual(BREATH_SECONDS, 2.5)
        for i in range(101):
            phase = i/100.
            a, b = breath_pose(phase), breath_pose(phase+1.)
            for key in a:
                self.assertAlmostEqual(a[key], b[key], places=12)
            self.assertGreaterEqual(a['jawDegrees'], 0.)
            self.assertLessEqual(a['jawDegrees'], 1.5)
            self.assertEqual(breath_pose(phase, 1.)['jawDegrees'], 0.)
        self.assertEqual(breath_pose(0.)['jawDegrees'], 0.)
        self.assertEqual(breath_pose(.5)['jawDegrees'], 1.5)

    def test_actions_close_before_body_moves_and_reopen_after_settle(self):
        poses = {name: [['head', 'x', 10.]] for name in
                 ['look', 'head-turn-left', 'head-turn-right', 'stride', 'crouch', 'extreme']}
        for action, (_, _, duration, _) in DEFINITIONS.items():
            if action == 'idle':
                continue
            self.assertTrue(all(step[2] == 0. for step in body_steps(action, .1/duration, poses)))
            self.assertTrue(all(step[2] == 0. for step in body_steps(action, 1., poses)))
            if DEFINITIONS[action][1] != 'rest':
                self.assertTrue(any(abs(step[2]) > 0. for step in body_steps(action, .5, poses)))
            self.assertAlmostEqual(sample(action, LEAD_SECONDS/duration)['mouth'], 1.)
            self.assertAlmostEqual(sample(action, (duration-REOPEN_SECONDS)/duration)['mouth'], 1.)
            self.assertAlmostEqual(sample(action, 1.)['mouth'], 0.)

    def test_action_controls_are_bounded_and_idle_keeps_the_smile(self):
        for action in DEFINITIONS:
            for i in range(101):
                controls = sample(action, i/100.)
                self.assertEqual(set(controls), {'mouth', 'mouthTension', 'blink', 'breath'})
                self.assertTrue(-1. <= controls['mouth'] <= 1.)
                self.assertTrue(all(0. <= controls[k] <= 1. for k in ['mouthTension', 'blink', 'breath']))
                if action == 'idle':
                    self.assertEqual(controls['mouth'], 0.)
            self.assertEqual(key_times(action), sorted(set(key_times(action))))

    def test_run_primary_and_option_are_distinct_and_sniff_has_three_dips(self):
        self.assertEqual(sample('run', .5)['mouth'], 1.)
        self.assertEqual(sample('run', .5, run_open=True)['mouth'], -.45)
        duration = DEFINITIONS['sniff'][2]
        span = duration-LEAD_SECONDS-REOPEN_SECONDS
        angles = []
        for phase in [1./6., 1./3., .5, 2./3., 5./6.]:
            steps = body_steps('sniff', (LEAD_SECONDS+phase*span)/duration, {})
            angles.append(steps[-1][-1])
        self.assertGreater(angles[0], angles[1])
        self.assertGreater(angles[2], angles[1])
        self.assertGreater(angles[2], angles[3])
        self.assertGreater(angles[4], angles[3])

    def test_attack_barks_blink_yawn_and_sleep_have_required_extremes(self):
        for action in ['pounce', 'bark', 'yawn']:
            values = [sample(action, t)['mouth'] for t in key_times(action)]
            self.assertEqual(min(values), -1.)
            self.assertEqual(max(values), 1.)
        self.assertEqual(max(sample('hit', t)['blink'] for t in key_times('hit')), 1.)
        sleep = sample('sleep', .5)
        self.assertEqual((sleep['mouth'], sleep['blink']), (1., 1.))
        self.assertNotEqual(breath_pose(sleep['breath'], 1.)['chestDegrees'], 0.)

    def test_invalid_time_is_rejected(self):
        for value in [math.nan, math.inf]:
            with self.assertRaises(ValueError):
                sample('idle', value)


if __name__ == '__main__':
    unittest.main()
