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


def inner_lip(p):
    """Coverage and depth on V39's upper return, in rest millimeters."""
    x, y, z = p.T
    a = abs(x)
    # Start within the shut band. Its back edge sweeps forward again at
    # the two points. Stop at the oral lining and taper into the corners.
    front = np.interp(a, [0, 16, 24, 29, 33, 38], [-257, -260, -257, -257, -252, -250])
    floor = np.interp(a, [0, 7, 20, 26, 31, 36], [376, 372, 372, 374, 377, 374])
    roof = (
        smooth(y - front, -1, 1)
        * smooth(y, -219, -221)
        * smooth(z - floor, -1, 0)
        * smooth(z, 390, 388)
        * smooth(a, 36, 34)
    )
    # Follow the raised far side of the fold and the falling edge at
    # the jaw. The exposed edge at the front keeps its original taper.
    fold = smooth(y, -249, -244)
    corner = (
        smooth(a, 28, 31)
        * smooth(a, 38.5, 36 + 0.6 * fold)
        * smooth(y, -252, -250)
        * smooth(y, -228, -233)
        * smooth(z, 368 - 1.5 * fold, 373 - 3.5 * fold)
        * smooth(z, 385 + 2 * fold, 383 + 2.5 * fold)
    )
    # Two small breaks in the oral mask show from across the open mouth.
    # Stay on the inner wall, away from the cheek and the lower rim.
    back_corner = (
        smooth(a, 31, 32.5)
        * smooth(a, 35, 34)
        * smooth(y, -221, -218)
        * smooth(y, -204, -207)
        * smooth(z, 380, 382)
        * smooth(z, 387, 385)
    )
    lower = (
        smooth(a, 22, 24)
        * smooth(a, 29, 27.5)
        * smooth(y, -242, -239)
        * smooth(y, -229, -231)
        * smooth(z, 355, 357)
        * smooth(z, 364, 362)
    )
    coverage = np.maximum.reduce([roof, corner, back_corner, lower])
    return coverage.astype("f"), smooth(y, -247, -222)


def root_digest(points, lengths):
    """Hash the first XYZ of each stored strand in curve order."""
    import hashlib

    starts = np.cumsum(lengths, dtype=np.int64) - lengths
    return hashlib.sha256(points[starts].astype("<f4", copy=False).tobytes()).hexdigest()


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
