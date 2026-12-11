"""Hypnopet V22 underjaw correction and triangle-section sag measurements."""
import numpy as np

from .resting_muzzle import ramp


def target_profile():
    """Draw the intended side contour in millimeters, ordered lip to neck."""
    from scipy.interpolate import CubicSpline

    # Lower lip, shallow tuck and the forward sweep of the chin.
    lip = [(-252.09, 370), (-251.78, 368.1), (-251.20, 366),
           (-250.99, 364.6), (-251.18, 362.5), (-251.61, 360)]
    # Circle tangent to the front of the chin, then the jaw and throat.
    angle = np.deg2rad(np.arange(0, 68, 8))
    turn = [-243.35, 357.7] - 8.5*np.column_stack((np.cos(angle), np.sin(angle)))
    jaw = [(-242, 347.9), (-236, 345.55), (-225, 342.5),
           (-215, 340.7), (-205, 339.5), (-190, 338.05),
           (-175, 334.95), (-164, 329.05), (-158.1, 319.9),
           (-154.55, 313.4), (-152.6, 307.4)]
    points = np.vstack((lip, turn, jaw))
    distances = np.linalg.norm(np.diff(points, axis=0), axis=1)
    length = np.r_[0., np.cumsum(distances)]
    curve = CubicSpline(length, points)
    return curve(np.linspace(0, length[-1], 2049))


def shape(v22):
    """Fair the closed chin through to the throat on V22 skin in meters."""
    from scipy.interpolate import RectBivariateSpline

    q = np.array(v22, dtype=float, copy=True)
    if q.ndim != 2 or q.shape[1] != 3:
        raise ValueError("Expected N by 3 V22 coordinates")
    x, y, z = q.T * 1000
    u = abs(x)
    # Each diagonal ray has constant x and y-z. Moving along these rays
    # continues the lip turn underneath without crossing adjacent rays.
    s = y - z + 596
    mask = (u < 65) & (s > -24) & (s < 139) & (z < 370) & (y < -140)
    s, u, y, z = (v[mask] for v in (s, u, y, z))
    # Rows sample x = 0 to 70 mm in 10 mm steps. Columns follow s.
    # Heights in millimeters across the chin, from center to cheek.
    # The chin round spreads into a much longer arc out toward the smile.
    knots = [-24, -16, -10, -4, 2, 10, 20, 36, 56, 76, 92, 104, 112, 120, 127, 133, 139]
    sections = [
        [368.1, 361.98, 357.06, 351.62, 348.10, 345.6, 343.35, 340.68,
         337.88, 335.15, 331.3, 327.15, 323.4, 318.8, 314.1, 309.8, 304.9],
        [369.7, 363.55, 359.05, 353.7, 350.20, 347., 344.65, 341.8,
         339.36, 336.32, 332.5, 328.75, 325.25, 321.05, 316.7, 312.2, 307.3],
        [377., 367.4, 363.15, 358.88, 355.4, 351.65, 348.45, 345.2,
         342.8, 340.15, 336.9, 334.25, 331.8, 326.8, 321.7, 316.9, 312.0],
        [378., 373.75, 369.65, 366., 362.8, 359., 354.95, 351.05,
         347.8, 345., 343., 341.45, 337.7, 332.45, 327.2, 322.8, 318.5],
        [381., 382., 379.6, 375.7, 372.3, 368.55, 364.1, 358.3,
         352.95, 349.3, 349., 348.3, 345.85, 341.4, 336.9, 332.8, 328.5],
        [384., 381., 378.6, 376., 373.8, 370.85, 368., 363.65,
         358., 354.2, 355.4, 355.7, 356.4, 358.2, 360., 362.0, 364.0],
        [385., 381.5, 379., 376.5, 374.3, 371.65, 369.2, 366.3,
         363.7, 361., 361.2, 361.4, 365., 368., 370., 371.0, 372.0],
        [388., 383., 380., 378., 376., 374., 374.4, 374.6,
         369., 368.5, 369., 370., 371., 372., 373., 374.0, 375.0],
    ]
    # Reflect the samples for a smooth midline, then interpolate in both
    # directions. The fit is only applied to the outer lower surface.
    grid = sections[:0:-1] + sections
    surface = RectBivariateSpline(range(-70, 71, 10), knots, grid).ev(u, s)
    # Intersect the target with each diagonal ray. Widen and lift the
    # side sections progressively before blending back into the cheeks.
    profile = target_profile()
    station = profile[:, 0] - profile[:, 1] + 596
    spread = (u/12)**2
    scale = 1 + .08*spread/(1+.22*spread)
    along = (s+5.05)/scale - 5.05
    height = np.interp(along, station, profile[:, 1])
    height = 354 + (height-354)*scale + 2.65*spread/(1+.16*spread)
    height -= 1.95 * ramp((s-54)/50) * spread/(1+.25*spread)
    cheek = ramp((32-u)/20)
    mix = cheek*ramp((133-s)/25)
    surface += mix*(height-surface)
    center = ramp((19-u)/12)
    weight = ramp((370-z)/(10-6*center)) * ramp((s+25)/(11-9*center))
    weight *= ramp((65-u)/13) * ramp((139-s)/13) * ramp((-140-y)/12)
    weight *= ramp((surface+10-z)/6)
    q[mask, 1:] += (.001 * weight * (surface-z))[:, None]
    return q


def sag_profile(profile):
    """Measure a front-to-back jaw section of (y,z) points in millimeters.

    Return overall sag, its distance from the chin (None for zero sag),
    rear sag, and height above the chord at the first-third boundary.
    Use the full chin-to-throat chord for both sag measurements.
    """
    p = np.asarray(profile, dtype=float)
    if (p.ndim != 2 or p.shape[1] != 2 or len(p) < 2 or
            not np.isfinite(p).all() or np.any(np.diff(p[:, 0]) < 0)
            or p[0, 0] == p[-1, 0]):
        raise ValueError("Expected an ordered, finite profile with nonzero span")
    line = np.interp(p[:, 0], p[[0, -1], 0], p[[0, -1], 1])
    offset = line - p[:, 1]
    depth = p[:, 0] - p[0, 0]
    third = depth[-1] / 3
    boundary = np.interp(third, depth, offset)
    peak = offset.argmax()
    where = float(depth[peak]) if offset[peak] > 0 else None
    rear = max(boundary, offset[depth >= third].max())
    return float(offset[peak]), where, float(rear), float(-boundary)


def chord_sag(profile):
    """Downward excess (mm) for a front-to-back polyline of (y,z) in mm."""
    return sag_profile(profile)[0]


def _section(points, triangles, x_mm):
    """Intersect each triangle with the lateral plane in millimeters."""
    p = np.asarray(points, dtype=float)*1000
    t = np.asarray(triangles)
    if p.ndim != 2 or p.shape[1] != 3 or t.ndim != 2 or t.shape[1] != 3:
        raise ValueError("Expected skin vertices in meters and indexed triangles")
    x = p[t, 0]
    t = t[(x.min(1) <= x_mm) & (x.max(1) > x_mm)]
    a, b = p[t], p[np.roll(t, 1, axis=1)]
    hit = (a[:, :, 0] <= x_mm) != (b[:, :, 0] <= x_mm)
    a, b = a[hit], b[hit]
    frac = (x_mm-a[:, 0]) / (b[:, 0]-a[:, 0])
    return (a + frac[:, None]*(b-a))[:, 1:].reshape(-1, 2, 2)


def chin_radius(points, triangles, x_mm):
    """Fit a circle to 45 diagonal cuts through the closed chin turn.

    Return radius and maximum absolute radial error in millimeters.
    """
    segments = _section(points, triangles, x_mm)
    s = segments[:, :, 0] - segments[:, :, 1] + 596
    sample = np.linspace(-13, -2, 45)
    tip = []
    for station in sample:
        hit = (s.min(1) <= station) & (s.max(1) > station)
        left, right = s[hit].T
        a, b = segments[hit, :, 1].T
        z = a + (b-a)*(station-left)/(right-left)
        if not np.any(z > 300):
            raise ValueError("Section does not cross the chin")
        height = z[z > 300].min()
        tip.append([station+height-596, height])
    p = np.array(tip)
    design = np.column_stack([2*p, np.ones(len(p))])
    coeffs, _, rank, _ = np.linalg.lstsq(design, (p*p).sum(1), rcond=None)
    if rank < 3:
        raise ValueError("Cannot fit a circle to a straight line")
    center = coeffs[:2]
    radius = np.sqrt(coeffs[2] + center @ center)
    error = abs(np.linalg.norm(p-center, axis=1)-radius)
    return float(radius), float(error.max())


def underside(points, triangles, x_mm):
    """Cut the skin at x_mm. Return chin-to-throat (y,z) crossings in mm.

    The lowest point in the front chin window (y <= -225 mm) includes
    the round on 654 and stops before V22's rear bulge. End at the open
    jaw's neck turn at y = -164 mm. Include both exact clipping planes.
    """
    segments = _section(points, triangles, x_mm)
    start, end = -225., -164.
    # Clip at every triangle crossing. Take the lowest intersection at
    # each depth, excluding the mouth interior and overhanging pads.
    yy = segments[:, :, 0]
    segments = segments[(segments[:, :, 1].min(1) > 300) &
                        (yy.max(1) >= -260) & (yy.min(1) <= end)]
    a, b = segments.transpose(1, 0, 2)
    depths = np.unique(np.r_[a[:, 0], b[:, 0], start, end])
    depths = depths[(depths >= -260) & (depths <= end)]
    height = np.full_like(depths, np.inf)
    for (y0, z0), (y1, z1) in zip(a, b):
        if y1 < y0:
            y0, y1, z0, z1 = y1, y0, z1, z0
        i, j = depths.searchsorted([y0, y1])
        sl = slice(i, j+1)
        z = np.interp(depths[sl], [y0, y1], [z0, z1]) if y0 != y1 else min(z0, z1)
        height[sl] = np.minimum(height[sl], z)
    if not np.isfinite(height).all():
        raise ValueError("Section does not span the jaw")
    tip = height[depths <= start].argmin()
    return np.column_stack((depths[tip:], height[tip:]))


def profile_overlay(reference, candidate):
    """Trace matched RGBA side views in blue and amber on a pale proof.

    Both inputs are PIL images at the same crop and magnification.
    Use a wider reference stroke to show where both outlines agree.
    """
    from PIL import Image, ImageFilter

    if (reference.size != candidate.size or
            any(im.mode != 'RGBA' for im in (reference, candidate))):
        raise ValueError("Expected matching RGBA renders")
    white = Image.new('RGB', candidate.size, 'white')
    base = white.copy()
    base.paste(candidate, mask=candidate.getchannel('A'))
    proof = Image.blend(base, white, .44)
    for source, color, size in [(reference, '#1371bc', 9), (candidate, '#ce7200', 5)]:
        alpha = source.getchannel('A')
        lo = np.asarray(alpha.filter(ImageFilter.MinFilter(size)))
        hi = np.asarray(alpha.filter(ImageFilter.MaxFilter(size)))
        proof.paste(color, (0, 0, *candidate.size), Image.fromarray(hi-lo))
    return proof
