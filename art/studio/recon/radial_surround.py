"""A single periodic annular surface with one broad crest in each section."""
import numpy as np
from recon.grid_warp import smooth01


def smooth_angular_heights(distance_mm, height_mm, lengths_mm, angular_weights, sigma_samples=2.):
    """Bridge a profile transition at common physical distance, with held ends.

    Missing neighboring sections are excluded from each normalized angular
    average. Quintic radial masks retain the complete crest rise and exact
    outer position, slope, and curvature rather than pulling a boundary inward.
    """
    from scipy.ndimage import gaussian_filter1d
    distance, height = np.asarray(distance_mm), np.asarray(height_mm)
    lengths = np.asarray(lengths_mm)
    grid = np.arange(0., np.ceil(lengths.max()*10)/10+.05, .1)
    valid = grid[None, :] <= lengths[:, None]
    sampled = np.array([np.interp(grid, s, h) for s,h in zip(distance,height)])
    numerator = gaussian_filter1d(sampled*valid, sigma_samples, axis=0, mode='wrap')
    denominator = gaussian_filter1d(valid.astype(float), sigma_samples, axis=0, mode='wrap')
    averaged = np.divide(numerator, denominator, out=np.zeros_like(numerator), where=denominator>1e-12)
    for i in range(len(averaged)):
        keep = denominator[i] > 1e-12
        averaged[i] = np.interp(grid, grid[keep], averaged[i,keep])
    smoothed = np.array([np.interp(s, grid, h) for s,h in zip(distance,averaged)])
    def quintic(t):
        t = np.clip(t, 0., 1.)
        return t**3*(10-15*t+6*t*t)
    radial = quintic((distance-4.)/2.)*quintic((lengths[:,None]-distance)/2.)
    return height+(smoothed-height)*np.asarray(angular_weights)[:,None]*radial


def joined_tail_profile(distance, length, config, fraction):
    """Remove the intermediate shoulder while retaining the existing outer tail.

    A positive endpoint height avoids forcing a new fall below the established
    cheek. A bounded C2 join retains the old tail's measured derivative, and the
    complete old profile is exact beyond the bounded transition.
    """
    s = np.asarray(distance)
    crest, height = config.get('crest', .004), config.get('height', .0028)
    shoulder = config.get('shoulder', .009)
    def held(x):
        return height_profile(x, length, height, crest, shoulder, fraction, config.get('innerStartSlope', 0.))
    end = np.minimum(length, config.get('tailJoin', .014))
    span = end-crest
    h1 = held(end)
    eps = .000001
    m = (held(end+eps)-held(end-eps))/(2*eps)
    k = (held(end+eps)-2*h1+held(end-eps))/eps**2
    half_width = np.asarray(config['fallHalfWidths'])[:, None] if 'fallHalfWidths' in config else config.get('fallHalfWidth', .003)
    half = np.clip(half_width/span, .01, .95)
    # A monotone degree-ten Bezier has enough controls to keep the half-width
    # while matching the held endpoint's value, slope, and curvature.
    from math import comb
    degree = 10
    controls = np.zeros(np.broadcast_shapes(np.shape(length), np.shape(h1))+(degree+1,))
    controls[..., :3] = height
    controls[..., degree] = h1
    controls[..., degree-1] = h1-m*span/degree
    controls[..., degree-2] = k*span**2/(degree*(degree-1))+2*controls[..., degree-1]-h1
    middle = np.zeros_like(controls)
    for j in range(3, degree-2):
        controls[..., j] = controls[..., degree-2]
        middle[..., j] = ((degree-2-j)/(degree-5))**2
    weights = np.stack([comb(degree,j)*half**j*(1-half)**(degree-j) for j in range(degree+1)], axis=-1)
    amplitude = (height*.5-np.sum(controls*weights, axis=-1))/np.sum(middle*weights, axis=-1)
    controls += amplitude[..., None]*middle
    if np.any(np.diff(controls, axis=-1) > 1e-7):
        raise ValueError('Requested half-width and held tail do not permit a monotone profile')
    t = np.clip((s-crest)/span, 0., 1.)
    fall = sum(controls[..., j]*comb(degree,j)*t**j*(1-t)**(degree-j) for j in range(degree+1))
    return np.where((s <= crest) | (s >= end), held(s), fall)


def height_profile(distance, length, height=.0028, crest=.004, shoulder=.009, shoulder_fraction=.15, inner_slope=0., fall_half_width=None):
    """One crest, followed by a monotone cushion tail with flat end slopes."""
    s = np.asarray(distance)
    rise = height*smooth01(s/crest)
    if inner_slope:
        t = np.clip(s/crest, 0., 1.)
        rise += inner_slope*crest*(t-6*t**3+8*t**4-3*t**5)
    if fall_half_width is not None:
        # A single compact fall has no intermediate zero-slope shoulder. Its
        # half-height distance controls roll width independently of the face.
        span = np.maximum(np.asarray(length)-crest, .001)
        t = np.clip((s-crest)/span, 0., 1.)
        half = np.clip(np.asarray(fall_half_width)/span, .01, .95)
        lo, hi = np.full_like(half, 2.), np.full_like(half, 500.)
        for _ in range(40):
            q = (lo+hi)*.5
            at_half = (1-half)**q*(1+q*half+q*(q+1)*half**2*.5)
            lo = np.where(at_half > .5, q, lo)
            hi = np.where(at_half > .5, hi, q)
        q = (lo+hi)*.5
        fall = height*(1-t)**q*(1+q*t+q*(q+1)*t**2*.5)
        return np.where(s <= crest, rise, fall)
    fall = height*(1.-(1.-shoulder_fraction)*smooth01((s-crest)/(shoulder-crest)))
    tail = height*shoulder_fraction*(1.-smooth01((s-shoulder)/np.maximum(length-shoulder, .001)))
    return np.where(s <= crest, rise, np.where(s <= shoulder, fall, tail))


def sections(contact_radius, contact_depth, outer_radius, outer_depth, config):
    """Profiles in the radial plane, with a fixed chord frame per angle.

    The chord comes from the eye contact and held outer face, before changing
    the surface. Height is normal to that fixed chord, never a fitted baseline.
    """
    dr, df = outer_radius-contact_radius, outer_depth-contact_depth
    length = np.hypot(dr, df)
    if np.any(length < config.get('shoulder', .009)+.001):
        raise ValueError('The held surround is too narrow for this profile')
    first = np.linspace(0., config.get('shoulder', .009), 65)
    tail = np.linspace(0., 1., 49)[1:]
    s = np.concatenate([np.broadcast_to(first, (len(length), len(first))),
                        config.get('shoulder', .009)+(length[:, None]-config.get('shoulder', .009))*tail], axis=1)
    fraction = np.asarray(config.get('shoulderFractions', np.full(len(length), .15)))[:, None]
    height = height_profile(s, length[:, None], config.get('height', .0028),
                            config.get('crest', .004), config.get('shoulder', .009), fraction, config.get('innerStartSlope', 0.),
                            np.asarray(config['fallHalfWidths'])[:, None] if 'fallHalfWidths' in config else config.get('fallHalfWidth'))
    if config.get('tailJoin'):
        height = joined_tail_profile(s, length[:, None], config, fraction)
    if 'outerSlopes' in config and not config.get('tailJoin'):
        start = np.maximum(config.get('crest', .004)+.002, length[:, None]-config.get('outerJoinWidth', .003))
        width = length[:, None]-start
        t = np.clip((s-start)/width, 0., 1.)
        # Endpoint derivative matching is part of this same section surface.
        # The quintic is zero with zero first/second derivatives at its start,
        # and zero with the held face's derivative at the outer endpoint.
        height += np.asarray(config['outerSlopes'])[:, None]*width*t**3*(-4+7*t-3*t*t)
        if 'outerCurvatures' in config:
            height += np.asarray(config['outerCurvatures'])[:, None]*width**2*.5*t**3*(1-t)**2
    radial = contact_radius[:, None]+dr[:, None]*s/length[:, None]-df[:, None]*height/length[:, None]
    depth = contact_depth[:, None]+df[:, None]*s/length[:, None]+dr[:, None]*height/length[:, None]
    if 'innerRootRadius' in config:
        root = np.stack([config['innerRootRadius'], config['innerRootDepth']], axis=-1)
        endpoint = np.stack([contact_radius, contact_depth], axis=-1)
        tangent = np.stack([dr, df], axis=-1)/length[:, None]
        normal = np.stack([-df, dr], axis=-1)/length[:, None]
        sphere_tangent = np.asarray(config['innerRootTangent'])
        control1 = root+sphere_tangent*.001
        control2 = endpoint-.001*tangent-.001*config.get('innerStartSlope', 0.)*normal
        t = np.linspace(0., 1., 25)[:-1][None, :, None]
        inner = ((1-t)**3*root[:, None]+3*(1-t)**2*t*control1[:, None]
                 +3*(1-t)*t*t*control2[:, None]+t**3*endpoint[:, None])
        radial = np.concatenate([inner[..., 0], radial], axis=1)
        depth = np.concatenate([inner[..., 1], depth], axis=1)
    elif config.get('creaseRadius'):
        # A quarter-round underturn replaces the exposed vertical contact wall.
        # It joins the main profile tangentially and stays below its foundation.
        angle = np.linspace(np.pi*.5, 0., 17)[:-1]
        r = config['creaseRadius']
        inner_s = -r*np.sin(angle)
        inner_h = -r+r*np.cos(angle)
        inner_r = contact_radius[:, None]+dr[:, None]*inner_s/length[:, None]-df[:, None]*inner_h/length[:, None]
        inner_f = contact_depth[:, None]+df[:, None]*inner_s/length[:, None]+dr[:, None]*inner_h/length[:, None]
        radial = np.concatenate([inner_r, radial], axis=1)
        depth = np.concatenate([inner_f, depth], axis=1)
    return np.stack([radial, depth], axis=-1), dict(length=length, tangent=np.stack([dr, df], axis=-1)/length[:, None],
                                                   normal=np.stack([-df, dr], axis=-1)/length[:, None])


def section_field(rho, depth, phi, profiles, angular_smooth=False):
    """Signed distance to the closed radial polygons, interpolated periodically."""
    shape = np.asarray(rho).shape
    rho, depth, phi = [np.asarray(x).reshape(-1) for x in (rho, depth, phi)]
    par = (phi % (2*np.pi))*len(profiles)/(2*np.pi)
    index = np.floor(par).astype(int) % len(profiles)
    fraction = par-np.floor(par)
    def interpolate(j):
        a, b = profiles[index, j], profiles[(index+1) % len(profiles), j]
        t = fraction[:, None]
        if not angular_smooth:
            return a*(1-t)+b*t
        before, after = profiles[(index-1) % len(profiles), j], profiles[(index+2) % len(profiles), j]
        return ((2*t**3-3*t**2+1)*a+(t**3-2*t**2+t)*(b-before)*.5
                +(-2*t**3+3*t**2)*b+(t**3-t**2)*(after-a)*.5)
    best = np.full(len(rho), np.inf)
    inside = np.zeros(len(rho), bool)
    previous = None
    count = profiles.shape[1]
    # The two back vertices close the volume far behind the eye. The new front
    # surface has no overlaid tube, cushion lip, or extra orbital ridge.
    for j in range(count+3):
        if j < count:
            a = interpolate(j)
        elif j == count:
            a = np.column_stack([interpolate(-1)[:, 0], np.full(len(rho), -.10)])
        elif j == count+1:
            a = np.column_stack([interpolate(0)[:, 0], np.full(len(rho), -.10)])
        else:
            a = interpolate(0)
        if previous is not None:
            edge = a-previous
            q = np.column_stack([rho, depth])-previous
            t = np.clip(np.sum(q*edge, axis=1)/np.maximum(np.sum(edge*edge, axis=1), 1e-20), 0., 1.)
            best = np.minimum(best, np.sum((q-t[:, None]*edge)**2, axis=1))
            crossed = ((previous[:, 1] > depth) != (a[:, 1] > depth))
            xcross = previous[:, 0]+(depth-previous[:, 1])*edge[:, 0]/np.where(abs(edge[:, 1]) > 1e-20, edge[:, 1], 1e-20)
            inside ^= crossed & (rho < xcross)
        previous = a
    return (np.sqrt(best)*np.where(inside, -1., 1.)).reshape(shape)
