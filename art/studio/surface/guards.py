"""A second, seeded population of gathered fibers over the original plush."""

from itertools import product

import numpy as np

from surface.coat import ZONES, smooth, unit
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


def fluff_pom(points, radii, pom, strength):
    """Comb the existing long pom fibers outward, curling back at the ends."""
    ids = np.flatnonzero(pom)
    if not len(ids):
        return
    p = points[ids]
    origin = np.array([0, 226, 254], "f")
    direction = unit(p[:, -1] - origin)
    radial = unit(p[:, 0] - origin)
    # Keep the shorter pile between the longer locks. Fade the gathering
    # near patch boundaries to avoid faceting the round pom.
    guard = np.linalg.norm(p[:, -1] - origin, axis=1) > 58
    jitter = np.sin(ids * 5.217)[:, None]
    length = (7 if strength == 1 else 13) * (1 + 0.18 * jitter)
    length *= np.where(guard[:, None], 1.0, 0.48)
    j = np.arange(36, dtype="f")
    z = 1 - (2 * j + 1) / len(j)
    r = np.sqrt(1 - z * z)
    fan = np.stack([r * np.cos(j * 2.4), r * np.sin(j * 2.4), z], 1)
    aim = fan[(direction @ fan.T).argmax(axis=1)]
    alignment = np.sum(aim * direction, axis=1, keepdims=True)
    weight = smooth(alignment, 0.922, 0.992)
    gather = (aim - direction) * np.where(guard[:, None], 39, 20) * weight
    length += (weight - 0.5) * (4 + strength)
    sweep = np.array([0, 0.7, -0.8], "f")
    tangent = sweep - direction * (direction @ sweep)[:, None]
    for j, t in enumerate((0.25, 0.5, 0.75, 1), 1):
        points[ids, j] += length * (
            t * direction + 1.3 * t**2 * tangent + 2.4 * t * (1 - t) * radial
        ) + t**2 * gather
    radii[ids[guard]] *= [1, 1, 0.97, 0.78, 0.44]


def body_guides(center, normal, region, strength, seed):
    """Group neighboring tufts without resampling roots or changing color."""
    rng = np.random.default_rng([seed, 358])
    owner = np.arange(len(center))
    # Query on both position and normal so the coat does not bridge folds.
    sites = np.column_stack((center, 12 * normal))
    for name in ("flank", "saddle", "belly", "haunch", "foreleg"):
        ids = np.flatnonzero(region == ZONES.index(name))
        if not len(ids):
            continue
        leaders = ids[scatter(center[ids], rng, 8.8 if strength == 1 else 11.9)]
        for start in range(0, len(ids), 128):
            group = ids[start : start + 128]
            delta = sites[group, None] - sites[leaders]
            dist = np.einsum("ijk,ijk->ij", delta, delta)
            owner[group] = leaders[dist.argmin(axis=1)]
    return owner


def shag(
    points, radii, group, zones, center, normal, region, d, length,
    angles, width, strength, seed,
):
    owner = body_guides(center, normal, region, strength, seed)
    x, y, z = center.T
    front = region == ZONES.index("foreleg")
    rear = region == ZONES.index("haunch")
    body = front | rear | np.isin(
        region, [ZONES.index(n) for n in ("flank", "saddle", "belly")]
    )
    # Ease the loft near the front of the shoulder under the sweeping ear.
    shoulder = smooth(y, 15, -80) * smooth(z, 190, 262) * smooth(abs(x), 32, 67)
    elbow = front * smooth(y, -90, -55) * smooth(abs(z - 167), 51, 14)
    skirt = rear * smooth(y, 133, 186) * smooth(abs(z - 156), 82, 23)
    cuff = front * smooth(z, 100, 70)
    hock = rear * smooth(z, 147, 110)
    ridge = smooth(z, 246, 292) * smooth(normal[:, 2], 0.4, 0.8)
    loft = (1 - 0.65 * shoulder) * (1 - 0.36 * ridge)
    factor = 1 + 0.4 * strength * loft
    extension = 6 * elbow + 7 * skirt + 4 * cuff + 8 * hock
    arc = length * factor + extension
    angles[body] += (4 + 3 * strength) * loft[body]
    width[body] *= 1 + 0.5 * strength
    angle = np.radians(angles)[:, None]
    # Back-comb the flanks. Turn the fringe down over the top of each paw.
    flow = d.copy()
    flow[:, 2] -= 0.18 + 0.55 * cuff + 0.35 * skirt + 0.45 * hock
    flow[:, 1] += 0.12 + 0.25 * elbow - 0.55 * hock
    flow = unit(flow - normal * (flow * normal).sum(1, keepdims=True))
    axis = arc[:, None] * (np.cos(angle) * flow + np.sin(angle) * normal)
    bend = arc[:, None] * (0.17 * normal + np.array([0, 0, 0.055], "f"))
    # Round the hanging edge of the thigh instead of extending the ridge
    # horizontally above the heel. Preserve the gap behind the knee.
    edge = rear * smooth(y, 158, 211)
    axis[:, 1] -= edge * np.maximum(axis[:, 1] - 18, 0)
    axis[:, 2] -= edge * (8 + 0.52 * np.maximum(axis[:, 2], -12))
    # The cream paw and lower hock have no guards. Drape the existing
    # gold locks from above the joint down over the short ankle fur.
    wrap = rear * smooth(z, 146, 110) * smooth(y, 132, 170)
    end = np.stack(
        [
            7 * np.sign(x) + 16 * normal[:, 0],
            -20 + 10 * normal[:, 1],
            -36 - 4 * strength + 4 * np.sin(0.31 * y),
        ],
        1,
    )
    axis += wrap[:, None] * (end - axis)
    bend += wrap[:, None] * (normal * [6, 7, 2] - bend)
    axis[:, 1] *= 1 - 0.44 * cuff
    axis[:, 2] -= cuff * 2
    idx = np.flatnonzero(body[group] & (zones <= ZONES.index("foreleg")))
    guide = owner[group[idx]]
    root = points[idx, 0]
    span = root - center[guide]
    # Leave a broad midsection and a soft, irregular taper. One clump
    # draws on several original locks, each with its original root tint.
    jitter = (idx * 0.61803398875 % 1 - 0.5)[:, None]
    trim = 1 - 0.48 * np.maximum.reduce([edge, cuff, 0.45 * rear])
    spread = 1 + 0.30 * trim[guide, None] * (2 * jitter) ** 3
    # The planted forelegs fold against the armpits in guard. Keep the
    # second layer inside the original nap in that pocket.
    axilla = (
        (zones[idx] <= ZONES.index("belly"))
        * smooth(abs(root[:, 0]), 56, 42)
        * smooth(root[:, 1], -12, -30)
        * smooth(root[:, 2], 206, 186)
    )
    for j, t in enumerate((0.25, 0.5, 0.75, 1.0), 1):
        offset = (
            axis[guide] * t * spread
            + bend[guide] * 4 * t * (1 - t)
            - span * ((0.84 - 0.18 * wrap[guide, None]) * t**1.8)
        )
        points[idx, j] = root + offset * (1 - 0.91 * axilla[:, None])
    radii[idx] *= [1, 0.97, 0.89, 0.69, 0.58]
    return owner[group]


def coat(v, n, ids, w, zones, color, flow, pale, seed, quality, *, body_shag=0):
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
    tint = at(color)[sites] * (1 + 0.06 * noise()[:, None])
    tint[k == ZONES.index("saddle")] *= np.array([0.90, 0.82, 0.71], "f")
    radii = np.tile(
        np.array([0.295, 0.276, 0.25, 0.188, 0.041], "f"), (len(group), 1)
    ) * min(1.65, quality**-0.42)
    locks = group
    if body_shag:
        locks = shag(
            points, radii, group, zones[base[sample]], center, normal, k, d, length,
            angles, width, body_shag, seed,
        )
    short = point_counts(points) == 3
    points[short, 1::2] = (points[short, 0:4:2] + points[short, 2:5:2]) * 0.5
    layers = (triangles, bary, zones[base[sample]], points, tint[group], radii)
    report = {}
    for i in np.unique(k[group]):
        mask = k[group] == i
        selected = np.unique(locks[mask])
        arcs = np.linalg.norm(np.diff(points[mask], axis=1), axis=2).sum(1)
        report[ZONES[i]] = {
            "lift_degrees": float(angles[selected].mean()),
            "locks": len(selected),
            "fibers": int(mask.sum()),
            "mean_arc_mm": float(arcs.mean()),
            "width_mm": float(width[selected].mean()),
        }
    return layers, at(pale)[sites][group], report
