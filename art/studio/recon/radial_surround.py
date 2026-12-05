"""A single periodic annular surface with one broad crest in each section."""
import numpy as np
from recon.grid_warp import smooth01


def height_profile(distance, length, height=.0028, crest=.004, shoulder=.009, shoulder_fraction=.15, inner_slope=0.):
    """One crest, followed by a monotone cushion tail with flat end slopes."""
    s = np.asarray(distance)
    rise = height*smooth01(s/crest)
    if inner_slope:
        t = np.clip(s/crest, 0., 1.)
        rise += inner_slope*crest*(t-6*t**3+8*t**4-3*t**5)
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
                            config.get('crest', .004), config.get('shoulder', .009), fraction, config.get('innerStartSlope', 0.))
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


def section_field(rho, depth, phi, profiles):
    """Signed distance to the closed radial polygons, interpolated periodically."""
    shape = np.asarray(rho).shape
    rho, depth, phi = [np.asarray(x).reshape(-1) for x in (rho, depth, phi)]
    par = (phi % (2*np.pi))*len(profiles)/(2*np.pi)
    index = np.floor(par).astype(int) % len(profiles)
    fraction = par-np.floor(par)
    best = np.full(len(rho), np.inf)
    inside = np.zeros(len(rho), bool)
    previous = None
    count = profiles.shape[1]
    # The two back vertices close the volume far behind the eye. The new front
    # surface has no overlaid tube, cushion lip, or extra orbital ridge.
    for j in range(count+3):
        if j < count:
            a = profiles[index, j]*(1-fraction[:, None])+profiles[(index+1) % len(profiles), j]*fraction[:, None]
        elif j == count:
            a = np.column_stack([profiles[index, -1, 0]*(1-fraction)+profiles[(index+1) % len(profiles), -1, 0]*fraction, np.full(len(rho), -.10)])
        elif j == count+1:
            a = np.column_stack([profiles[index, 0, 0]*(1-fraction)+profiles[(index+1) % len(profiles), 0, 0]*fraction, np.full(len(rho), -.10)])
        else:
            a = profiles[index, 0]*(1-fraction[:, None])+profiles[(index+1) % len(profiles), 0]*fraction[:, None]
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
