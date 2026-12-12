"""Layered groups combed over a continuous short undercoat. Distances in mm."""

import numpy as np

from surface.coat import ZONES, smooth, unit


def guides():
    # Target patch center, direction from base to tip and midpoint bend.
    for j in range(-3, 4):
        yield (
            "bib",
            (14 * j, -144, 207 + 2 * j * j),
            (-1.75 * j, -31 + abs(j), -33 + 3 * abs(j)),
            (j, -8, 5),
        )
    # A single broad chest layer connects the seven lower groups to
    # the throat. No separate column of short overlapping ends down its face.
    for j in range(-2, 3):
        yield (
            "crown",
            (18 * j, -203 + abs(j) * 7, 507 + 3 * abs(j)),
            (7 + 10 * j, -49 + abs(j) * 4, -13 + abs(j) * 9),
            (-6 + 3 * j, -8, 20 - 1.5 * abs(j)),
        )
    for j, (y, z) in enumerate(
        [(-119, 540), (-88, 525), (-58, 494), (-45, 453), (-55, 409), (-70, 369)]
    ):
        taper = min(j / 2, 1)
        yield (
            "crown",
            ((-1) ** j * 9, y, z),
            ((-1) ** j * 13, 43 - 10 * taper, 23 - 56 * taper),
            ((-1) ** j * 4, 1 + 10 * taper, 12 - 7 * taper),
        )
    for j in range(6):
        yield (
            "saddle",
            (6 * (-1) ** j, -35 + 18 * j, max(294, 319 - 6 * j)),
            (5 * (-1) ** j, 22 + 3 * (j % 2), 19 + 3 * (j % 3)),
            (0, -4, 6),
        )
    for side in (-1, 1):

        def add(area, center, tip, bend, side=side):
            return (
                area,
                *(np.asarray(x, "f") * [side, 1, 1] for x in (center, tip, bend)),
            )

        yield add("crown", (20, -180, 523), (1, -47, 26 + side * 4), (6, -8, 14))
        yield add("crown", (32, -143, 534), (27, 31, 20 + side * 5), (-4, -9, 13))
        for j in range(6):
            yield add(
                "cheek",
                (93 - 4 * j, -157 + 9 * (j % 2), 413 - 10 * j),
                (19 + 2 * (j % 3), 24 - j, -9 - 2 * j),
                (6, -7, 6),
            )
        for j in range(4):
            yield add(
                "foreleg",
                (66, -130, 225 + j * 17),
                (14 + 2 * (j % 2), -16, -17 - 2 * (j % 3)),
                (4, -4, 5),
            )
        for j in range(3):
            yield add(
                "haunch",
                (74, 220, 222 - 20 * j),
                (8, 8 + 3 * (j % 2), -10 - j),
                (2, 4, 2),
            )
        for j in range(2):
            yield add("foreleg", (59, -36, 177 + 16 * j), (7, 9, -12 + j), (1, 4, 3))


def volume(points, zone, tint):
    roots = points[:, 0]
    idx = np.flatnonzero(
        np.isin(
            zone,
            [
                ZONES.index(k)
                for k in ("crown", "flank", "saddle", "bib", "cheek", "foreleg")
            ],
        )
    )
    px, y, z = roots[idx].T
    x = abs(px)
    groups = zone[idx]
    band = lambda name: groups == ZONES.index(name)

    # Blend strength into the original short surface at each border.
    def loft(mix, direction, bend):
        m = mix > 0
        ids = idx[m]
        f = mix[m, None]
        delta = np.stack(np.broadcast_arrays(*direction, px)[:3], 1)[m]
        offset = np.stack(np.broadcast_arrays(*bend, px)[:3], 1)[m]
        for j, t in enumerate((0.25, 0.5, 0.75, 1), 1):
            goal = roots[ids] + delta * t + 4 * t * (1 - t) * offset
            points[ids, j] += f * (goal - points[ids, j])

    bib = band("bib") * smooth(-y, 88, 119) * smooth(z, 180, 210) * smooth(z, 333, 306)
    loft(bib, (-0.15 * px, -34, -25 + 0.17 * x), (0.055 * px, -7, 5))
    center = smooth(x, 48, 11) * smooth(z, 215, 241) * smooth(z, 320, 295)
    loft(bib * center, (-0.08 * px, -38, -23), (0.02 * px, -7, 5))
    throat = (
        (band("bib") | band("crown"))
        * smooth(z, 290, 324)
        * smooth(z, 354, 334)
        * smooth(-y, 88, 126)
        * smooth(-y, 150, 143)
        * smooth(x, 56, 32)
    )
    loft(throat, (0.14 * px, -12, -14), (0, -3, 1))
    tint[idx] += throat[:, None] * (np.array([1.68, 1.60, 1.45], "f") - tint[idx])
    nape = (
        (band("crown") | band("flank") | band("saddle"))
        * smooth(y, -137, -90)
        * smooth(y, 117, 60)
        * smooth(z, 265, 291)
        * smooth(x, 68, 32)
    )
    neck = smooth(z, 294, 347) * smooth(z, 520, 472)
    loft(nape, (0.13 * px, 18 + 10 * neck, 23 - 37 * neck), (0, 4 * neck, 4))
    brow = band("crown") * smooth(z, 483, 514) * smooth(-y, 80, 124) * smooth(x, 97, 65)
    loft(brow, (px * 0.14, -14, 17), (0, -4, 5))
    cheeks = (
        band("cheek")
        * smooth(x, 60, 84)
        * smooth(z, 346, 370)
        * smooth(z, 425, 400)
        * smooth(y, -214, -176)
    )
    loft(cheeks, (np.sign(px) * 14, 11, -13), (np.sign(px) * 4, -4, 3))


def tuft_pass(points, zone, tint):
    roots = points[:, 0]
    x, y, z = roots.T
    eye = (abs(x) - 40.607) ** 2 + (y + 206.4) ** 2 + (z - 435.8) ** 2
    close = (eye < 48**2) | ((abs(x) < 49) & (z > 313) & (z < 395) & (y < -150))
    protected = points[close].copy()
    volume(points, zone, tint)
    roots = points[:, 0]
    report = []
    groups = {}
    taken = np.zeros(len(zone), bool)
    for region, target, tip, bend in guides():
        if region not in groups:
            groups[region] = np.flatnonzero(zone == ZONES.index(region))
        ids = groups[region]
        if not len(ids):
            continue
        q = roots[ids]
        d = np.sum((q - target) ** 2 * [1, 1, 2.2], axis=1)
        center = q[d.argmin()]
        if np.linalg.norm(center - target) > 32:
            continue
        full = region in ("crown", "saddle", "bib", "cheek")
        width = 9.6 if full else 8.4
        if region == "crown":
            width = 14.2
        local = ids[np.sum((q - center) ** 2, axis=1) < width**2]
        if region == "cheek":
            local = local[abs(roots[local, 0]) > 59]
        local = local[~taken[local] & (local % 5 != 0)]
        if len(local) < 5:
            continue
        taken[local] = True
        span = roots[local] - center
        report.append([region, center.round(1).tolist(), len(local)])
        # Keep the lock broad through the bend. Stagger its ends by fiber.
        flick = 0.075 * np.sin(local * 4.531)[:, None] if full else 0
        for j, t in enumerate((0.25, 0.5, 0.75, 1), 1):
            pinch = 0.85 * t**3 if full else 0.95 * t**2
            if region == "crown":
                pinch = 0.995 * t**1.45
                flick = 0.015 * np.sin(local * 4.531)[:, None]
            points[local, j] = (
                roots[local]
                + t * np.asarray(tip) * (1 + t * flick)
                + 4 * t * (1 - t) * np.asarray(bend)
                - span * pinch
            )
        if region != "crown":
            tint[local] *= 1 + 0.017 * np.clip(span[:, 2:3], -8, 4)
        if region == "cheek":
            tint[local] = [1.68, 1.55, 1.31]
    tail = np.flatnonzero(zone >= ZONES.index("tail_root"))
    if len(tail):
        origin = np.array([0, 226, 254], "f")
        p = roots[tail]
        radial = unit(p - origin)
        j = np.arange(12, dtype="f")
        z = 1 - (2 * j + 1) / 12
        r = np.sqrt(1 - z * z)
        directions = np.stack([r * np.cos(j * 2.39996), r * np.sin(j * 2.39996), z], 1)
        group = np.argmax(radial @ directions.T, axis=1)
        aim = directions[group]
        guard = (tail % 5 < 2)[:, None]
        a = radial[:, 1] * 0.72 + radial[:, 2] * 0.70
        cap = smooth(
            a + 0.085 * np.sin(radial[:, 0] * 18 + radial[:, 1] * 5), 0.28, 0.46
        )[:, None]
        tint[tail] = [1.38, 0.88, 0.38] + cap * np.array([0.105, 0.66, 1.10], "f")
        # Fan a layer back into the small cleft where the stub meets the hip.
        # A radial continuation alone leaves an empty sector above the root.
        fan = smooth(radial[:, 1], 0.1, -0.4) * smooth(radial[:, 2], 0.12, 0.64)
        fan *= tail % 5 == 2
        inner = unit(radial + fan[:, None] * np.array([0, -0.93, 0.12], "f"))
        for k, t in enumerate((0.25, 0.5, 0.75, 1), 1):
            ball = p + inner * t * 47
            end = origin + aim * 65
            arc = p + radial * t * 49 + np.array([0, 4, 3], "f") * (4 * t * (1 - t))
            points[tail, k] = np.where(guard, arc + (end - arc) * (0.92 * t**3), ball)
        report.append(["pom", np.bincount(group, minlength=12).tolist(), len(tail)])
    points[close] = protected
    return report
