"""Seeded area sampling, soft clumps and arced strand profiles."""

import numpy as np

from surface.coat import GROOM, ZONES, smooth, unit

# Subsampling trials at 4x expose holes first on the crown and front toes.
RETAIN = {"muzzle": 0.965, "crown": 0.92, "sock": 0.82, "hind_foot": 0.65}


def sample(v, triangles, zone, eye, rng, quality):
    a, b, c = v[triangles].transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) * 0.005
    minimum = 40.5 - 1.33 * smooth(-v[:, 1], 202, 219)
    valid = (
        (zone[triangles].max(1) < len(GROOM))
        & (area > 1e-7)
        & ((eye - minimum)[triangles].min(1) > 0.0)
    )
    triangles = triangles[valid]
    zid = zone[triangles[:, 0]]
    area = area[valid]
    params = np.array(list(GROOM.values()), "f")
    density = params[zid, 1] * quality
    # Randomized systematic sampling gives the right expectation even on tiny faces.
    cumulative = np.cumsum(area * density, dtype="d")
    index = np.searchsorted(
        cumulative, np.arange(rng.random(), cumulative[-1] if len(cumulative) else 0.0)
    )
    ids = triangles[index]
    u, s = rng.random((2, len(ids)), dtype="f")
    s = np.sqrt(s)
    weights = np.stack([1 - s, (1 - u) * s, u * s], axis=1)
    return (
        ids,
        weights,
        zid[index],
        np.bincount(zid, weights=area, minlength=len(GROOM)),
    )


def strands(v, n, ids, w, zid, color, flow, rng, quality):
    def at(field):
        return np.einsum("ij,ij...->i...", w, field[ids])

    def random(width=1):
        return rng.standard_normal((len(ids), width), dtype="f")

    p = at(v)
    normal = unit(at(n))
    length, _, lift, size, strength, taper, radius = np.array(
        list(GROOM.values()), "f"
    )[zid].T
    # A displaced lattice sets local locks. Project attraction into the skin tangent.
    grain = np.isin(zid, [ZONES.index("outer_ear"), ZONES.index("flank")])
    size = np.where(grain, 4.5, size)
    size = size[:, None]
    q = (
        p @ np.array([[0.8, 0.48, 0.36], [-0.6, 0.64, 0.48], [0, -0.6, 0.8]], "f")
    ) / size
    cell = np.floor(
        q + 0.19 * np.sin(q[:, [2, 0, 1]] * 2.3) + 0.11 * np.sin(q[:, [1, 2, 0]] * 3.7)
    )
    phase = cell @ np.array(
        [[0.71, 1.23, 4.53], [2.1, 0.65, 0.17], [0.61, 2.36, 1.9]], "f"
    )
    jitter = np.sin(phase * 5.23 + np.sin(phase[:, [1, 2, 0]]) * 7.9)
    offset = ((cell + 0.5 + 0.24 * jitter - q) * size) @ np.array(
        [[0.8, -0.6, 0], [0.48, 0.64, -0.6], [0.36, 0.48, 0.8]], "f"
    )
    tangent = lambda d: d - normal * (d * normal).sum(1, keepdims=True)
    d = unit(tangent(unit(at(flow)) + 0.045 * jitter + 0.035 * random(3)))
    # Comb outward from the lid aperture, away from the closing seam.
    side = np.sign(p[:, 0])
    delta = p - np.column_stack(
        [40.607 * side, np.full(len(p), -206.4, "f"), np.full(len(p), 435.8, "f")]
    )
    gaze = np.stack([side * 0.34, side * 0 - 0.94, side * 0 + 0.035], 1)
    radial = unit(delta - gaze * (gaze * delta).sum(1, keepdims=True))
    close = smooth(np.linalg.norm(delta, axis=1), 49, 41)[:, None]
    d = unit(d * (1 - close) + unit(tangent(radial)) * close)
    # Plush base. An arc lies in one continuous comb with minimal convergence.
    short = (
        (zid == ZONES.index("muzzle"))
        | (
            (np.abs(p[:, 0]) < 49)
            & (p[:, 2] < 395)
            & (p[:, 2] > 313)
            & (p[:, 1] < -150)
        )
        | (np.linalg.norm(delta, axis=1) < 48)
    )
    length = np.where(short, np.minimum(length, 2.44), length)[:, None]
    length *= np.clip(0.97 + 0.024 * random(), 0.87, 1.0)
    lift = (lift * (1 + grain * 0.078 * jitter[:, 0]))[:, None]
    d = unit(d + strength[:, None] * tangent(offset) / size)
    tail = (zid >= ZONES.index("tail_root"))[:, None]
    plume = unit(p - np.array([0, 226, 254], "f"))
    move = unit(normal * lift + d * np.sqrt(1 - lift**2))
    move = np.where(tail, plume, move)
    ts = np.linspace(0, 1, 5, dtype="f")
    points = []
    for t in ts:
        pt = p + length * (move * t + normal * (0.24 * t * (1 - t)))
        if t:
            near = close[:, 0] > 0
            vec = pt[near] - p[near] + delta[near]
            pt[near] += unit(vec) * np.maximum(
                0, 40.45 + 0.36 * t - np.linalg.norm(vec, axis=1, keepdims=True)
            )
            pt[:, 2] = np.maximum(pt[:, 2], 0.1)
        points.append(pt)
    points = np.stack(points, axis=1).astype("f")
    arc = np.linalg.norm(np.diff(points, axis=1), axis=2).sum(axis=1)
    ratio = np.minimum(1.0, length[:, 0] / np.maximum(arc, 0.001))
    points = p[:, None] + (points - p[:, None]) * ratio[:, None, None]
    tint = at(color) * (1 + 0.014 * random() + 0.021 * jitter[:, 2:])
    tint[grain] *= 1 + 0.059 * jitter[grain, 2:3]
    tint[zid == ZONES.index("saddle")] *= np.array([0.90, 0.82, 0.71], "f")
    radii = (0.05 + (radius[:, None] * 1.88 - 0.05) * (1 - ts) ** taper[:, None]) * min(
        1.65, quality**-0.42
    )
    radii[zid == ZONES.index("muzzle")] *= 1.30
    return points, tint, radii


def point_counts(points):
    """Store longer sections in full. The short nap only needs one midpoint."""
    chord = np.linalg.norm(points[:, -1] - points[:, 0], axis=1)
    return np.where(chord > 12.2, 5, 3).astype("i")


def unpack(film, lengths):
    start = np.cumsum(lengths, dtype=np.int64) - lengths
    idx = np.where(lengths[:, None] == 5, np.arange(5), [0, 0, 1, 1, 2])
    out = film[start[:, None] + idx]
    short = lengths == 3
    out[short, 1::2] = (out[short, 0:4:2] + out[short, 2:5:2]) * 0.5
    return out


def statistics(points, zid, area, n, ids, w):
    length = np.linalg.norm(np.diff(points, axis=1), axis=2).sum(1)
    normal = unit(np.einsum("ij,ijk->ik", w, n[ids]))
    lift = np.sum(normal * (points[:, -1] - points[:, 0]), axis=1)
    result = {}
    for j, name in enumerate(GROOM):
        hit = zid == j
        if hit.any():
            result[name] = {
                "count": int(hit.sum()),
                "cm2": float(area[j]),
                "density": float(hit.sum() / area[j]),
                "length": float(length[hit].mean()),
                "lift": float(lift[hit].mean()),
            }
    return result
