"""Surface pigment on the V39 smile, measured in the shut pose, bound once."""

import numpy as np

from surface.coat import ZONES, smooth


def margin(p, zone):
    x, y, z = p.T
    a = abs(x)
    # Lower tangent of each lip pad at the fold. The seam runs underneath
    # the overhang, so carry the color onto the lower bevel of the pad.
    knots = [0, 3, 7, 11, 15, 19, 23, 27, 31, 35, 39, 42]
    height = np.interp(
        a,
        knots,
        [378, 376, 374.6, 373.7, 373.3, 373.4, 374, 375, 376.7, 378.6, 380, 380.4],
    )
    depth = np.interp(
        a, knots, [261, 262, 261, 260, 258, 256, 253, 247, 240, 234, 227, 225]
    )
    taper = smooth(a, 19, 40)
    d = abs(z - height - 0.63) - (1.97 - 1.08 * taper)
    d = np.maximum(d, a - 41.6)
    # Keep the short central groove continuous down to the parting.
    d = np.minimum(d, np.maximum.reduce([a - 1.29, 378 - z, z - 393]))
    d = np.maximum(d, y + depth - 5)
    # The folds at the opening run diagonally into the cheek.
    corner = np.maximum.reduce(
        [abs(z - 378.55) - 2.42, 23 - a, a - 38.75, y + 222, -y - 245]
    )
    inside = np.maximum.reduce(
        [abs(z - 377.9) - 3.2, -depth - y + 0.4, y + 222, a - 29]
    )
    d = np.minimum.reduce([d, corner, inside])
    d[~np.isin(zone, [ZONES.index(k) for k in ("mask", "muzzle", "lips", "cheek")])] = (
        100
    )
    return d.astype("f")


def pigment(distance):
    return 1 - smooth(distance, -0.48, 0.67)


def groom(sc, v, ids, w, zones, points, zid):
    import bpy

    from surface.binding import array, attr
    from surface.coat import unit
    from surface.contact import clearance, controls, frame

    controls(sc, mouth=1)
    body = sc.objects["body"]
    p = (
        array(
            body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices,
            "co",
        )
        * 1000
    )
    x, y, z = p.T
    area = (abs(x) < 50) & (y < -210) & (z > 350) & (z < 400)
    dist = np.full(len(p), 100, "f")
    dist[area] = margin(p[area], zid[area])
    attr(body.data, "smile_band", pigment(dist))
    near = np.einsum("ij,ij->i", np.minimum(5, dist[ids]), w)
    i = np.flatnonzero(near < 3.2)
    tr = ids[i]
    r = np.einsum("ij,ijk->ik", w[i], p[tr])
    a = frame(p, tr)
    b = frame(v, tr)
    # Part the nap away from the seam on its own tangent plane.
    gradient = np.stack(
        [
            margin(r + e, zones[i]) - margin(r - e, zones[i])
            for e in np.eye(3, dtype="f") * 0.32
        ],
        1,
    )
    uv = np.einsum("ij,ikj->ik", gradient, a[:, :2])
    away = np.einsum("ik,ikj->ij", unit(uv), b[:, :2])
    old = points[i].copy()
    delta = old - old[:, :1]
    pull = 1 - smooth(near[i], 0.25, 3.2)
    cross = np.minimum(0, np.einsum("ijk,ik->ij", delta, away))
    shifted = delta - cross[:, :, None] * away[:, None]
    length = 1 - 0.43 * pull[:, None, None]
    points[i] = old[:, :1] + length * (delta + (shifted - delta) * pull[:, None, None])
    # Recheck the altered guides. Where a fold is too tight for the turn,
    # trim the proven original path instead.
    ok = clearance(sc, v, tr, w[i], zones[i], points[i])
    if not ok.all():
        points[i[~ok]] = old[~ok, :1] + 0.5 * delta[~ok]
    print("Lip velvet", len(i), "fallback", int((~ok).sum()), flush=True)
    return pigment(near)
