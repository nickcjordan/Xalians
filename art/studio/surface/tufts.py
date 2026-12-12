"""Broad, split-ended locks combed on the retained V39 follicles (mm)."""

import numpy as np

from surface.coat import ZONES, smooth, unit
from surface.fringe import ruff_guides

K2_TRIM = "k2-trim"
# Rejected: the side haunch lacks separate tips, and the exposed flank
# looks stained in faint and yawn. Retain for the shoulder treatment.
K3_BODY = "k3-body"
PRESETS = (K2_TRIM, K3_BODY)


def dot(a, b):
    return np.einsum("ij,ij->i", a, b)


def facial_guides(region, p):
    """Keep a few locks around the horn and along each jaw instead of
    combing the entire brow into the space above the eyes.
    """
    guides = [row[1:] for row in ruff_guides() if row[0] == region]
    anchors, radius, tip, bow = (np.asarray(a, "f") for a in zip(*guides))
    if region == "cheek":
        tip[:, 1] *= 0.65
        tip[:, 2] -= [7, 9, 10] * 2
        bow[:, 0] *= 1.4
    else:
        # Lead the forelock around the pearl. Give the center and two
        # flanking locks different clearances over the high ivory arch.
        tip[:, 1] *= 0.94
        radius *= 0.78
        tip[7] = [11, 37, 17]
        tip[3] = [-11, 20, 39]
        tip[4] = [13, -40, -5]
        tip[5] = [-8, -39, 20]
        tip[8] = [-12, -43, -16]
        bow *= 0.85
    dist = np.linalg.norm(p[:, None] - anchors, axis=2) / radius
    active = (dist.min(0) < 1.0)
    dist = dist[:, active]
    if not active.any():
        return None
    return dist.argmin(0), dist.argmin(1), dist.min(1), tip[active], bow[active]


def drape(region, root, pts):
    """Follow the lower limb, with a short soft break above the toes."""
    x, y, z = root.T
    fore = region == "foreleg"
    cuff = smooth(z, 110, 58) if fore else smooth(z, 158, 105)
    back = smooth(y, -93, -51) if fore else smooth(y, 158, 214)
    # Keep the short area under the arm. Let the back and ankle feather out.
    reach = 1 + 0.15 * back - 0.18 * cuff
    if fore:
        reach *= 1 + 0.29 * smooth(z, 159, 240)
        reach *= 1 - 0.65 * smooth(abs(x), 43, 23) * smooth(z, 113, 175)
    delta = pts - root[:, None]
    t = np.array([0.25, 0.5, 0.75, 1.0], "f")
    delta[:, :, 2] -= np.maximum(delta[:, :, 2] + 19 * t, 0) * 0.75
    delta[:, :, 1] += 4 * back[:, None] * t
    if not fore:
        delta[:, :, 1] -= 9 * cuff[:, None] * t**2
    shaped = root[:, None] + reach[:, None, None] * delta
    floor = 41 if fore else 74
    # Ease out the lowest fringe rather than cutting a level line.
    length = np.maximum(root[:, 2] - shaped[:, -1, 2], 1)
    clearance = (root[:, 2] - floor + 3 * np.sin(y * 0.14)) / length
    fraction = np.clip(clearance, 0.22, 1)
    return root[:, None] + (shaped - root[:, None]) * fraction[:, None, None]


def patches(p, n, width, rng):
    """Random guide origins. Only the area estimate uses a lattice."""
    area = len(np.unique(np.floor(p / 6).astype("i"), axis=0)) * 25
    count = min(len(p), max(1, round(area / width**2)))
    sites = rng.choice(len(p), count, replace=False)
    spans = rng.uniform(0.50, 1.33, count).astype("f") * width
    coords = np.column_stack((p, n * width * 0.38))
    owner = np.empty(len(p), "i")
    falloff = np.empty(len(p), "f")
    for i in range(0, len(p), 768):
        block = slice(i, i + 768)
        d = coords[block, None] - coords[sites]
        score = np.einsum("ijk,ijk->ij", d, d) / spans**2
        owner[block] = score.argmin(1)
        falloff[block] = smooth(score.min(1), 0.045, 1.08)
    return sites, owner, spans, falloff


def gather_weight(t):
    return smooth(t, 0.60, 1.0)


def shape(region, p, n, flow, long, width, length, rng, facial):
    """Follow the local nap through the shaft. Turn only exposed ends."""
    x, y, z = p.T
    if facial is None:
        layout = flow * 52 if region == "tail" else p
        sites, g, spans, edge = patches(layout, n, width, rng)
    else:
        sites, g, distance, tip, bow = facial
        spans = np.full(len(sites), width, "f")
        edge = smooth(distance, 0.3, 1.15)
    size = len(sites)

    def vary():
        return rng.uniform(-1, 1, size).astype("f")

    bend = np.zeros_like(p)
    rim = np.ones(len(p), "f")
    if region == "body":
        # Break the silhouette more than the middle of the broad thigh.
        rim = 1 - smooth(abs(n[:, 0]), 0.59, 1.0)
        rim = np.maximum(rim, smooth(y, 166, 218))
        flow[:, 2] -= 0.45
        flow[:, 1] += 0.13
        d = unit(flow - dot(flow, n)[:, None] * n)
        hip = smooth(y, 55, 145)
        d[:, 2] -= hip * (0.21 + 0.22 * n[:, 2])
        d[:, 1] -= hip * 0.12
        d = unit(d)
    elif region == "bib":
        d = unit(np.stack((x * 0.005, x * 0 - 0.14, x * 0 - 1), 1))
        n = unit(0.42 * n + np.array([0, -0.78, 0.15], "f"))
    elif facial is not None:
        d = unit(tip[g])
        bend = bow[g] * (0.81 if region == "crown" else 0.67)
    elif region == "tail":
        d = flow
    else:
        d = unit(np.stack((0.11 * n[:, 0], 0.17 + 0.09 * n[:, 1], x * 0 - 1), 1))
        rim = smooth(n[:, 1], -0.05, 0.78)

    cross = unit(np.cross(n, d))
    if region == "tail":
        cross = unit(np.cross(d, np.array([0, -0.45, 1], "f")))
    up = np.cross(d, cross)
    # Each wisp has its own three-dimensional end and minor strays.
    width_dir = dot(p - p[sites[g]], cross)
    counts = rng.integers(2, 5, size)[g]
    noise = rng.normal(0, 1, p.shape).astype("f")
    fraction = np.clip(0.5 + width_dir / spans[g] + noise[:, 0] * 0.08, 0, 0.999)
    k = (fraction * counts).astype("i")
    wisp = ((k + 0.5) / counts - 0.5).astype("f")
    offsets = rng.uniform(-1, 1, (size, 4, 3)).astype("f")[g, k]
    loose = rng.random(len(p)) < (0.055 + 0.11 * edge)
    reach = np.where(long, 1, 0.68 if region == "bib" else 0.57).astype("f")
    variation = (0.055 * noise[:, 0]).clip(-0.18, 0.18)
    arc = length * reach * (1 + variation)
    tilt = {"body": 0.27, "bib": 0.23, "foreleg": 0.21, "hindleg": 0.22}.get(region, 0)
    core = 1 - edge
    # Blend changes in lift and yaw into the surrounding nap. Filler
    # stays independent of guide locations through its full length.
    weight = long * core * (0.35 + 0.65 * rim)
    yaw = 0.39 * vary()[g] * weight
    lift = tilt + 0.33 * vary()[g] * weight
    if facial is not None or region == "tail":
        lift *= 0.22
        yaw *= 0.45
    if region in ("body", "foreleg", "hindleg"):
        # Only a shallow change in the lay on the viewer-facing plane.
        lift = tilt + (lift - tilt) * (0.21 + 0.62 * rim)
        yaw *= 0.55 + rim * 0.45
    if region == "body":
        lift += (0.26 * core - 0.09) * (0.24 + 0.76 * rim) * long
    if region in ("foreleg", "hindleg"):
        lift += (0.15 * core - 0.06) * long * rim
    direction = unit(d + up * lift[:, None] + cross * yaw[:, None])
    travel = arc * (1 + weight * (0.26 * vary()[g] + 0.08))
    if facial is not None:
        travel *= 1 - 0.28 * edge
    elif region != "tail":
        travel *= 1 - 0.18 * edge * long
    if region == "tail":
        travel = np.minimum(travel, 52)
    free = direction * travel[:, None] + noise * (0.044 * arc[:, None])
    bend += up * (arc * (tilt * 0.33 + 0.04 * noise[:, 2]))[:, None]
    bend += cross * (arc * (0.04 * noise[:, 1]))[:, None]
    center = sites[g]
    # Continue the guide's direction at a long fiber's height, even
    # when the chosen site happens to be a short filler follicle.
    guide = p[center] + direction[center] * (
        length * (1 + 0.23 * vary()[g] + 0.09 * offsets[:, 2])
    )[:, None]
    guide += spans[g, None] * (
        cross * (0.37 * wisp + 0.07 * offsets[:, 0])[:, None]
        + up * (0.12 * offsets[:, 1])[:, None]
    )
    pull = (0.29 + 0.68 * rim) * (1 - edge * 0.53) * long * ~loose
    if region in ("body", "foreleg", "hindleg", "bib"):
        # Turn groups of tips outward at the silhouette. Keep depth
        # variation across the shaft modest on broad surfaces.
        sweep = (0.32 + 0.68 * rim) * vary()[g]
        amplitude = (0.23 + 0.21 * sweep) * rim
        if region == "bib":
            amplitude *= 0.63
        guide += (up * amplitude[:, None] + cross * (0.17 * sweep[:, None])) * length
    if region == "crown":
        guide = p[center] + d * (44 + offsets[:, 2, None] * 5)
        guide += cross * (5 * wisp)[:, None] + up * offsets[:, 1, None]
        pull = 0.98 * (1 - 0.15 * edge) * long * ~loose
    if region == "cheek":
        pull = 0.91 * (1 - 0.4 * edge) * long * ~loose
        guide[:, 0] += np.sign(x) * 6
    if region == "tail":
        guide = p[center] + d[center] * (52 + 5 * offsets[:, 2, None])
        guide += cross * (9 * wisp)[:, None] + up * (2 * offsets[:, 1, None])
        pull = (0.92 - 0.51 * edge) * long * ~loose
    delta = guide - (p + free)
    pull *= np.minimum(1, (length * 0.61) / np.maximum(1, np.linalg.norm(delta, axis=1)))
    pts = np.empty((len(p), 4, 3), "f")
    for j, t in enumerate((0.25, 0.5, 0.75, 1.0)):
        pts[:, j] = (p + free * t + 4 * t * (1 - t) * bend
                     + delta * (pull * gather_weight(t))[:, None])
    if region == "body":
        shoulder = smooth(y, 28, -64) * smooth(z, 178, 239) * smooth(abs(x), 32, 69)
        axilla = smooth(abs(x), 56, 42) * smooth(y, -12, -30) * smooth(z, 206, 186)
        ear = smooth(abs(y - 70), 51, 19) * smooth(abs(z - 205), 55, 18)
        ear *= smooth(abs(x), 65, 90)
        scale = 1 - np.maximum.reduce((0.56 * shoulder, 0.88 * axilla, 0.55 * ear))
        pts = p[:, None] + scale[:, None, None] * (pts - p[:, None])
        low = smooth(z, 205, 135) * smooth(y, 52, 135)
        pts = p[:, None] + (pts - p[:, None]) * (1 - low[:, None, None] * 0.39)
        pts[:, :, 1] -= low[:, None] * 6 * np.array([0.0625, 0.25, 0.5625, 1])
        # The ear tips sweep back to the top of the rump in a yawn.
        contact = smooth(y, 137, 174) * smooth(z, 213, 245) * smooth(abs(x), 100, 63)
        pts = p[:, None] + (pts - p[:, None]) * (1 - 0.65 * contact[:, None, None])
    if region == "bib":
        pts[:, :, 1] -= smooth(z, 218, 302)[:, None] * 9 * np.array([0.25, 0.5, 0.75, 1])
        trim = smooth(z, 232, 181) * smooth(abs(x), 6, 39)
        pts += (p[:, None] - pts) * (0.31 * trim[:, None, None])
        pts[:, :, 1] += np.maximum(-pts[:, :, 1] - 179, 0) * 0.78
    if region in ("foreleg", "hindleg"):
        pts = drape(region, p, pts)
        if region == "foreleg":
            elbow = smooth(y, -94, -53) * smooth(abs(z - 166), 84, 28)
            pts[:, :, 1] += (7 * elbow * core)[:, None] * np.array([0.0625, 0.25, 0.5625, 1])
        if region == "hindleg":
            bend_in = smooth(y, 150, 217) * smooth(z, 72, 120)
            pts[:, :, 2] -= (bend_in * 8)[:, None] * np.array([0.25, 0.5, 0.75, 1])
            pts[:, :, 1] -= bend_in[:, None] * 11 * np.array([0.0625, 0.25, 0.5625, 1])
    if region == "tail":
        pts[:, :, 2] -= 11 * np.array([0.0625, 0.25, 0.5625, 1])
    return pts, spans, edge


def contour(region, p, pts, long, rng):
    """Place a few longer, split tips over exposed turns of the coat."""
    # Centers, reach from the center, and radius of the source patch in mm.
    accents = {
        "body": [
            ((6, 49, 294), (14, 42, 31), 17),
            ((16, 87, 293), (7, 46, 30), 20),
            ((7, 128, 303), (12, 38, 22), 14),
            ((88, 173, 241), (28, 23, -24), 18),
            ((79, 209, 209), (22, 33, -29), 16),
            ((54, 224, 189), (6, 26, -39), 14),
            ((93, 193, 180), (24, 19, -33), 19),
        ],
        "foreleg": [
            ((72, -117, 271), (26, -9, -34), 19),
            ((69, -130, 242), (17, -16, -37), 16),
            ((79, -103, 233), (30, -4, -41), 18),
            ((77, -68, 251), (25, 15, -31), 15),
            ((66, -52, 201), (24, 27, -33), 18),
            ((72, -74, 170), (19, 14, -29), 13),
        ],
        "bib": [
            ((45, -141, 257), (24, -28, -37), 19),
            ((33, -142, 229), (15, -37, -48), 17),
            ((12, -140, 213), (9, -26, -52), 17),
        ],
    }
    if region not in accents:
        return
    # Each side bends a little differently. Keep a continuous shaft
    # and taper the excess reach toward the edges of each patch.
    for side in (-1, 1):
        mirror = np.array([side, 1, 1], "f")
        ids = np.flatnonzero(long & (side * p[:, 0] > 0))
        for origin, offset, radius in accents[region]:
            center = origin * mirror
            distance = np.linalg.norm(p[ids] - center, axis=1) / radius
            local = (distance < 1) & (rng.random(len(ids)) > 0.09)
            idx = ids[local]
            d = distance[local]
            target = center + offset * mirror + rng.uniform(-3, 3, 3)
            ends = target + rng.uniform(-4, 4, (3, 3))
            strand = rng.integers(0, 3, len(idx))
            end = ends[strand] + rng.normal(0, 1.1, (len(idx), 3))
            push = (end - pts[idx, -1]) * smooth(d, 1, 0.25)[:, None]
            pts[idx, 2] += push * gather_weight(0.75)
            pts[idx, 3] += push



def gold_layer(region, p, n, flow, long, guards, width, length, rng):
    """Comb an even pile with loose hair and small bundles within each tip."""
    x, y, z = p.T
    front = region == "foreleg"
    if front:
        axis = unit(np.stack((n[:, 0] * 0.12, n[:, 1] * 0.23 + 0.24, -np.ones_like(x)), 1))
        rim = smooth(abs(n[:, 1]), 0.30, 0.9)
    else:
        flow[:, 1] += 0.13
        flow[:, 2] -= 0.3
        axis = unit(flow - n * dot(n, flow)[:, None])
        turn = smooth(y, 84, 193)
        axis[:, 2] -= turn * (0.24 + 0.26 * n[:, 2])
        axis[:, 1] -= turn * 0.18
        axis = unit(axis)
        rim = np.maximum(smooth(abs(n[:, 0]), 1, 0.45), smooth(y, 174, 222))
    side = unit(np.cross(n, axis))
    up = unit(np.cross(axis, side))
    if front:
        width = 29
    sites, g, spans, edge = patches(p, n, width * 0.79, rng)
    spans /= 0.79
    # A patch of original guards already shares one pigment. Give it
    # a common sweep but keep its component strands distinct.
    _, group = np.unique(guards, return_inverse=True)
    group = group.ravel()
    bundles = rng.uniform(-1, 1, (group.max() + 1, 5)).astype("f")[group]
    fuzz = rng.normal(0, 1, (len(p), 3)).astype("f")
    guides = rng.uniform(-1, 1, (len(sites), 4)).astype("f")[g]
    split = rng.integers(2, 5, len(sites))[g]
    delta = p - p[sites[g]]
    offset = dot(delta, side)
    along = dot(delta, axis)
    section = np.clip(0.5 + offset / spans[g] + 0.06 * fuzz[:, 1], 0, 0.999)
    k = (section * split).astype("i")
    wisps = rng.uniform(-1, 1, (len(sites), 4, 2)).astype("f")[g, k]
    loose = (~long) | (rng.random(len(p)) < 0.36)
    mean = np.stack([np.bincount(group, a) / np.bincount(group) for a in p.T], 1)
    tuft = mean[group].astype("f") - p
    # Restrict the small-scale pull to the width of one guard patch.
    tuft *= np.minimum(1, 4.5 / np.maximum(1, np.linalg.norm(tuft, axis=1)))[:, None]
    # Length and value vary over narrow bundles only. No plate of
    # neighboring roots shares a random tilt or a pigment multiplier.
    arc = length * (1 + 0.125 * bundles[:, 0] + 0.041 * fuzz[:, 0])
    arc *= np.where(long, 1, 0.52)
    rise = 0.31 + 0.105 * bundles[:, 1] + 0.028 * fuzz[:, 1]
    sway = 0.086 * bundles[:, 2] + 0.026 * fuzz[:, 2]
    sweep = unit(axis + side * sway[:, None] + up * rise[:, None])
    bend = up * (arc * (0.105 + 0.035 * bundles[:, 4]))[:, None]
    # Let a soft point sit on the previous layer with a small shadow.
    # Pull across the nap more than along it to keep the edges open.
    converge = (1 - 0.87 * edge) * (0.87 + 0.13 * rim) * ~loose
    fan = ((k + 0.5) / split - 0.5).astype("f")
    across = spans[g] * (0.31 * fan + 0.09 * wisps[:, 0] + 0.23 * guides[:, 1])
    lift = length * (0.21 + 0.085 * rim + 0.086 * guides[:, 2] + 0.046 * wisps[:, 1])
    aim = length * (0.12 + 0.11 * wisps[:, 0] + 0.12 * guides[:, 0])
    pull = (side * (across - offset)[:, None] + axis * (aim - 0.70 * along)[:, None]
            + up * lift[:, None]) * converge[:, None]
    # Shape the ends into a point where a form turns. Spread the
    # secondary ends and keep the far edges in the plane of the pile.
    pull += 0.98 * tuft * (~loose)[:, None]
    main = (1 - edge) * ~loose
    narrow = (0.64 + 0.15 * rim + 0.13 * guides[:, 3]) * main
    if front:
        narrow *= 0.63
        sway = 0.13 * guides[:, 1] * main + 0.06 * bundles[:, 0]
        pull += side * (sway * arc)[:, None]
    lift = (0.29 + 0.09 * rim + guides[:, 2] * 0.057) * length
    peak = (p[sites[g]] + up * (lift + 0.28 * length)[:, None]
            + axis * (length * (1.02 + 0.13 * guides[:, 0] + 0.072 * wisps[:, 0]))[:, None]
            + side * across[:, None])
    correction = peak - (p + sweep * arc[:, None] + pull)
    pull += correction * narrow[:, None]
    pull -= up * ((1 - main) * rim * arc * 0.06)[:, None]
    pull += length * (0.093 * bundles[:, 1, None] * up
                      + 0.074 * bundles[:, 0, None] * side) * long[:, None]
    # Leave fine fibers below the grouped tips instead of a halo.
    pull -= up * (arc * loose * 0.08)[:, None]
    if not front:
        # Sweep the high ends back along the saddle.
        crest = smooth(n[:, 2], 0.42, 0.9)
        pull[:, 2] -= crest * (6 - 6.5 * bundles[:, 2])
        pull[:, 1] += crest * 7
    pts = np.empty((len(p), 4, 3), "f")
    for j, t in enumerate((0.25, 0.5, 0.75, 1.0)):
        pts[:, j] = (p + sweep * (arc * t)[:, None] + bend * (4 * t * (1 - t))
                     + pull * smooth(t, 2 / 3, 1))
    if front:
        pts = drape(region, p, pts)
        # Gold from the upper arm hangs behind the continuous bib.
        pts[:, :, 1] += np.maximum(-pts[:, :, 1] - 149, 0) * 0.96
        # Turn the front of the fringe down rather than splaying
        # sideways along the joint.
        sidewall = smooth(y, -90, -37) * smooth(z, 180, 210)
        pts[:, :, 1] += 4 * sidewall[:, None] * np.array([0.0625, 0.25, 0.5625, 1])
    else:
        # Ease into the ear's sweep, underarm and ankle.
        shoulder = smooth(y, 28, -64) * smooth(z, 178, 239) * smooth(abs(x), 32, 69)
        axilla = smooth(abs(x), 56, 42) * smooth(y, -12, -30) * smooth(z, 206, 186)
        ear = smooth(abs(y - 70), 51, 19) * smooth(abs(z - 205), 55, 18)
        ear *= smooth(abs(x), 65, 90)
        low = smooth(z, 205, 135) * smooth(y, 52, 135)
        pom = smooth(y, 114, 174) * smooth(z, 204, 245) * smooth(abs(x), 106, 63)
        cut = np.maximum.reduce((0.56 * shoulder, 0.88 * axilla, 0.55 * ear, 0.39 * low, 0.71 * pom))
        pts = p[:, None] + (pts - p[:, None]) * (1 - cut[:, None, None])
    # Vary the step along a few neighboring hairs together, so each
    # point retains internal lines at sprite resolution.
    streak = np.tanh(2.3 * bundles[:, 3])
    gain = np.where(long, 0.53 + 0.53 * streak + 0.22 * converge, 0.15)
    return pts, gain, spans, loose


def gather(points, radii, zones, normals, flow, guard, seed, presets=(),
           tip_gain=None, cream=None, bundle_size=32):
    """Apply independent trim and body presets without replacing the roots.

    Each region owns its RNG stream. Build the entire leg's guides before
    selecting the upper arm or fringe so the two presets compose exactly.
    """
    depth = np.zeros(len(zones), "f")
    report = {}
    if not presets:
        return depth, report
    if isinstance(presets, str):
        presets = (presets,)
    if not set(presets).issubset(PRESETS):
        raise ValueError(f"Unknown tuft preset in {presets}")
    trim = K2_TRIM in presets
    body_trial = K3_BODY in presets
    if cream is None:
        cream = np.zeros(len(zones), "f")
    if tip_gain is None:
        tip_gain = np.zeros_like(depth)
    first_guard = len(guard) - int(guard.sum())
    root = points[:, 0]
    x, y, z = root.T

    def zone(name):
        return zones == ZONES.index(name)

    body = (zones <= ZONES.index("rump_patch")) | (zone("haunch") & (z >= 148))
    near_eye = (abs(x) - 40.607) ** 2 + (y + 206.4) ** 2 + (z - 435.8) ** 2
    close = (near_eye < 48**2) | ((abs(x) < 49) & (z > 313) & (z < 395) & (y < -150))
    groups = [
        ("body", body & (z < 328), 30, 46, 0.08),
        ("bib", zone("bib") & (z < 321) & (z > 175), 32, 50, 0.31),
        ("cheek", zone("cheek") & (abs(x) > 57) & (y > -193) & (y < -118)
         & (near_eye > 49**2) & (z > 348) & (z < 419), 28, 35, 0.28),
        ("crown", zone("crown") & (abs(x) < 58) & (y < -110) & (z > 487), 14, 39, 0.16),
        ("foreleg", zone("foreleg"), 22, 28, 0.10),
        ("hindleg", zone("haunch") & (z < 148), 22, 28, 0.10),
        ("tail", zone("tail_root") | zone("tail_tip"), 31, 48, 0.79),
    ]
    for number, (name, mask, width, length, share) in enumerate(groups):
        if name != "foreleg" and not (body_trial if name == "body" else trim):
            continue
        rng = np.random.default_rng([seed, 951, number])
        ids = np.flatnonzero(mask & ~close)
        if not len(ids):
            continue
        facial = None
        if name in ("crown", "cheek"):
            mapping = facial_guides(name, root[ids])
            if mapping is None:
                continue
            active = mapping[2] < 1.04
            pile = ids[~active]
            base = root[pile, None]
            offsets = points[pile, 1:] - base
            size = np.linalg.norm(offsets, axis=2).max(axis=1)
            points[pile, 1:] = base + offsets * np.minimum(1, 13 / np.maximum(size, 1))[:, None, None]
            ids = ids[active]
            facial = facial_guides(name, root[ids])
        long = guard[ids] | (rng.random(len(ids)) < share)
        nap = flow[ids]
        if name == "tail":
            nap = unit(points[ids, -1] - np.array([0, 226, 254], "f"))
        pts, spans, edge = shape(
            name, root[ids], normals[ids], nap, long, width, length, rng, facial
        )
        contour(name, root[ids], pts, long, rng)
        if name == "bib":
            # Ease the low fringe back over the forelegs at the wrist.
            t = np.array([0.25, 0.5, 0.75, 1.0], "f")
            tuck = smooth(pts[:, :, 2], 243, 185) * smooth(-pts[:, :, 1], 135, 162)
            pts[:, :, 1] += 13 * t * tuck
            pts[:, :, 2] += 5 * t * tuck
        if name == "foreleg" and not (trim and body_trial):
            upper = (z[ids] > 161) & ((y[ids] < -61) | (z[ids] > 200))
            keep = upper if body_trial else ~upper
            if not keep.any():
                continue
            ids, pts, long, edge = ids[keep], pts[keep], long[keep], edge[keep]
        points[ids, 1:] = pts
        radii[ids] = [0.185, 0.165, 0.135, 0.09, 0.018]
        factor = {"crown": 0.86, "tail": 2.12}.get(name, 1)
        radii[ids[long]] = np.array([0.32, 0.29, 0.24, 0.16, 0.034], "f") * factor
        depth[ids] = np.where(long, 0.18 + 0.21 * edge, 0.69)
        if name in ("bib", "cheek", "crown", "tail"):
            depth[ids] *= 0.54
        if body_trial and name in ("body", "foreleg"):
            use = ((zones[ids] == ZONES.index("haunch")) | (cream[ids] < 0.22))
            use &= ~np.isin(zones[ids], [ZONES.index("belly"), ZONES.index("rump_patch")])
            if name == "foreleg":
                use &= (z[ids] > 161) & ((y[ids] < -61) | (z[ids] > 200))
            select = ids[use]
            if len(select):
                bundles = np.where(guard[select], (select - first_guard) // bundle_size,
                                   -1 - select)
                gold, gain, spans, loose = gold_layer(
                    name, root[select], normals[select], flow[select], long[use],
                    bundles, width, length, rng,
                )
                if name == "foreleg":
                    blend = smooth(z[select], 162, 195)
                    gold = points[select, 1:] + (gold - points[select, 1:]) * blend[:, None, None]
                points[select, 1:] = gold
                tip_gain[select] = gain
                collar = smooth(z[select], 241, 287) if name == "foreleg" else smooth(z[select], 265, 294)
                # Dense folds under the arm and pom already have their own
                # shade. Keep the dark interval short where they overlap.
                if name == "foreleg":
                    fold = smooth(y[select], -86, -41) + smooth(y[select], -104, -136)
                    collar = np.maximum(collar, 0.87 * fold)
                else:
                    thigh = smooth(y[select], 87, 146)
                    fold = smooth(z[select], 194, 149) + smooth(z[select], 199, 238)
                    collar = np.maximum(collar, 0.42 * thigh * fold)
                    # The short coat under the ear exposes the bases on
                    # both sides of the hip crease when the ear swings up.
                    # Let the fold shade itself, as on the longer foreleg.
                    hip = smooth(y[select], -44, 20) * smooth(y[select], 166, 108)
                    hip *= smooth(z[select], 286, 244) * smooth(abs(x[select]), 23, 55)
                    collar = np.maximum(collar, 1.13 * hip)
                pigment = np.where(long[use], 1.61 - 1.44 * gain, 0.78)
                depth[select] = np.maximum(0.025, pigment) * (1 - 0.79 * collar)
                radii[select[long[use]]] = [0.39, 0.35, 0.31, 0.25, 0.085]
                report[name + "_gold"] = dict(
                    count=len(select), loose=int((loose & long[use]).sum()),
                    gathered=int((~loose).sum()), guides=len(spans)
                )
        arcs = np.linalg.norm(np.diff(points[ids[long]], axis=1), axis=2).sum(1)
        report[name] = dict(
            locks=len(spans), fibers=int(long.sum()), filler=int((~long).sum()),
            width_mm=float(spans.mean()), target_mm=length,
            mean_arc_mm=float(arcs.mean()) if len(arcs) else 0,
        )
    return depth, report
