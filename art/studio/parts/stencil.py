"""stencil: a 2D outline drawn in a front, side or top plane and extruded straight through a depth range.

Use it to carve an opening traced from a sheet view (a mouth seen from the front, a nostril, a socket) so the
opening's outline matches the drawing exactly, which ellipsoids cannot (Hypnopet's D-shaped smile, 2026-10-23).

params:
    plane     "xz" (front view: outline in x and z, extruded along y), "yz" (side view, extruded along x) or
              "xy" (top view, extruded along z)
    outline   [[u, v], ...]: the closed outline in world meters in that plane (first point not repeated)
    depth     [a, b]: the extrusion range along the third axis, a < b
    round     rounding radius of the extrusion's two end faces (default 0.003): the end caps are blended with
              the outline by a smooth maximum of this radius
    smooth    when set, the outline points are control points of a closed centripetal Catmull-Rom spline sampled
              this many times, so the opening has no corners (a polygon's corners carved spikes at a mouth's ends)
    depthProfile optional [[v, low, high], ...] caps along the outline's second coordinate. A C2 taper
              lets a cavity widen toward its roof without widening the lower lip or using another cut.
    depthLift optional [[depth, lift], ...] moves the whole cross section along its second coordinate.
              A smooth rising cavity can follow a jaw without a second intersecting opening.
    depthLiftRange optional [low, high] fades that lift along the second coordinate, leaving a cavity
              floor fixed while its roof rises. The fade must be wide enough to stay monotone.

The distance is exact inside the outline's plane (distance to the nearest segment, negative inside, by the even-odd
rule) and combined with the depth slab by a smooth maximum, which is a bound, close near the side walls.
"""
import numpy as np

from .common import smax

AXES = {'xz': (0, 2, 1), 'yz': (1, 2, 0), 'xy': (0, 1, 2)}


def _spline(P, n):
    """Closed centripetal Catmull-Rom through P, n samples in all."""
    m = len(P)
    seg = max(n//m, 2)
    out = []
    for i in range(m):
        p0, p1, p2, p3 = P[i-1], P[i], P[(i+1) % m], P[(i+2) % m]
        t0 = 0.0
        t1 = t0+max(np.linalg.norm(p1-p0), 1e-9)**0.5
        t2 = t1+max(np.linalg.norm(p2-p1), 1e-9)**0.5
        t3 = t2+max(np.linalg.norm(p3-p2), 1e-9)**0.5
        for t in np.linspace(t1, t2, seg, endpoint=False):
            a1 = (t1-t)/(t1-t0)*p0+(t-t0)/(t1-t0)*p1
            a2 = (t2-t)/(t2-t1)*p1+(t-t1)/(t2-t1)*p2
            a3 = (t3-t)/(t3-t2)*p2+(t-t2)/(t3-t2)*p3
            b1 = (t2-t)/(t2-t0)*a1+(t-t0)/(t2-t0)*a2
            b2 = (t3-t)/(t3-t1)*a2+(t-t1)/(t3-t1)*a3
            out.append((t2-t)/(t2-t1)*b1+(t-t1)/(t2-t1)*b2)
    return np.asarray(out)


def _outline(params):
    poly = np.asarray(params['outline'], float)
    if poly.ndim != 2 or poly.shape[1] != 2 or len(poly) < 3:
        raise ValueError('stencil outline needs at least three [u, v] points')
    if params.get('smooth'):
        poly = _spline(poly, int(params['smooth']))
    return poly


def _plane(params):
    plane = params.get('plane', 'xz')
    if plane not in AXES:
        raise ValueError(f"stencil plane must be one of {', '.join(AXES)}")
    return AXES[plane]


def _depth(params):
    a, b = (float(t) for t in params['depth'])
    if not a < b:
        raise ValueError('stencil depth must be [a, b] with a < b')
    return a, b


def _depth_profile(params):
    if 'depthProfile' not in params:
        return None
    profile = np.asarray(params['depthProfile'], float)
    if (profile.ndim != 2 or profile.shape[1] != 3 or len(profile) < 2
            or not np.isfinite(profile).all() or np.any(np.diff(profile[:, 0]) <= 0)
            or np.any(profile[:, 1] >= profile[:, 2])):
        raise ValueError('depthProfile needs increasing finite [v, low, high] rows with low < high')
    return profile


def _caps(params, v):
    a, b = _depth(params)
    profile = _depth_profile(params)
    if profile is None:
        return a, b
    i = np.clip(np.searchsorted(profile[:, 0], v)-1, 0, len(profile)-2)
    t = np.clip((v-profile[i, 0])/(profile[i+1, 0]-profile[i, 0]), 0., 1.)
    t = t**3*(10-15*t+6*t*t)
    caps = profile[i, 1:]+(profile[i+1, 1:]-profile[i, 1:])*t[:, None]
    return caps[:, 0], caps[:, 1]


def _lift_profile(params):
    if 'depthLift' not in params:
        if 'depthLiftRange' in params:
            raise ValueError('depthLiftRange requires a depthLift profile')
        return None
    profile = np.asarray(params['depthLift'], float)
    if (profile.ndim != 2 or profile.shape[1] != 2 or len(profile) < 2
            or not np.isfinite(profile).all() or np.any(np.diff(profile[:, 0]) <= 0)):
        raise ValueError('depthLift needs increasing finite [depth, lift] rows')
    if 'depthLiftRange' in params:
        band = np.asarray(params['depthLiftRange'], float)
        if (band.shape != (2,) or not np.isfinite(band).all() or band[0] >= band[1]
                or np.max(np.abs(profile[:, 1]))*1.875 >= band[1]-band[0]):
            raise ValueError('depthLiftRange must keep the vertical coordinate map monotone')
    return profile


def _lift(params, depth):
    profile = _lift_profile(params)
    if profile is None:
        return np.zeros_like(depth)
    i = np.clip(np.searchsorted(profile[:, 0], depth)-1, 0, len(profile)-2)
    t = np.clip((depth-profile[i, 0])/(profile[i+1, 0]-profile[i, 0]), 0., 1.)
    t = t**3*(10-15*t+6*t*t)
    return profile[i, 1]+(profile[i+1, 1]-profile[i, 1])*t


def polygon_sdf(poly, uv, chunk=60000):
    """Signed distance from points uv (N, 2) to a closed polygon, negative inside (even-odd rule)."""
    if len(uv) > chunk:
        return np.concatenate([polygon_sdf(poly, uv[i:i+chunk], chunk) for i in range(0, len(uv), chunk)])
    a = poly
    b = np.roll(poly, -1, axis=0)
    e = b-a                                            # (M, 2)
    w = uv[:, None, :]-a[None, :, :]                   # (N, M, 2)
    t = np.clip((w*e[None]).sum(-1)/np.maximum((e*e).sum(-1), 1e-18)[None], 0.0, 1.0)
    proj = w-e[None]*t[..., None]
    dist = np.sqrt((proj**2).sum(-1)).min(axis=1)
    # even-odd crossing test along +u
    u, v = uv[:, 0][:, None], uv[:, 1][:, None]
    cond = (a[None, :, 1] > v) != (b[None, :, 1] > v)
    xcross = a[None, :, 0]+(v-a[None, :, 1])*(e[None, :, 0])/np.where(np.abs(e[None, :, 1]) < 1e-18, 1e-18, e[None, :, 1])
    inside = (cond & (u < xcross)).sum(axis=1) % 2 == 1
    return np.where(inside, -dist, dist)


def sdf(params, pts):
    pts = np.asarray(pts, float)
    iu, iv, iw = _plane(params)
    poly = _outline(params)
    uv = pts[:, [iu, iv]].copy()
    lift = _lift(params, pts[:, iw])
    if 'depthLiftRange' in params:
        low, high = params['depthLiftRange']
        t = np.clip((uv[:, 1]-low)/(high-low), 0., 1.)
        lift *= t**3*(10-15*t+6*t*t)
    uv[:, 1] -= lift
    a, b = _caps(params, uv[:, 1])
    d2 = polygon_sdf(poly, uv)
    w = pts[:, iw]
    dz = np.maximum(a-w, w-b)
    return smax(d2, dz, float(params.get('round', 0.003)))


def bounds(params):
    iu, iv, iw = _plane(params)
    poly = _outline(params)
    a, b = _depth(params)
    profile = _depth_profile(params)
    if profile is not None:
        a, b = profile[:, 1].min(), profile[:, 2].max()
    lo, hi = np.zeros(3), np.zeros(3)
    lo[iu], hi[iu] = poly[:, 0].min(), poly[:, 0].max()
    lo[iv], hi[iv] = poly[:, 1].min(), poly[:, 1].max()
    lift = _lift_profile(params)
    if lift is not None:
        lo[iv] += min(0., lift[:, 1].min()) if 'depthLiftRange' in params else lift[:, 1].min()
        hi[iv] += max(0., lift[:, 1].max()) if 'depthLiftRange' in params else lift[:, 1].max()
    lo[iw], hi[iw] = a, b
    return lo, hi
