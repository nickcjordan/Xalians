"""Local, continuous mouth closure on a build's own dense vertices.

The recipe uses spatial landmarks, never stored vertex indices. The vertical
map is monotone so the oral roof, tongue and floor retain their ordering.
"""
import numpy as np


def smoothstep(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3.-2.*t)


def monotone_map(z, source, target):
    """Vectorized monotone cubic interpolation, with identity outside anchors."""
    h = np.diff(source, axis=1)
    slope = np.diff(target, axis=1)/h
    m = np.ones_like(source)
    for i in range(1, source.shape[1]-1):
        a, b = slope[:, i-1], slope[:, i]
        w1, w2 = 2*h[:, i]+h[:, i-1], h[:, i]+2*h[:, i-1]
        m[:, i] = (w1+w2)/(w1/a+w2/b)
    m[:, 0] = np.minimum(1., 3*slope[:, 0])
    m[:, -1] = np.minimum(1., 3*slope[:, -1])
    index = np.clip((z[:, None] >= source).sum(axis=1)-1, 0, source.shape[1]-2)
    rows = np.arange(len(z))
    x0, x1 = source[rows, index], source[rows, index+1]
    y0, y1 = target[rows, index], target[rows, index+1]
    t = np.clip((z-x0)/(x1-x0), 0., 1.)
    out = ((2*t**3-3*t*t+1)*y0+(t**3-2*t*t+t)*(x1-x0)*m[rows, index]
           +(-2*t**3+3*t*t)*y1+(t**3-t*t)*(x1-x0)*m[rows, index+1])
    return np.where((z <= source[:, 0]) | (z >= source[:, -1]), z, out)


def closed_target(points, config):
    """Regenerate a closed target without changing topology or fixed anatomy."""
    p = np.asarray(points, dtype=float)
    if config.get('method') == 'contours':
        return contour_target(p, config)
    out = p.copy()
    x, y, z = p.T
    extent = config.get('extent', [.065, -.175, .312, .391])
    active = ((abs(x) < extent[0]) & (y < extent[1]) & (z > extent[2]) & (z < extent[3]))
    q = p[active]
    x, y, z = q.T
    width = config.get('lipWidth', .034)
    upper = np.interp(abs(x), [0., .010, .020, .030, .040, .065],
                      config.get('upperContour', [.379, .374, .375, .382, .383, .383]))
    upper += config.get('roofDepthRise', .004)*smoothstep((y+.255)/.018)
    lower = .348+.023*np.minimum(abs(x)/width, 1.)**2
    lower = np.minimum(lower, upper-.004)
    seam = config.get('seamHeight', .372)
    gap = config.get('gap', .00012)
    n = len(q)
    src = np.stack([np.full(n, extent[2]), lower-.010, lower, upper,
                    np.full(n, extent[3])], axis=1)
    dst = np.stack([np.full(n, extent[2]), np.full(n, seam-.008),
                    np.full(n, seam-gap/2), np.full(n, seam+gap/2),
                    np.full(n, extent[3])], axis=1)
    mapped = monotone_map(z, src, dst)
    weight = smoothstep((extent[0]-abs(x))/.022)*smoothstep((extent[1]-y)/.027)
    q[:, 2] += (mapped-z)*weight
    # Bring the lower lip under the upper lip instead of leaving a shelf.
    forward = config.get('lowerAdvance', .012)
    q[:, 1] -= forward*weight*smoothstep((upper-z)/.014)*smoothstep((z-extent[2])/.026)
    out[active] = q
    return out


def contour_target(points, config):
    """Compact smooth landmark field, fitted again to each input surface."""
    p = np.asarray(points, float)
    out = p.copy()
    cap_base = config.get('capHeight', .390)
    cap_rise = config.get('capRise', .015)
    ceiling = cap_base+cap_rise*smoothstep((abs(p[:, 0])-.018)/.020)
    active = ((abs(p[:, 0]) < .075) & (p[:, 1] < -.175)
              & (p[:, 2] > .310) & (p[:, 2] < ceiling))
    # Source landmarks describe the outer lip, not the protruding tongue.
    # Surface fitting follows a nearby surface vertex for each new build.
    upper = [[0., -.273, .379], [.010, -.269, .374], [.020, -.265, .376],
             [.027, -.257, .382], [.033, -.244, .382]]
    lower = [[0., -.254, .348], [.010, -.254, .349], [.020, -.250, .352],
             [.027, -.244, .360], [.033, -.233, .373]]
    sources, targets = [], []
    for row, sign in ((upper, 1), (lower, -1)):
        for x, y, z in row:
            for side in ([1] if x == 0 else [1, -1]):
                src = np.array([x*side, y, z])
                nearby = p[(np.linalg.norm((p-src)/[1., 1., 1.], axis=1) < .003)]
                if len(nearby):
                    distance = np.linalg.norm(nearby-src, axis=1)
                    order = np.lexsort((nearby[:, 2], nearby[:, 1], nearby[:, 0], distance))
                    src = nearby[order[0]]
                tx = x*side*config.get('widthScale', .72)
                ty = config.get('upperDepth', -.270)+.026*(x/.033)**2
                if sign < 0:
                    ty += config.get('lowerSetback', 0.)
                tz = config.get('seamHeight', .374)+sign*config.get('gap', .00025)/2
                sources.append(src)
                targets.append([tx, ty, tz])
    # When the jaw supplies the first motion, its chin volume stays intact.
    if not config.get('jawFirst'):
        for x in [0., .015, -.015, .03, -.03]:
            sources.append([x, -.244, .334])
            targets.append([x*config.get('chinWidthScale', .95), config.get('chinDepth', -.250),
                            .334+config.get('chinRise', .021)])
    if config.get('anchors'):
        for side in [-1, 1]:
            for x, y, z in [[.033, -.254, .387], [.038, -.242, .382]]:
                sources.append([x*side, y, z])
                targets.append([x*side*.80, y+.006, config.get('seamHeight', .374)+.001])
            # Hold the neighboring cheek, muzzle pads and underside in place.
            for x, y, z in [[.052, -.230, .380], [.050, -.237, .360],
                            [.050, -.220, .340], [.033, -.238, .397],
                            [.011, -.277, .387], [.020, -.270, .389],
                            [.022, -.232, .325], [.040, -.225, .330]]:
                sources.append([x*side, y, z])
                targets.append([x*side, y, z])
        sources.append([0., -.236, .325])
        targets.append([0., -.240, .330])
    for fixed in config.get('fixedLandmarks', []):
        sources.append(fixed)
        targets.append(fixed)
    centers = np.array(sources)
    if config.get('jawFirst'):
        p = jaw_transform(p, config.get('jawDegrees', -12.))
        out = p.copy()
        centers = jaw_transform(centers, config.get('jawDegrees', -12.))
    delta = np.array(targets)-centers
    radius = config.get('radius', .022)
    def kernel(a, b, size=None):
        r = np.linalg.norm(a[:, None]-b[None, :], axis=2)/(size or radius)
        return np.exp(-r*r/2)
    # Fit the field, then use an exact compact boundary to hold the face still.
    def support(q):
        x, y, z = q.T
        cap = cap_base+cap_rise*smoothstep((abs(x)-.018)/.020)
        return (smoothstep((.075-abs(x))/.030)*smoothstep((-.175-y)/.035)
                *smoothstep((z-.310)/.018)*smoothstep((cap-z)/config.get('capFade', .008)))
    if config.get('flow'):
        q = p[active].copy()
        steps = config.get('flowSteps', 160)
        # Resolve progressively smaller distances as the contact is approached.
        times = 1.-(1.-np.linspace(0., 1., steps+1))**3
        for a, b in zip(times[:-1], times[1:]):
            t = (a+b)/2
            moving_centers = centers+t*delta
            rhs = delta/np.maximum(support(moving_centers)[:, None], .0001)
            size = radius*(1-t)+config.get('endRadius', radius)*t
            coef = np.linalg.solve(kernel(moving_centers, moving_centers, size)
                                   +np.eye(len(centers))*config.get('regularization', 1e-7), rhs)
            for first in range(0, len(q), 30000):
                part = q[first:first+30000]
                velocity = (kernel(part, moving_centers, size)@coef)*support(part)[:, None]
                middle = part+velocity*(b-a)/2
                q[first:first+30000] += ((kernel(middle, moving_centers, size)@coef)
                                        *support(middle)[:, None])*(b-a)
        out[active] = q
        return out
    delta /= np.maximum(support(centers)[:, None], .01)
    coefficients = np.linalg.solve(kernel(centers, centers)+np.eye(len(centers))*config.get('regularization', .001), delta)
    q = p[active]
    disp = np.empty_like(q)
    for first in range(0, len(q), 30000):
        disp[first:first+30000] = kernel(q[first:first+30000], centers)@coefficients
    out[active] += disp*support(q)[:, None]
    return out


def jaw_weights(points, config):
    """A smooth local jaw region for the mouth-only construction proof."""
    p = np.asarray(points)
    x, y, z = p.T
    lip = np.interp(y, [-.4, -.255, -.237, -.226, -.212, -.200, -.150, .2],
                    [.360, .362, .370, .382, .374, .367, .3604, .355])
    lip = np.minimum(lip, .370)
    floor = np.interp(y, [-.4, -.235, -.200, -.160, .2], [.295, .312, .3278, .3428, .35])
    return (smoothstep((lip-z+.007)/.014)*smoothstep((z-floor+.005)/.010)
            *smoothstep((.070-abs(x))/.035)*smoothstep((-.170-y)/.045))


def jaw_transform(points, degrees):
    """Dual-quaternion identity/jaw blend around the authored hinge."""
    p = np.asarray(points, float)
    w = jaw_weights(p, {})
    half = np.radians(degrees)/2
    angle = 2*np.arctan2(w*np.sin(half), 1-w+w*np.cos(half))
    hinge = np.array([0., -.172, .385])
    q = p-hinge
    c, s = np.cos(angle), np.sin(angle)
    out = q.copy()
    out[:, 1] = c*q[:, 1]-s*q[:, 2]
    out[:, 2] = s*q[:, 1]+c*q[:, 2]
    return out+hinge
