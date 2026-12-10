"""Small orbital variants on a frozen native surface and spherical lid rig."""
import copy
import numpy as np
from recon.grid_warp import smooth01


def orbital_weight(points, center, inner=.056, outer=.078, full_contact=False):
    """Keep a rigid contact collar and a smooth transition to held anatomy."""
    p = np.asarray(points, float).copy()
    p[:, 0] = abs(p[:, 0])
    rel = p-np.asarray(center)
    w = smooth01((outer-np.linalg.norm(rel, axis=1))/(outer-inner))
    w *= smooth01((p[:, 2]-.385)/.010)
    w *= smooth01(p[:, 0]/.012) if full_contact else smooth01((p[:, 0]-.013)/.011)
    w *= smooth01((-.135-p[:, 1])/.020)
    # The broad spatial hold supplements the caller's authored anatomy mask.
    # Full contact uses that exact mask to reach the medial eye crest.
    if not full_contact:
        w *= 1-smooth01((.029-p[:, 0])/.008)*smooth01((.424-p[:, 2])/.008)
    return w


def surface_variant(points, center, forward, family, magnitude, inner=.056, outer=.078,
                    full_contact=False):
    """Seat or resize an eye collar without adding a socket or another surface."""
    p = np.asarray(points, float)
    folded = p.copy(); folded[:, 0] = abs(folded[:, 0])
    w = orbital_weight(p, center, inner, outer, full_contact)
    rel = folded-np.asarray(center)
    if family == 'A':
        delta = np.broadcast_to(-np.asarray(forward)*magnitude, rel.shape)
    elif family == 'B':
        delta = -rel*magnitude
    else:
        raise ValueError('Surface family must be A or B')
    result = folded+delta*w[:, None]
    result[:, 0] *= np.where(p[:, 0] < 0, -1, 1)
    result[w == 0] = p[w == 0]
    return result, w


def relaxed_motion(motion, amount):
    """Use the existing section construction, shortening the remaining blink."""
    result = copy.deepcopy(motion)
    profile = np.asarray(result['profile'], float)
    profile[:, 1] += (profile[:, 2]-profile[:, 1])*amount
    result['profile'] = profile.tolist()
    return result


def combined_surface(points, center, forward, hold, bridge_fair=False):
    """Apply the accepted B2 collar, then A2, with exact authored holds."""
    p = np.asarray(points, float)
    hold = np.asarray(hold, float)
    smaller, _ = surface_variant(p, center, forward, 'B', .1,
                                 inner=.065, outer=.085, full_contact=True)
    if bridge_fair:
        # One bounded bridge trial. Stay medial to the contact margin and
        # extend the adjacent displacement smoothly through the midline.
        probe = p.copy()
        probe[:, 0] = .008
        adjacent, _ = surface_variant(probe, center, forward, 'B', .1,
                                      inner=.065, outer=.085, full_contact=True)
        d = adjacent-probe
        x = np.clip(p[:, 0]/.008, -1., 1.)
        d[:, 0] *= (3*x-x**3)/2
        w = (1-smooth01(abs(p[:, 0])/.008))*smooth01((p[:, 2]-.445)/.010)
        smaller += (p+d-smaller)*w[:, None]
    smaller = p+(smaller-p)*hold[:, None]
    seated, _ = surface_variant(smaller, center, forward, 'A', .002)
    return smaller+(seated-smaller)*hold[:, None]


def resized_reference(reference, scale, offset):
    """Transform construction frames with the eye before following its blink."""
    result = copy.deepcopy(reference)
    result['center'] = (np.asarray(result['center'])+offset).tolist()
    for key in ('contactRadius', 'contactDepth', 'outerRadius', 'outerDepth', 'length'):
        result[key] = (np.asarray(result[key])*scale).tolist()
    result['offset'] *= scale
    return result


def relaxed_skin(points, center, motions, upper_amount, lower_amount, anterior_only=False):
    """Follow a spherical cap toward its existing seam, fading outside the crest."""
    from recon.eyelids import section_lid_motion
    p = np.asarray(points, float)
    folded = p.copy(); folded[:, 0] = abs(folded[:, 0])
    rel = folded-np.asarray(center)
    basis = np.asarray([motions[0]['axis'], motions[0]['forward'], motions[0]['up']])
    h, f, v = (rel@basis.T).T
    # Angular support selects the upper and lower parts of the same closed ring.
    upper = smooth01((v+.004)/.008)
    distance = np.linalg.norm(rel, axis=1)
    collar = smooth01((.076-distance)/.019)
    w = orbital_weight(p, center)*collar
    if anterior_only:
        w *= smooth01((f-.010)/.016)
    target_upper = section_lid_motion(folded, center, motions[0], upper_amount)
    target_lower = section_lid_motion(folded, center, motions[1], lower_amount)
    result = folded+((target_upper-folded)*upper[:, None]
                     +(target_lower-folded)*(1-upper[:, None]))*w[:, None]
    result[:, 0] *= np.where(p[:, 0] < 0, -1, 1)
    result[w == 0] = p[w == 0]
    return result, w
