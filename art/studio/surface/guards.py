"""A second, seeded population of gathered fibers over the original plush."""

from itertools import product

import numpy as np

from surface.coat import ZONES, unit
from surface.strands import point_counts


def scatter(roots, rng, spacing=5.95):
    """Dart throwing on actual root sites. The spatial hash only accelerates rejection."""
    neighbors = tuple(product((-1, 0, 1), repeat=3))
    grid = {}
    sites = []
    cells = np.floor(roots / spacing).astype(int).tolist()
    coords = roots.tolist()
    for j in rng.permutation(len(roots))[: min(len(roots), 115000)]:
        i = int(j)
        x, y, z = cells[i]
        a, b, c = coords[i]
        if any(
            (a - p) ** 2 + (b - q) ** 2 + (c - r) ** 2 < spacing * spacing
            for dx, dy, dz in neighbors
            for p, q, r in grid.get((x + dx, y + dy, z + dz), ())
        ):
            continue
        grid.setdefault((x, y, z), []).append((a, b, c))
        sites.append(i)
    return np.array(sites, dtype="i")


def patches(roots, normals, centers, width, rng, count):
    """Gather local follicles on the same side of a fold as each guide."""
    cells = np.floor(roots / 5).astype("i")
    stride = np.array([1, 1024, 1024**2], "i")
    keys = cells @ stride
    order = keys.argsort(kind="stable")
    keys = keys[order]
    offsets = np.array(list(product((-1, 0, 1), repeat=3)), "i") @ stride
    search = (cells[centers] @ stride)[:, None] + offsets
    begin, end = [np.searchsorted(keys, search, side=k) for k in ("left", "right")]
    groups = []
    hits = []
    for idx in range(0, len(centers), 512):
        sl = slice(idx, idx + 512)
        size = (end[sl] - begin[sl]).ravel()
        spans = np.cumsum(size)
        if not spans[-1]:
            continue
        code = np.repeat(np.arange(len(size)), size)
        sample = order[np.arange(spans[-1]) + (begin[sl].ravel() - spans + size)[code]]
        group = idx + code // len(offsets)
        site = centers[group]
        inside = (
            np.sum((roots[sample] - roots[site]) ** 2, axis=1)
            < (0.5 * width[group]) ** 2
        )
        inside &= np.sum(normals[sample] * normals[site], axis=1) > 0.86
        sample = sample[inside]
        group = group[inside]
        # A cyclic permutation spreads roots over the patch. Each repeated
        # triangle receives a fresh pair of coordinates in the final pass.
        sort = np.argsort(group + rng.random(len(group)))
        sample = sample[sort]
        unique, base, num = np.unique(
            group[sort], return_index=True, return_counts=True
        )
        valid = num >= 3
        groups.append(np.repeat(unique[valid], count))
        pick = base[valid, None] + np.arange(count) % num[valid, None]
        hits.append(sample[pick.ravel()])
    return np.concatenate(groups), np.concatenate(hits)


def coat(v, n, ids, w, zones, color, flow, pale, seed, quality):
    rng = np.random.default_rng([seed, 607])
    allowed = [
        ZONES.index(k)
        for k in (
            "flank",
            "saddle",
            "belly",
            "haunch",
            "foreleg",
            "bib",
            "outer_ear",
            "ear_tip",
        )
    ]
    base = np.flatnonzero(np.isin(zones, allowed))

    def at(data):
        return np.einsum("ij,ij...->i...", w[base], data[ids[base]])

    roots = at(v)
    normal = unit(at(n))
    # Short guards on the shell. Stay out of the cream piping, orbital
    # guard and close throat. Leave all foot, tail and facial fibers alone.
    x, y, z = roots.T
    ear = zones[base] >= ZONES.index("outer_ear")
    chest = zones[base] == ZONES.index("bib")
    under = (z < 321) & (z > 58) & ((y > -142) | (z < 281))
    under = np.where(chest, (z > 179) & (z < 303) & (y < -125) & (abs(x) > 21), under)
    eligible = np.where(ear, (abs(x) > 64) & (at(pale) < 0.56), under)
    eligible &= (abs(x) - 40.607) ** 2 + (y + 206.4) ** 2 + (z - 435.8) ** 2 > 55**2
    base = base[eligible]
    roots = roots[eligible]
    normal = normal[eligible]
    sites = scatter(roots, rng)
    center = roots[sites]
    k = zones[base[sites]]
    x, y, z = center.T
    ear = k >= ZONES.index("outer_ear")
    front = k == ZONES.index("foreleg")
    rear = k == ZONES.index("haunch")
    elbow = front & (y > -67) & (abs(z - 165) < 22)
    hock = rear & (y > 172) & (abs(z - 136) < 24)
    rim = ear & ((abs(normal[sites, 1]) > 0.76) | (z < 103))
    length = np.full(len(k), 26, "f")
    length[front] = np.interp(z[front], [119, 166], [10.5, 16.5])
    length[rear] = np.interp(z[rear], [108, 151, 189], [11.5, 22.5, 26.5])
    length[hock] = 18
    length[elbow] = 21
    length[k == ZONES.index("bib")] = 22
    length[ear] = 14.4
    length[rim] = 12.6

    def noise():
        return 2 * rng.random(len(sites), dtype="f") - 1

    length *= 1 + np.where(ear, 0.145, 0.163) * noise()
    width = 9.05 + 0.95 * noise()
    width[ear & ~rim] *= 0.82
    group, sample = patches(
        roots, normal, sites, width, rng, max(6, round(32 * quality))
    )
    triangles = ids[base[sample]]
    u, s = rng.random((2, len(group)), dtype="f")
    s = np.sqrt(s)
    bary = np.stack([1 - s, (1 - u) * s, u * s], 1)
    bary = 0.76 * w[base[sample]] + 0.24 * bary
    root = np.einsum("ij,ijk->ik", bary, v[triangles])
    normal = normal[sites]
    d = at(flow)[sites]
    d[rim, 1] += normal[rim, 1] * 0.28
    d = unit(d - normal * np.sum(d * normal, axis=1, keepdims=True))
    across = np.cross(normal, d)
    yaw = np.radians(15 * noise())[:, None]
    yaw[ear & ~rim] *= 0.66
    d = d * np.cos(yaw) + across * np.sin(yaw)
    angles = 27.5 + 7.5 * noise()
    angles[(noise() < -1 / 3) & (length > 17) & (~hock)] += 15
    angles[ear] = 15 + 5 * noise()[ear]
    angles[rim] = 35 + 9 * noise()[rim]
    angle = np.radians(angles)[:, None]
    axis = length[:, None] * (np.cos(angle) * d + np.sin(angle) * normal)
    bend = length[:, None] * (
        np.where(ear, 0.079, 0.14)[:, None] * normal + 0.058 * noise()[:, None] * across
    )
    span = root - center[group]
    # Release the broad base gradually. Keep the hairs together through
    # the bend, gathering to one soft point at the end of each lock.
    points = np.empty((len(group), 5, 3), "f")
    points[:, 0] = root
    for j, t in enumerate((0.25, 0.5, 0.75, 1.0), 1):
        points[:, j] = (
            root
            + (axis * t + 4 * t * (1 - t) * bend)[group]
            - 0.995
            * (t ** np.where(ear[group] & ~rim[group], 1.48, 2.35))[:, None]
            * span
        )
    short = point_counts(points) == 3
    points[short, 1::2] = (points[short, 0:4:2] + points[short, 2:5:2]) * 0.5
    tint = at(color)[sites] * (1 + 0.06 * noise()[:, None])
    tint[k == ZONES.index("saddle")] *= np.array([0.90, 0.82, 0.71], "f")
    radii = np.tile(
        np.array([0.295, 0.276, 0.25, 0.188, 0.041], "f"), (len(group), 1)
    ) * min(1.65, quality**-0.42)
    layers = (triangles, bary, zones[base[sample]], points, tint[group], radii)
    report = {}
    for i in np.unique(k[group]):
        mask = k[group] == i
        selected = np.unique(group[mask])
        arcs = np.linalg.norm(np.diff(points[mask], axis=1), axis=2).sum(1)
        report[ZONES[i]] = {
            "lift_degrees": float(angles[selected].mean()),
            "locks": len(selected),
            "fibers": int(mask.sum()),
            "mean_arc_mm": float(arcs.mean()),
            "width_mm": float(width[selected].mean()),
        }
    return layers, at(pale)[sites][group], report
