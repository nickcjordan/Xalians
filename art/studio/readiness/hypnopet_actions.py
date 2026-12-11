"""Dog-inspired facial tracks and existing-body-pose examples for Hypnopet.

Normalized action time includes 0.20 seconds of mouth anticipation and 0.40
seconds of reopening after the body settles. These are acting previews, not a
locomotion engine or game integration. Idle's normalized time is one breath.
"""
import math


LEAD_SECONDS = .20
REOPEN_SECONDS = .40
BREATH_SECONDS = 2.5
BREATH_JAW_DEGREES = 1.5
BREATH_SPINE_DEGREES = -.18
BREATH_CHEST_DEGREES = -.42

DEFINITIONS = {
    'idle': ('Idle stand', 'rest', 2.5, 0.),
    'alert': ('Alert / listen / notice', 'look', 2.4, 0.),
    'track-left': ('Head turn to track, left', 'head-turn-left', 2.4, 0.),
    'track-right': ('Head turn to track, right', 'head-turn-right', 2.4, 0.),
    'sniff': ('Sniff / investigate', 'sniff', 2.8, 0.),
    'walk': ('Walk, stride pose', 'stride', 2.4, 0.),
    'run': ('Run, closed per Nick', 'stride', 1.8, 0.),
    'stalk': ('Stalk / crouch', 'crouch', 2.8, 1.),
    'pounce': ('Pounce / bite, extreme pose', 'extreme', 2.2, 1.),
    'bark': ('Bark / cry', 'look', 2.4, 0.),
    'hit': ('Hit / flinch', 'crouch', 1.4, 1.),
    'yawn': ('Yawn', 'rest', 4.2, 0.),
    'sleep': ('Rest / sleep, rest pose', 'rest', 4.6, 0.),
}

CURVES = {
    'pounce': [(0., 1., 1., 0.), (.35, 1., 1., 0.), (.48, -1., 0., 0.),
               (.58, -1., 0., 0.), (.66, 1., 1., .2), (1., 1., 1., 0.)],
    'bark': [(0., 1., 0., 0.), (.10, 1., 0., 0.), (.18, -1., 0., .12),
             (.27, 1., 0., 0.), (.37, 1., 0., 0.), (.46, -1., 0., .12),
             (.55, 1., 0., 0.), (.63, 1., 0., 0.), (.72, -1., 0., .12),
             (.82, 1., 0., 0.), (1., 1., 0., 0.)],
    'yawn': [(0., 1., 0., .2), (.15, 0., 0., .7), (.40, -1., 0., .92),
             (.62, -1., 0., .95), (.86, 0., 0., .7), (1., 1., 0., .35)],
    'hit': [(0., 1., 1., 0.), (.10, 1., 1., 1.), (.55, 1., 1., 1.),
            (1., 1., 1., 0.)],
}


def clamp(value, low=0., high=1.):
    if not math.isfinite(value):
        raise ValueError('Animation time and controls must be finite')
    return min(high, max(low, value))


def smooth(value):
    t = clamp(value)
    return t*t*(3.-2.*t)


def breath_pose(phase, mouth=0.):
    """One cyclic inhale/exhale, with no closing motion or jaw motion in sleep."""
    if not math.isfinite(phase):
        raise ValueError('Breath phase must be finite')
    wave = .5*(1.-math.cos(2.*math.pi*(phase % 1.)))
    return {'jawDegrees': BREATH_JAW_DEGREES*wave*(1.-abs(clamp(mouth, -1., 1.))),
            'spineDegrees': BREATH_SPINE_DEGREES*wave,
            'chestDegrees': BREATH_CHEST_DEGREES*wave}


def timing(action, normalized):
    t = clamp(normalized)
    duration = DEFINITIONS[action][2]
    seconds = t*duration
    end = duration-REOPEN_SECONDS
    body = clamp((seconds-LEAD_SECONDS)/(end-LEAD_SECONDS))
    closure = smooth(seconds/LEAD_SECONDS)*(1.-smooth((seconds-end)/REOPEN_SECONDS))
    return seconds, body, closure


def interpolate(curve, phase):
    for a, b in zip(curve[:-1], curve[1:]):
        if phase <= b[0]:
            weight = smooth((phase-a[0])/(b[0]-a[0]))
            return [a[i]+(b[i]-a[i])*weight for i in range(1, 4)]
    return list(curve[-1][1:])


def sample(action, normalized, run_open=False):
    """Return exactly mouth, mouthTension, blink and cyclic breath controls."""
    t = clamp(normalized)
    if action == 'idle':
        return dict(mouth=0., mouthTension=0., blink=0., breath=t % 1.)
    seconds, phase, closure = timing(action, t)
    mouth, tension, blink = 1., DEFINITIONS[action][3], 0.
    if action in CURVES:
        mouth, tension, blink = interpolate(CURVES[action], phase)
    if action == 'sleep':
        blink = 1.
    if action == 'run' and run_open:
        mouth = -.45
    mouth *= closure
    tension *= closure
    blink *= closure
    end = DEFINITIONS[action][2]-REOPEN_SECONDS
    breath = max(0., seconds-end)/BREATH_SECONDS
    if action == 'sleep' and LEAD_SECONDS <= seconds <= end:
        breath = (seconds-LEAD_SECONDS)/4.
    return dict(mouth=mouth, mouthTension=tension, blink=blink, breath=breath % 1.)


def body_steps(action, normalized, poses):
    """Envelope the requested existing pose, with three small sniff dips."""
    if action == 'idle':
        return []
    _, phase, _ = timing(action, normalized)
    weight = smooth(phase/.20)*(1.-smooth((phase-.80)/.20))
    pose = DEFINITIONS[action][1]
    steps = poses.get(pose, []) if pose != 'rest' else []
    if pose == 'sniff':
        dip = .5-.5*math.cos(6.*math.pi*phase)
        steps = [['neck', 'x', 2.], ['head', 'px', 8.+2.*dip]]
    return [[bone, axis, [float(v)*weight for v in value] if axis == 'move' else float(value)*weight]
            for bone, axis, value in steps if bone != 'jaw']


def preview_times(action):
    if action == 'pounce':
        duration = DEFINITIONS[action][2]
        span = duration-LEAD_SECONDS-REOPEN_SECONDS
        return [0., LEAD_SECONDS/duration, (LEAD_SECONDS+.35*span)/duration,
                (LEAD_SECONDS+.52*span)/duration, (LEAD_SECONDS+.66*span)/duration, 1.]
    return [i/5. for i in range(6)]


def key_times(action):
    """All authored control knots, body envelope knots and sheet frames."""
    if action == 'idle':
        return [i/10. for i in range(11)]
    duration = DEFINITIONS[action][2]
    span = duration-LEAD_SECONDS-REOPEN_SECONDS
    phases = {0., .2, .5, .8, 1.}
    phases.update(row[0] for row in CURVES.get(action, []))
    if action == 'sniff':
        phases.update([1./6., 1./3., .5, 2./3., 5./6.])
    times = {0., 1., *preview_times(action)}
    times.update((LEAD_SECONDS+p*span)/duration for p in phases)
    return sorted(times)
