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
    # End the lower return before it curls down the jaw in profile. Follow
    # the upper pad onto its bevel, where it still meets the open smile.
    along = y + 244 + 0.36 * (a - 38)
    d = np.maximum(d, along - 3.5)
    turn = smooth(along, 0, 11)
    tip = np.maximum.reduce(
        [
            abs(z - 379.6 - 5.5 * turn) - (2.55 - 1.4 * turn),
            36 - a,
            a - 47,
            -2 - along,
            along - 10,
        ]
    )
    d = np.minimum(d, tip)
    d[~np.isin(zone, [ZONES.index(k) for k in ("mask", "muzzle", "lips", "cheek")])] = (
        100
    )
    return d.astype("f")


def pigment(distance):
    return 1 - smooth(distance, -0.48, 0.67)


def cheek_parting(roots, zones, closed):
    # Only the longer nap at the cheek can sweep across the little shadow
    # below the upturn. Keep the short muzzle and orbital cut intact.
    i = np.flatnonzero((zones == ZONES.index("cheek")) & (abs(roots[:, 0]) > 49))
    x, y, z = closed[i].T
    amount = np.zeros(len(roots), "f")
    amount[i] = (
        smooth(abs(x), 50, 53)
        * smooth(abs(x), 67, 61)
        * smooth(y, -238, -235)
        * smooth(y, -227, -231)
        * smooth(z, 378, 381)
        * smooth(z, 389, 385)
    )
    return amount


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
    area = (abs(x) < 56) & (y < -210) & (z > 350) & (z < 400)
    dist = np.full(len(p), 100, "f")
    dist[area] = margin(p[area], zid[area])
    attr(body.data, "smile_band", pigment(dist))
    near = np.einsum("ij,ij->i", np.minimum(5, dist[ids]), w)
    # Comb the pale cheek down across the rear fold. These roots ride the
    # cheek as the mouth opens, leaving the dark lip on the upper pad.
    root = np.einsum("ij,ijk->ik", w, p[ids])
    veil = cheek_parting(points[:, 0], zones, root)
    i = np.flatnonzero((near < 3.2) | (veil > 0))
    tr = ids[i]
    r = root[i]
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
    cover = np.broadcast_to([0.0, -5.8, -7.7], r.shape)
    cover = np.einsum("ij,ikj,ikl->il", cover, a, b)
    path = old[:, :1] + np.linspace(0, 1, 5)[None, :, None] * cover[:, None]
    points[i] += veil[i, None, None] * (path - points[i])
    # Recheck the altered guides. Where a fold is too tight for the turn,
    # trim the proven original path instead.
    ok = clearance(sc, v, tr, w[i], zones[i], points[i])
    if not ok.all():
        points[i[~ok]] = old[~ok, :1] + 0.5 * delta[~ok]
    print("Lip velvet", len(i), "fallback", int((~ok).sum()), flush=True)
    return pigment(near)
