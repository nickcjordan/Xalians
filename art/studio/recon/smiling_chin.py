"""Lower-face studies on the matching Hypnopet V14 and V15 targets."""
import numpy as np

from .resting_muzzle import ramp


OPTIONS = {
    'V22': dict(radius=1, ease=1),
    'V23': dict(radius=1, ease=1, feather=2.8),
    'V24': dict(radius=1, ease=1, feather=2.8, button=1.75, breadth=15),
    'V28': dict(radius=.5, ease=1, compact=.5, lip=.75, width=29, feather=2.1),
}


def _profile(s, radius, ease, compact, lip):
    from scipy.interpolate import CubicSpline
    # Displacements along y = z, measured against the donor midline.
    # The lip turns in above the arc and the underside lifts behind it.
    knots = [-30, -25, -20, -16, -11, -5, 2, 8, 18, 30, 44, 60, 80]
    values = [0, .46, 1.78, 2.13, 1.35, .01, -.88, -.84, .18, 1.6, 2.35, 1.56, .5]
    gentle = [0, .15, .52, .69, .6, .29, .12, .19, .72, 1.6, 2.35, 1.56, .5]
    values = np.array(values) * (1 - ease) + np.array(gentle) * ease
    # A shorter chin places the turn higher, closer to the lip.
    short = [0, .15, 1.10, .75, .0, .35, 1.6, 3.2, 4.7, 5.2, 4.6, 3, 1]
    # Let the projecting lip flow directly into the top of the round.
    soft = [0, .02, .23, .32, .48, .94, 1.78, 2.85, 4.5, 5.2, 4.6, 3, 1]
    short = np.array(short) * (1 - lip) + np.array(soft) * lip
    profile = CubicSpline(knots, radius * values + compact * short,
                          bc_type='clamped')
    return profile(np.clip(s, knots[0], knots[-1]))


def shape(smile, donor, *, width=24., radius=0., ease=0., compact=0., lip=0.,
          feather=0., button=0., breadth=18., curve=0., lift=0.,
          return_lift=0., round_tip=0., inset=0.):
    """Transfer the V15 chin under V14's smile on matching skin arrays.

    Use the frozen float32 targets in meters. Leaving all controls at
    their defaults gives the V17 transplant. The two profile weights
    (radius and compact) control the low and high turns. Ease and lip
    soften the respective lip transitions from 0 to 1. Other controls
    are millimeters. Width and breadth are lateral falloff distances.
    """
    if width <= 0 or breadth <= 0:
        raise ValueError("Chin falloff distances must be positive")
    result = np.asarray(smile, dtype=float).copy()
    donor = np.asarray(donor, dtype=float)
    if result.ndim != 2 or result.shape[1] != 3 or donor.shape != result.shape:
        raise ValueError("Expected matching N by 3 skin arrays")
    x, y, z = result.T.copy() * 1000
    u = abs(x)
    # Feather into the lower pad edge at center and stay below the corners.
    center = ramp((24 - u) / 17)
    collar = ramp((63 - u) / 22) * ramp((-175 - y) / 24) * ramp((z - 295) / 25)
    transfer = collar * ramp((372 + 4 * center - z) / (13 - 9 * center))
    result += transfer[:, None] * (donor - result)

    if curve or lift:
        # Measure along the chin arc, so the round continues under the tip.
        along = .8 * (z - 351) - .6 * (y + 245)
        jaw = collar * ramp((373 - z) / 8) * np.exp(-(u / width)**2)
        tip = np.exp(-(along / 12)**2)
        hollow = np.exp(-((along - 16) / 6)**2)
        result[:, 1] -= .001 * curve * jaw * (tip - .35 * hollow)
        result[:, 2] -= .0005 * curve * jaw * tip
        lower = collar * ramp((369 - z) / 25) * np.exp(-(u / 42)**2)
        result[:, 2] += .001 * lift * lower
        result[:, 1] += .00035 * lift * lower

    # Work across diagonal sections of the jaw. Offset y and z together
    # to preserve ordering along the profile while turning below the tip.
    s = y - z + 596
    taper = collar * ramp((373 - z) / 7)

    if inset or round_tip or return_lift:
        recess = inset * np.exp(-((s + 17) / 10)**2)
        arc = round_tip * np.exp(-((s - 6) / 22)**2)
        roll = return_lift * np.exp(-((s - 40) / 36)**2)
        offset = taper * (roll * np.exp(-(u / 38)**2) +
                          (recess - arc) * np.exp(-(u / width)**2))
        result[:, 1:] += .001 * offset[:, None]
    if radius or compact:
        delta = _profile(s, radius, ease, compact, lip)
        result[:, 1:] += .001 * (delta * collar * np.exp(-(u / width)**2)
                                 * ramp((373 - z) / 4))[:, None]

    if feather:
        # Ease the two supports beside the chin back into the cheek shadow.
        side = np.exp(-((u - 30) / 17)**2) * ramp(u / 21)
        follow = np.exp(-((z - 344) / 21)**2) * ramp((373 - z) / 18)
        result[:, 1:] += .001 * (feather * collar * side * follow)[:, None]

    if button:
        # Set the chin back as a whole before rounding a smaller central tip.
        basin = ramp((s + 27) / 21) * ramp((77 - s) / 42) * np.exp(-(u / 31)**2)
        crown = np.exp(-((s - 10) / 16)**2 - (u / breadth)**2)
        result[:, 1:] += .001 * (taper * button * (.7 * basin - crown))[:, None]
    return result
