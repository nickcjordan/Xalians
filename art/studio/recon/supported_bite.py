"""Supported closed muzzle study on the indexed Hypnopet V35 skin."""
import numpy as np
from .resting_muzzle import ramp


def rotate(yz, angle):
    """Close about the rig hinge. Coordinates in mm, positive angle in radians."""
    hinge = np.array([-172., 385.])
    c, s = np.cos(angle), np.sin(angle)
    return (np.asarray(yz) - hinge) @ [[c, -s], [s, c]] + hinge


def bite_angle(lower=(-249., 359.), upper_z=372.):
    """Rotate the estimated lower crown to the upper biting plane."""
    y, z = lower
    radius = np.hypot(y + 172, z - 385)
    if y >= -172 or not z < upper_z < 385 + radius:
        raise ValueError("Expected an open bite forward of the hinge")
    return np.arctan2(385-z, -172-y) + np.arcsin((upper_z-385)/radius)


def contact_height(open_chin, nose_z):
    """Height in mm from the nose base to the rotated open chin landmark."""
    return nose_z - rotate(open_chin, bite_angle())[1]


def seam_cover(upper, lower, x):
    """Measure horizontal cover in one section of the estimated arch.

    Supply crossing samples (y, z) in mm along the upper pad underside
    and leading lower roll. The closest pair locates the seam. Use the
    rearward point of the two for the conservative horizontal offset.
    """
    from scipy.spatial.distance import cdist

    upper, lower = np.asarray(upper), np.asarray(lower)
    if (abs(x) > 24 or any(a.ndim != 2 or a.shape[1] != 2 or not len(a)
                           or not np.isfinite(a).all() for a in (upper, lower))):
        raise ValueError("Expected two finite rim sections within the arch")
    distances = cdist(upper, lower)
    i, j = np.unravel_index(distances.argmin(), distances.shape)
    cover = arch(x)[0] - max(upper[i, 0], lower[j, 0])
    return cover, distances[i, j], upper[i], lower[j]


def shape(v35, rest, faces):
    """Fit the lower roll and lengthen the jaw.

    Pass the frozen V35 and open 654 vertex arrays in meters, with the
    corresponding indexed quads. A local crop needs a fixed outer border.
    Round the result to float32 once for the Blender mesh.
    """
    from scipy.interpolate import CubicSpline, RectBivariateSpline
    from .mouth_surface import fair

    q = np.array(v35, dtype=float, copy=True)
    rest = np.asarray(rest, float)
    if q.ndim != 2 or q.shape[1] != 3 or rest.shape != q.shape:
        raise ValueError("Expected matching N by 3 skin arrays")
    faces = np.asarray(faces)
    if faces.ndim != 2 or faces.shape[1] != 4:
        raise ValueError("Expected indexed skin quads")
    x, y, z = q.T*1000
    u = abs(x)
    rz = rest[:, 2]*1000
    ids = (u < 55) & (y < -145) & (z > 295) & (rz < 375) & (z < 385)
    u, y, z, rz = (a[ids] for a in (u, y, z, rz))
    # Follow the lower roll from its wet side out to the chin.
    dy = y + 252.4 - .016*u*u
    dz = 372 + .25*np.maximum(0, u-24) - z
    s = dz + .75*dy*np.tanh(dz/3)
    # Lower the jaw and blend back into the neck below the turn.
    depth = ramp((54-u)/32)*ramp((z-298)/21)*ramp((-145-y)/14)
    drop = 11.7 - 7.2*ramp((y+238)/68)
    outside = ramp((362-z)/11)
    height = z - drop * depth * outside

    # A rounded lip over the arch, narrowing to the chin below.
    lateral = [0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40]

    def across(curve):
        return CubicSpline(lateral, curve, bc_type='clamped')(u.clip(0, 40))

    lip = across([-263.95, -263.86, -263.45, -262.6, -261.4,
                  -259.8, -257.4, -253, -247, -239, -231])
    crest = across([377.2, 376, 374.5, 373.4, 373.05, 373.6, 374.3, 375.55, 377, 378, 379])
    side = (u/14)**2
    yshift = 4.1*side/(1+.09*side)
    zshift = 2.4*side/(1+.045*side)

    def fit(values):
        return CubicSpline(stations, np.asarray(values), axis=0)(s.clip(-16, 49))

    # Sample a side contour from the inner roll through the underside.
    stations = [-16, -12, -9, -7, -5, -3, 0, 3, 6, 9, 12, 16, 20, 24, 28, 33, 39, 44, 49]
    cy = fit([22, 15, 9, 7, 5.5, 3.1, .35, .3, 1.35, 2.85, 4.7, 7.1, 9, 10.7, 12.6, 16.7,
              24, 30, 36])
    cz = fit([-14, -14, -10, -4.2, -.65, 0, -2.3, -6, -9.6, -13, -16.1, -20.4,
              -25, -29.6, -34.1, -38.2, -41, -43, -44.6])
    ease = ramp((s-6)/25)
    cy += lip + ease*(-262.6+yshift-lip)
    cz += crest + ease*(377.2+zshift-crest)
    weight = ramp((42-u)/15)*ramp((373-rz)/10)
    weight *= ramp((13+np.maximum(dz, 0)*.74-dy)/6)
    weight *= ramp((49-s)/19)*ramp((s+16)/7)
    q[ids, 1] += .001*weight*(cy-y)
    q[ids, 2] += .001*(height-z+weight*(cz-height))

    # Fair the assembled roll before seating it against the upper pads.
    mask = np.zeros(len(q))
    mask[ids] = ramp((42-u)/10)*ramp((-192-y)/25)*ramp((373-rz)/9)*ramp((z-337)/14)
    edges = np.column_stack((faces.ravel(), np.roll(faces, 1, 1).ravel()))
    q = fair(q, edges, mask, 85)
    lift = across([1.75, 1.19, .99, 1.32, 1.84, 2.12, 2.28, 2.45, 2.51, 1.97, 0])
    lift *= ramp((370-rz)/11)*ramp((z-356)/15)*ramp((15-dy)/10)*ramp((40-u)/6)
    q[ids, 2] += .001*lift
    q = fair(q, edges, mask*ramp((abs(q[:, 0])*1000-26)/8), 24)
    u, front, height = q[ids].T*1000
    u = abs(u)

    # Make room behind the lip for the biting edge and the base of the crown.
    behind = front - arch(u)[..., 0]
    pocket = ramp((behind+5)/6)*ramp((18-behind)/11)*ramp((31-u)/6)
    pocket *= ramp((374-rz)/10)*ramp((height-351)/17)
    q[ids, 2] -= .007*pocket
    # Retract the lining while lifting the roll. A forward slide here
    # intersects the back of the lower arch halfway through closure.
    slide = (ramp((behind+7)/4)*ramp((14-behind)/13)*ramp((14-u)/11)
             *ramp((370-rz)/9)*ramp((height-352)/14))
    q[ids, 1] += .0008*slide
    q[ids, 2] -= .0035*slide
    # Separate the lip roll from the small round without cutting a groove.
    tuck = np.exp(-((height-354)/7.8)**2)*np.exp(-(u/22)**2)
    q[ids, 1] += .00155*tuck*ramp((-231-front)/16)*ramp((369-rz)/10)
    q = fair(q, edges, mask*ramp((q[:, 1]*1000+267)/16), 16)

    # Recut the short turn between the supported lip and the chin.
    u, y, z = q[ids].T*1000
    u = abs(u)
    tip = CubicSpline([331, 335, 338, 341, 344, 347, 350, 353, 356, 359, 362, 366, 370, 374],
                      [0, -.38, -1.85, -2.23, -2.02, -.98, .82, 2.56,
                       3.88, 3.84, 2.55, 1.04, 0, 0],
                      bc_type='clamped')(z.clip(331, 374))
    tip *= np.exp(-(u/21)**2)*ramp((-225-y)/18)
    # Roll away sooner on the sides. Return the commissures to V35.
    relief = across([0, .5, 1.72, 3.1, 4.25, 5.45, 6.25, 7.2, 8.3, 6.3, 0])
    relief *= ramp((z-333)/15)*ramp((-182-y)/36)
    relief *= 1-.68*ramp((z-355)/16)
    q[ids, 1] += .001*(tip+relief)*ramp((369-rz)/12)
    corner = ramp((u-23)/11)*ramp((z-349)/23)
    q[ids] += corner[:, None]*(np.asarray(v35)[ids]-q[ids])
    soften = np.zeros(len(q))
    soften[ids] = (ramp((u-10)/12)*ramp((53-u)/11)*ramp((z-320)/16)
                   *ramp((374-z)/14)*ramp((-164-y)/30)*ramp((356-rz)/11))
    q = fair(q, edges, soften, 270)

    # Depths in mm at 6 mm lateral intervals. The shallow reversal around
    # z = 354 stays near the center and disappears by the 12 mm column.
    u, y, z = q[ids].T*1000
    u = abs(u)
    levels = [338, 342, 346, 350, 354, 358, 362, 366, 370, 374]
    sections = np.array([
        [244, 242, 235, 217, 199, 183, 164, 135, 125],
        [249.5, 247.2, 241.4, 231.3, 216, 199, 177, 154, 130],
        [251.4, 250.1, 244.95, 235.6, 225, 210, 181, 159, 140],
        [251.28, 250.5, 246.55, 238.9, 231, 218, 196, 175, 156],
        [251.15, 250.65, 247.9, 242.3, 236.3, 225, 205, 184, 165],
        [253, 252, 249.6, 245.9, 239.8, 230, 213, 194, 174],
        [256.1, 254.5, 252.2, 249.3, 243.4, 234, 219, 202, 190],
        [259.6, 258.0, 255.3, 252.3, 246.5, 237.5, 224, 212, 198],
        [262.1, 261.1, 258.4, 255, 249.7, 239.5, 227.6, 220, 208],
        [262.4, 261.8, 259.4, 256.3, 251.3, 241, 230.5, 224, 218],
    ])
    grid = np.column_stack([sections[:, :0:-1], sections])
    surface = RectBivariateSpline(levels, range(-48, 49, 6), grid)
    offset = -surface.ev(z, u)-y
    fit_weight = ramp((375-z)/8)*ramp((z-337)/9)*ramp((42-u)/13)
    fit_weight *= ramp((352+.2*u-rz)/7)*ramp((-197-y)/26)*ramp((10-abs(offset))/6)
    q[ids, 1] += .001*offset*fit_weight
    # Follow the upsweep of the pads through the last part of the seam.
    corner_lift = (ramp((u-9)/16)*ramp((38-u)/10)*ramp((359-rz)/7)
                   *ramp((z-362)/11)*ramp((-232-y)/13))
    q[ids, 2] += .00059*corner_lift
    soften[ids] = (ramp(u/19)*ramp((51-u)/20)*ramp((372-z)/21)
                   *ramp((z-333)/16)*ramp((-203-y)/30)*ramp((353-rz)/9))
    return fair(q, edges, soften, 225)


def arch(x):
    """Estimated front edge of contact, millimeters. Ends at x = +/-24."""
    x = np.asarray(x)
    y = rotate([-249., 359.], bite_angle())[0]
    return np.stack([y+.010*x*x, 372+.006*x*x], axis=-1)


def crown_height(x):
    """Visible part of the estimated crowns, tapering to the inner corners."""
    return 2.5 - 1.8*(np.asarray(x)/24)**2


def possible_contacts(rest, closed, triangles, steps=10):
    """Conservatively bound triangle contact over the entire linear blend.

    Inputs are in mm. Model each opposing crown as a continuous 2 mm deep
    band on the arch. Return possible contacts, including unresolved boxes.
    The lower arch turns about the jaw hinge as the skin blends linearly.
    """
    a = np.asarray(rest, float)[triangles]
    b = np.asarray(closed, float)[triangles]
    if a.ndim != 3 or a.shape[1:] != (3, 3) or a.shape != b.shape:
        raise ValueError("Expected matching triangle positions")
    if steps < 0 or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Expected finite geometry and nonnegative subdivision depth")
    angle = bite_angle()
    hits = []
    for lower in (False, True):
        # Bound each vertex's speed in the frame of the corresponding arch.
        speed = np.linalg.norm(b-a, axis=2)
        if lower:
            radius = [np.linalg.norm(p[:, :, 1:]-[-172, 385], axis=2) for p in (a, b)]
            speed += angle*np.maximum(*radius)
        speed = speed.max(1)
        active = np.arange(len(a))
        time = np.full(len(a), .5)
        for level in range(steps+1):
            if not len(active):
                break
            half = .5**(level+1)
            err = speed[active]*half
            p = a[active]+(b[active]-a[active])*time[:, None, None]
            x, y, z = p.transpose(2, 0, 1)
            if lower:
                theta = angle*(1-time[:, None])
                c, s = np.cos(theta), np.sin(theta)
                y, z = (c*(y+172)+s*(z-385)-172,
                        c*(z-385)-s*(y+172)+385)
            # Bound the entire triangle, including the interior, by intervals.
            lo = np.maximum(0, np.maximum(x.min(1), -x.max(1))-err)
            hi = np.minimum(24, np.maximum(-x.min(1), x.max(1))+err)
            yl, zl = arch(lo).T
            yh, zh = arch(hi).T
            h = crown_height(lo)
            if lower:
                zl -= h
            else:
                zh += h
            keep = ((lo <= hi) & (y.max(1)+err >= yl) & (y.min(1)-err <= yh+2)
                    & (z.max(1)+err >= zl) & (z.min(1)-err <= zh))
            active, time = active[keep], time[keep]
            if level < steps:
                active = np.tile(active, 2)
                time = np.r_[time-half/2, time+half/2]
        hits.append(np.unique(active))
    return hits


def blend_clear(rest, closed, triangles, refinements=3):
    """Bound clearance in mm. Return False if any box is still ambiguous."""
    if refinements < 0:
        raise ValueError("Expected nonnegative refinement count")
    a, b = np.asarray(rest)[triangles], np.asarray(closed)[triangles]
    for level in range(refinements+1):
        tri = np.arange(a.shape[0]*3).reshape(-1, 3)
        upper, lower = possible_contacts(a.reshape(-1, 3), b.reshape(-1, 3), tri, 9)
        keep = np.union1d(upper, lower)
        if not len(keep):
            return True
        if level == refinements:
            return False

        def subdivide(p):
            p = p[keep]
            m = (p+np.roll(p, -1, 1))/2
            corners = np.stack([p, m, np.roll(m, 1, 1)], axis=2)
            return np.concatenate([m, corners.reshape(-1, 3, 3)])
        a, b = subdivide(a), subdivide(b)
