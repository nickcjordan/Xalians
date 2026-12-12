"""Standing double coat on the sampled V39 roots. All distances are mm."""

import numpy as np

from surface.coat import ZONES, smooth, unit
from surface.tufts import dot, patches


def checks_fold(pose, region):
    """Additional mouth samples only need the oral test. Check new poses in full."""
    return region == "oral" or pose not in {
        "emote.yawn@12", "emote.yawn@16", "emote.yawn@44", "emote.yawn@45",
        "emote.happy@4", "emote.happy@36", "emote.cheer@30",
    }


def truncate(curves, end):
    """Keep the prefix of each five-sample polyline, measured in segments."""
    t = end[:, None] * np.linspace(0, 1, 5, dtype="f")
    j = np.minimum(t.astype("i"), 3)
    row = np.arange(len(curves))[:, None]
    start = curves[row, j]
    return start + (curves[row, j + 1] - start) * (t - j).astype("f")[:, :, None]


def density_mask(zones, counts, first_guard, seed):
    """Thin only long gold body and crown fibers after the guides are complete."""
    body = (zones <= ZONES.index("foreleg")) | (zones == ZONES.index("crown"))
    rate = np.where(np.arange(len(zones)) >= first_guard, .16, .54)
    draw = np.random.default_rng(seed).random(len(zones))
    long = np.flatnonzero(body & (counts == 5))
    # The sampled full-quality pilot retained 2,019,600 of the V39
    # roots. Keep the budget stable as new tips cross the packing cutoff.
    remove = min(len(long), round(len(zones) * (208514 / 2228114)))
    keep = np.ones(len(zones), bool)
    if remove:
        keep[long[np.argpartition(draw[long] / rate[long], remove - 1)[:remove]]] = False
    return keep


def underside(p, n, zones, cream):
    """Keep the front pad, smile, mask, stocking, toes and sole undisturbed."""
    x, y, z = p.T
    # V39's lowest lip vertex is at 345.35 mm. Leave more than 8 mm
    # vertically and omit normals facing more forward than down.
    chin = (zones == ZONES.index("muzzle")) & (n[:, 2] < -.50) & (n[:, 2] < n[:, 1])
    chin &= (abs(x) < 46) & (y > -252) & (y < -165) & (z < 337) & (z > 311)
    foot = (zones == ZONES.index("hind_foot")) & (cream < .5) & (z > 22)
    foot &= (y + .76*z > 154) & (y > 100)
    return chin, foot


def extend_edges(points, radii, tint, normals, zones, cream, seed):
    """Turn the short chin into the throat and blend the hock over the stocking."""
    chin, foot = underside(points[:, 0], normals, zones, cream)
    rng = np.random.default_rng([seed, 8103])
    t = np.array([.25, .50, .75, 1], "f")
    for select in (chin, foot):
        p = points[select, 0]
        x, y, z = p.T
        n = normals[select]
        noise = rng.uniform(-1, 1, (len(p), 3)).astype("f")
        if select is chin:
            # Carry the rounded chin toward the throat. Long normal
            # extrusions here produce an abrupt downward point in profile.
            h = 4.4 + .2 * smooth(y, -250, -210)
            flow = np.column_stack((.12*np.sign(x), y*0 + 1.2, z*0 - .04))
            n = n * .29
            tint[select] *= [1.01, 1.13, 1.24]
        else:
            h = 8 + 10 * smooth(y + .76*z, 162, 199)
            h *= 1 + .21 * np.cos(.31*x + .24*y + .08*z)
            h *= smooth(z, 20, 37)
            flow = np.column_stack((.13*np.sign(x), y*0 - .83, z*0 - .60))
            inside = smooth(-np.sign(x)*n[:, 0], .05, .69)
            peaks = smooth(np.sin(.32*y + .25*abs(x)), -.5, .89)
            flow[:, 2] -= inside * peaks * .54
            # Keep the stocking pigment on its own roots. Let the gold
            # taper across its border by the reach of the last few tips.
            tint[select] *= [1.01, .90, .79]
        h *= 1 + .11 * noise[:, 0] + .10 * np.cos(.52*x + .17*z)
        flow += .09 * noise
        path = n[:, None] * (t + .35*t*(1-t))[None, :, None]
        path += flow[:, None] * (.32*t + .51*t*t)[None, :, None]
        if select is chin:
            length = np.linalg.norm(np.diff(path, axis=1, prepend=np.zeros_like(path[:, :1])), axis=2).sum(1)
            h = np.minimum(h, 5.95 / np.maximum(.001, length))
        points[select, 1:] = p[:, None] + h[:, None, None] * path
        radii[select] = np.array([.245, .222, .172, .115, .024], "f")
    return chin, foot


def eligible(zones):
    return (zones <= ZONES.index("foreleg")) | np.isin(
        zones, [ZONES.index(k) for k in ("bib", "crown", "cheek")]
    )


def loft(root, zones):
    """Continuous length fields across the neck, shoulder and thigh."""
    sx, y, z = root.T
    x = abs(sx)
    chest = zones == ZONES.index("bib")
    cheek = zones == ZONES.index("cheek")
    fore = zones == ZONES.index("foreleg")
    rear = zones == ZONES.index("haunch")
    # The crown classification also covers the temples and the rear neck.
    neck = smooth(z, 262, 340) * smooth(y, 25, -64)
    thigh = smooth(y, 38, 127) * smooth(z, 301, 230)
    belly = smooth(z, 215, 165) * smooth(x, 79, 30) * smooth(y, -95, -34)
    height = 22 + 14 * neck + 7 * thigh + 7 * belly
    height = np.where(rear, 22 + 6 * smooth(z, 132, 185), height)
    height = np.where(fore, 18 + 5 * smooth(z, 170, 260), height)
    height = np.where(chest, 57 - 29 * smooth(z, 254, 320), height)
    height = np.where(cheek, 39, height)
    # Broaden the crest behind the horn. On the lower edge of the bib,
    # ease to the elbow before its fibers reach the lower leg.
    crest = smooth(z, 494, 521) * smooth(-y, 115, 163) * smooth(abs(sx), 75, 35)
    height += crest * 14
    height *= 1 - .37 * chest * smooth(z, 239, 183)
    height *= 1 - .32 * smooth(z, 267, 326) * smooth(z, 357, 334) * ~chest
    # Meet the unmoved velvet at the orbit and roll away from the smile.
    eye = np.sqrt((x - 40.607)**2 + (y + 206.4)**2 + (z - 435.8)**2)
    face = smooth(eye, 49, 78)
    jaw = smooth(y, -236, -209) * smooth(x, 48, 65)
    face *= np.where(cheek, jaw, 1)
    # Keep the short heart-shaped arch. The forelock has separate guides.
    arch = 502 - 0.017 * (x - 43)**2
    brow = smooth(z - arch, -1, 28)
    temple = smooth(y, -149, -117)
    face *= np.where((z > 399) & ~cheek, np.maximum(brow, temple), 1)
    face *= np.where(cheek & (y < -132), smooth(z, 424, 409), 1)
    height = 1 + (height - 1) * face
    height *= 1 - .18 * smooth(y, 118, 190) * smooth(z, 207, 257)
    height *= 1 - .22 * smooth(z, 413, 374) * cheek
    height *= 1 - .20 * smooth(z, 514, 540) * smooth(y, -147, -115)
    height *= 1 - .50 * smooth(x, 71, 50) * smooth(y, -140, -166) * smooth(z, 385, 353)
    height = np.where(fore, 3 + (height - 3) * smooth(z - .23 * (-y - 125), 62, 115), height)
    height = np.where(rear, 13 + (height - 13) * smooth(z, 100, 122), height)
    # Ease the inside of the elbow and the pocket above each foot.
    inside = smooth(x, 45, 17) * smooth(z, 196, 138)
    height *= 1 - 0.58 * inside * (fore | rear)
    return height.astype("f")


def ear_gap(v, skin_zone, p):
    """Distance to the pinnae on a sparse grid, interpolated at each root."""
    from mathutils.kdtree import KDTree

    ear = v[np.isin(skin_zone, [ZONES.index(k) for k in ("outer_ear", "ear_tip", "inner_ear")])]
    _, sample = np.unique(np.floor(ear / 3).astype("i"), axis=0, return_index=True)
    tree = KDTree(len(sample))
    for i in sample:
        tree.insert(ear[i], int(i))
    tree.balance()
    gap = np.full(len(p), 100, "f")
    use = (abs(p[:, 0]) > 18) & (p[:, 1] < 127) & (p[:, 2] > 125)
    q = p[use] / 6
    cell = np.floor(q).astype("i")
    offset = np.indices((2, 2, 2)).reshape(3, -1).T.astype("i")
    stride = np.array([1, 256, 65536], "i")
    corners = cell[:, None] + offset
    _, first, inverse = np.unique(corners.reshape(-1, 3) @ stride, return_index=True,
                                  return_inverse=True)
    dist = np.array([tree.find(a)[2] for a in corners.reshape(-1, 3)[first] * 6], "f")
    weight = np.prod(1 - abs(q[:, None] - corners), axis=2)
    gap[use] = (weight * dist[inverse.reshape(-1, 8)]).sum(1)
    return gap


def compress(height, gap):
    # Keep a few mm of combed fleece at the attachment. Release gradually
    # over the next 30 mm as the skin curves away from the hanging ear.
    available = np.maximum(2.5, gap - 6)
    pressure = smooth(gap - height, 20, -10)
    return np.minimum(height, available) * (1 - 0.13 * pressure)


def comb(root, n, flow, zones):
    sx, y, z = root.T
    fore = zones == ZONES.index("foreleg")
    chest = zones == ZONES.index("bib")
    cheek = zones == ZONES.index("cheek")
    rear = zones == ZONES.index("haunch")
    flow[fore] = (0, 0.08, -1)
    flow[chest] = (0, -0.25, -1)

    flow[rear, 1] = 0.36 - 0.74 * smooth(z[rear], 180, 115)
    flow[rear, 2] = -1
    nap = unit(flow - n * dot(n, flow)[:, None])
    # At the lower chest and jaw, comb through the concavity instead of
    # splaying up the neck or curling back into the body.
    nap[chest] = unit(np.column_stack((sx[chest] * 0.003, sx[chest]*0 - .07, sx[chest]*0 - 1)))
    nap[cheek] = unit(np.column_stack((np.sign(sx[cheek])*.09, sx[cheek]*0+.09, sx[cheek]*0-1)))
    throat = smooth(z, 263, 312) * smooth(z, 365, 343) * smooth(-y, 112, 143)
    nap += throat[:, None] * (np.array([0, -.34, -.13], "f") - nap)
    return nap


def split_tips(p, n, nap, height, guard, rng):
    """Sweep the outer third of small groups toward one or two loose ends."""
    sites, g, spans, edge = patches(p, n, 16, rng)
    cross = unit(np.cross(n, nap))
    delta = p - p[sites[g]]
    across = dot(delta, cross)
    along = dot(delta, nap)
    noise = rng.standard_normal((len(p), 4), dtype="f").clip(-2, 2)
    group = rng.uniform(-1, 1, (len(sites), 4)).astype("f")[g]
    count = rng.integers(1, 3, len(sites))[g]
    w = spans[g]
    k = (np.clip(0.5 + across / w + 0.055 * noise[:, 0], 0, 0.999) * count).astype("i")
    ends = rng.uniform(-1, 1, (len(sites), 4, 3)).astype("f")[g, k]
    fan = ((k + 0.5) / count - 0.5).astype("f")
    rim = 1 - smooth(abs(n[:, 0]), .42, .98)
    gathered = rng.random(len(p)) > .34
    core = gathered * (1 - .18 * edge) * smooth(height, 4, 16)
    pull = core * (.94 + .04 * rim)
    target = (w * (.24 * fan + .15 * group[:, 0] + .04 * ends[:, 0]) - across)
    sweep = cross * target[:, None] + nap * (w * (.39 + .21 * group[:, 1]) - .93 * along)[:, None]
    sweep += n * (height * (.145 + .115 * group[:, 2] + .043 * ends[:, 2]))[:, None]
    # Guard tips group into narrow wisps over the broader swirls.
    sweep += cross * (w * .04 * ends[:, 0])[:, None]
    # Converge in the local tangent plane. Adjacent roots on a curved
    # section have different exit angles, so compensate at the tips.
    direction = n + nap * .8
    spread = (direction - direction[sites[g]]) * height[:, None]
    sweep -= np.clip(spread, -11, 11) * .87
    sweep += nap * (height * .12 * rim * guard)[:, None]
    # Both populations stand up from the skin. Guards continue the arc
    # a little beyond the soft pile, with a finer taper at the very end.
    lift = height * (1 + .125 * guard + .022 * noise[:, 0] + .07 * ends[:, 1] * core)
    run = height * (.69 + .20 * guard + .042 * noise[:, 1] + .12 * group[:, 1] * core)
    sway = height * (.027 * noise[:, 2] + .075 * group[:, 0] * core)
    tangential = nap * run[:, None] + cross * sway[:, None]
    pts = np.empty((len(p), 4, 3), "f")
    for i, t in enumerate((.25, .50, .75, 1.0)):
        rise = t + .24 * t * (1 - t)
        reach = t - .48 * t * (1 - t)
        pts[:, i] = (p + n * (lift * rise)[:, None] + tangential * reach
                     + sweep * (pull * smooth(t, .50, 1))[:, None])
    # Focus the last part of the arc around the guide itself. Using
    # each root's own normal all the way to the end fans the locks apart
    # on a rounded shoulder or thigh. Limit the pull at zone transitions.
    site = sites[g]
    tip = p[site] + n[site] * (height[site] * (1.17 + .13 * guard + .10 * group[:, 2]))[:, None]
    tip += nap[site] * (height[site] * (1.05 + .19 * guard + .21 * group[:, 1]))[:, None]
    tip += cross[site] * (w * (.32 * fan + .17 * group[:, 0]))[:, None]
    tip += ends * 2
    delta = tip - pts[:, -1]
    strength = core * (1 - smooth(abs(height[site] - height), 3, 12))
    strength *= np.minimum(.83, 12 / np.maximum(1, np.linalg.norm(delta, axis=1)))
    delta *= strength[:, None]
    pts[:, 2] += .36 * delta
    pts[:, 3] += delta
    tint = .018 * group[:, 3] + .012 * ends[:, 1] + .010 * noise[:, 3]
    return pts, np.clip(tint, -.05, .05), len(sites)


def pigment_pile(tint, p, zones, index, points, n, value, close, base):
    """Value shifts follow the entire fiber. Only deep ivory has a root ramp."""
    sx, y, z = p.T
    lift = dot(points[index, -1] - p, n)
    deep = smooth(lift, 25, 37)
    bib = zones == ZONES.index("bib")
    cheek = zones == ZONES.index("cheek")
    shade = np.zeros(len(points), "f")
    warmth = .58 + .38 * smooth(z, 238, 309) + .075 * value
    shade[index] = deep * (bib + .42 * cheek) * warmth
    # Leave the deep saddle pattern visible through the slightly warmer
    # guard tips.
    gold = (zones < ZONES.index("hind_foot")) | (zones == ZONES.index("crown"))
    gold &= ~np.isin(zones, [ZONES.index("belly"), ZONES.index("rump_patch")])
    gold &= ~close & (base[index, 2] < .55 * base[index, 0])
    # Use the continuous pigment field directly. The old guards were
    # recolored by lock, which can put brown dashes in the standing coat.
    tint[index[gold]] = base[index[gold]]
    for name, scale in (
        ("flank", (1., .927, .84)), ("saddle", (.99, 1.04, 1.09)),
        ("haunch", (1.022, .939, .85)), ("foreleg", (1.15, 1.10, 1.085)),
        ("crown", (.947, .906, .887)),
    ):
        select = gold & (zones == ZONES.index(name))
        tint[index[select]] *= scale
    tint[index[~close]] *= 1 + value[~close, None]
    return shade


def ruff_ends(pts, p, zones, rng):
    """Lay short overlapping tiers over the chest and turn the jowls back."""
    sx, y, z = p.T
    bib = zones == ZONES.index("bib")
    cheek = zones == ZONES.index("cheek")
    # Each center has an elliptical catchment. Split the tuft into a few
    # staggered ends and leave the surrounding shorter hairs uninterrupted.
    for region, rows in (
        (bib, [(0, 289, 28), (15, 254, 32), (-6, 218, 28)]),
        (cheek, [(-156, 399, 27), (-183, 381, 22), (-129, 381, 25)]),
    ):
        use = np.flatnonzero(region)
        if not len(use):
            continue
        if region is bib:
            sites = [(cx + step*j, cz + 3*j*j, step) for cx, cz, step in rows
                     for j in range(-2, 3) if abs(cx + step*j) < 55]
            uv = np.stack([sx[use], z[use]], 1)
        else:
            sites = rows
            uv = np.stack([y[use], z[use]], 1)
        centers = np.asarray(sites, "f")
        offset = uv[:, None] - centers[:, :2]
        d = np.linalg.norm(offset, axis=2) / centers[:, 2]
        guide = d.argmin(1)
        active = smooth(d.min(1), .87, .32)
        if region is cheek:
            active *= smooth(abs(sx[use]), 55, 75)
        active *= rng.random(len(use)) > .28
        section = (offset[np.arange(len(use)), guide, 0] / centers[guide, 2])
        split = np.clip((1 + 2 * section).astype("i"), 0, 1)
        noise = rng.uniform(-1, 1, (len(sites), 3, 3)).astype("f")[guide, split]
        base = centers[guide]
        span = base[:, 0] + (split - .5) * 4 + noise[:, 0] * 1.6
        if region is bib:
            drop = base[:, 1] - 50 - noise[:, 1] * 5
            reach = -209 + .009 * span**2 + noise[:, 2] * 4
            goal = np.stack((span * 1.06, reach + 12 * smooth(drop, 207, 160), drop), 1)
        else:
            extent = 122 - 19 * smooth(base[:, 1], 400, 377)
            goal = np.stack((np.sign(sx[use]) * (extent + 4 * noise[:, 1]), span + 9,
                             base[:, 1] - 51 + 6 * noise[:, 2]), 1)
        delta = goal - pts[use, -1]
        active *= np.minimum(.91, 28 / np.maximum(1, np.linalg.norm(delta, axis=1)))
        pts[use, 2:] += delta[:, None] * active[:, None, None] * np.array([.24, 1], "f")[None, :, None]


def double_groom(v, skin_zone, points, radii, tint, zones,
                 normals, flow, first_guard, seed, quality, base):
    """Replace the eligible pile in place, preserving sampled roots and trim."""
    index = np.flatnonzero(eligible(zones))
    p = points[index, 0]
    sx, y, z = p.T
    zone = zones[index]
    guard = index >= first_guard
    n = normals[index]
    gap = ear_gap(v, skin_zone, p)
    height = compress(loft(p, zone), gap)
    nap = comb(p, n, flow[index], zone)
    rng = np.random.default_rng([seed, 753])
    pts, value, guides = split_tips(p, n, nap, height, guard, rng)
    trim = points[index, 1:]
    # Keep the arcing K2 forelock and a share of the hanging ankle and
    # bib fringe. Fill behind them with the same standing fleece.
    crest = (zone == ZONES.index("crown")) & (abs(sx) < 58) & (y < -110) & (z > 487)
    arc = np.linalg.norm(trim[:, -1] - p, axis=1)
    forelock = crest & (arc > 26)
    pts[forelock] = p[forelock, None] + 1.29 * (trim[forelock] - p[forelock, None])
    t = np.array([.25, .5, .75, 1], "f")
    # Curl the tips back down instead of extending straight off the scalp.
    front = smooth(-y[forelock], 143, 202)
    pts[forelock, :, 2] += 17*t + 42*t*(1-t) - (8 + 2*front[:, None])*t**2
    pts[forelock, :, 2] += np.maximum(0, 486 - pts[forelock, -1, 2])[:, None] * t**2
    pts[forelock, :, 1] += (12 - 10 * front[:, None]) * t**2
    # Round the dome behind the curved locks.
    dome = smooth(z, 485, 530) * smooth(-y, 79, 145) * ~forelock
    pts[:, :, 2] += (dome * 5)[:, None] * t**2
    pts[:, :, 1] += (dome * 5)[:, None] * t**2
    # Broad short curls interrupt the regular edge of the cream arch.
    arch = z - (502 - .017 * (abs(sx) - 43)**2)
    brow = crest * ~forelock * smooth(arch, 1, 7) * smooth(arch, 21, 10)
    brow *= smooth(-y, 159, 189) * smooth(abs(sx), 11, 27)
    curl = .5 + .5 * np.cos(.32 * abs(sx) + .2 * np.sin(y))
    pts[:, :, 2] -= (brow * (7 + 11 * curl))[:, None] * t**2
    pts[:, :, 1] -= (brow * (6 + 6 * curl))[:, None] * t
    # Stagger the tips above the orbital arch. A lock within the center
    # span rolls forward while the outside locks turn toward the ear.
    bx = abs(sx)
    for cx, radius, curl in ((16, 13, 21), (34, 14, 14), (54, 14, 18)):
        strength = smooth(abs(bx - cx), radius, 0) * smooth(arch, 0, 7)
        strength *= (zone == ZONES.index("crown")) * smooth(-y, 148, 185)
        strength *= smooth(arch, 24, 12) * ~forelock
        pts[:, :, 1] -= (strength * 15)[:, None] * t
        pts[:, :, 2] -= (strength * (curl + 3))[:, None] * t**2
        pts[:, :, 0] += (strength * np.sign(sx) * (cx - bx))[:, None] * t**2
    # Roll the sides over the temple, then tuck each jowl under the chin.
    cheek = zone == ZONES.index("cheek")
    roll = cheek * smooth(y, -236, -208) * smooth(y, -132, -178)
    roll *= smooth(abs(sx), 49, 65) * smooth(z, 396, 372)
    pts[:, :, 0] -= (np.sign(sx) * 15 * roll)[:, None] * t**2
    pts[:, :, 2] -= (roll * 6)[:, None] * t
    # The short gold panel behind the mask lies above the cheek fur.
    temple = smooth(z, 383, 427) * smooth(z, 496, 455) * smooth(y, -143, -118)
    temple *= smooth(y, -56, -89) * smooth(abs(sx), 47, 79)
    temple *= smooth(gap, 8, 30)
    pts[:, :, 1] -= (temple * 28)[:, None] * t**1.5
    pts[:, :, 2] += (temple * 10)[:, None] * t
    # A small inward sweep separates the jaw from the ruff.
    tuck = smooth(z, 378, 344) * smooth(z, 249, 301) * smooth(abs(sx), 22, 50)
    pts[:, :, 0] -= (np.sign(sx) * 23 * tuck)[:, None] * t**2
    # Tuck the rear cuff down and forward over the short held ankle.
    hock = (zone == ZONES.index("haunch")) * smooth(z, 160, 124) * smooth(y, 175, 227)
    pts[:, :, 1] += (6 * hock)[:, None] * t
    pts[:, :, 1] -= (22 * hock * smooth(z, 137, 104))[:, None] * t**2
    fringe = ((zone == ZONES.index("foreleg")) & (z < 163)) | (
        (zone == ZONES.index("haunch")) & (z < 148))
    mix = (fringe | (zone == ZONES.index("bib"))) & (arc > 24)
    pts[mix] += .20 * (trim[mix] - pts[mix])
    # Avoid a hard horizontal cuff on the gold ankle.
    low = (zone == ZONES.index("haunch")) & (z < 155) & (y > 145)
    pts[low, :, 2] -= (smooth(z[low], 155, 106) * 18)[:, None] * np.linspace(.25, 1, 4)
    # Follow the rounded hock into the receding heel. A pure normal
    # extrusion here makes an isolated ball above the foot.
    fold = smooth(y, 174, 211) * smooth(z, 199, 155) * (zone == ZONES.index("haunch"))
    shape = smooth(z, 102, 129) * smooth(z, 185, 142)
    pts[:, :, 1] += (fold * shape * smooth(y, 279, 226) * 20)[:, None] * t
    pts[:, :, 2] -= (fold * 7)[:, None] * t
    sweep = np.interp(pts[:, :, 2], [45, 80, 110, 140, 181], [225, 246, 278, 281, 264])
    pts[:, :, 1] -= fold[:, None] * .82 * np.maximum(pts[:, :, 1] - sweep, 0)
    # The front wrist curves toward the toes. Let the ends run down that slope.
    cuff = (zone == ZONES.index("foreleg")) * smooth(z, 116, 72)
    pts[:, :, 1] -= (3 * cuff)[:, None] * t**2
    pts[:, :, 2] -= (6 * cuff)[:, None] * t
    # Follow the ear tips through the rear of their sweep as well as
    # their resting footprint. Keep the shaft color in these short areas.
    rump = smooth(y, 114, 164) * smooth(z, 194, 223) * smooth(abs(sx), 103, 63)
    pocket = smooth(abs(y - 66), 63, 26) * smooth(abs(z - 206), 64, 24)
    pocket *= smooth(abs(sx), 57, 92)
    press = np.maximum(.76 * rump, .45 * pocket)
    pts += (p[:, None] - pts) * press[:, None, None]
    # Shorten outliers in the bib fringe, where the whole layer turns
    # toward the viewer at the same time.
    bib = zone == ZONES.index("bib")
    excess = np.maximum(-pts[:, :, 1] - 198, 0)
    pts[bib, :, 1] += .43 * excess[bib]
    # Hold a solid central bib. Stagger the tips rather than projecting
    # all the guard hairs beyond the lower edge in a straight line.
    pts[bib] += (p[bib, None] - pts[bib]) * (.077 * guard[bib, None, None])
    pts[bib, :, 1] -= (smooth(z[bib], 198, 244) * smooth(z[bib], 300, 263) * 4)[:, None] * t
    ruff_ends(pts, p, zone, rng)
    # Loose scallops around the lower bib and the inner side of the jaw.
    edge = smooth(z, 263, 207) * bib
    scallop = np.cos(.214 * sx + .42 * np.sin(.15 * z))
    pts[:, :, 2] -= (edge * (4 * scallop + 1))[:, None] * t**2
    pts[:, :, 0] -= (edge * 3 * np.sin(.214 * sx))[:, None] * t**2
    # The hanging tips should reach just beyond the compressed throat.
    lower = smooth(z, 418, 380) * cheek * smooth(abs(sx), 54, 72)
    pts[:, :, 2] -= (lower * (6 + 4 * np.cos(.253 * y)))[:, None] * t**2
    # Let neighboring guards end together at the forward chest edge.
    rim = bib * smooth(-pts[:, -1, 1], 185, 204) * guard
    pts[:, :, 1] += (rim * 7)[:, None] * t**2
    pts[:, :, 2] -= (rim * 4 * np.sin(.22 * z))[:, None] * t**2
    # Keep the sides of the lowest tier clear of a raised wrist. The
    # central bib still hangs down between the paws.
    fold = bib * smooth(abs(sx), 11, 39) * smooth(z, 273, 228)
    pts[:, :, 0] -= (fold * np.sign(sx) * 13)[:, None] * t**2
    pts[:, :, 2] += (fold * 20)[:, None] * t**2
    # Blend narrow ends back into the lower ruff as it drapes over
    # the inside of a raised forearm.
    pts[:, :, 1] += (fold * 11)[:, None] * t**2
    pts[:, :, 0] -= (fold * np.sign(sx) * 5)[:, None] * t**2
    points[index, 1:] = pts
    heavy = guard | (rng.random(len(p)) < .19)
    profile = np.where(heavy[:, None], [.39, .36, .30, .22, .049],
                       [.31, .28, .22, .14, .027])
    profile[guard] = [.39, .36, .33, .29, .085]
    profile *= min(1.65, quality**-.42)

    # Keep the held close cut on the lip roll and orbital margin.
    close = ((abs(sx) < 49) & (z > 313) & (z < 395) & (y < -150))
    close |= (abs(sx) - 40.607)**2 + (y + 206.4)**2 + (z - 435.8)**2 < 48**2
    close |= cheek & (y < -230)
    points[index[close], 1:] = trim[close]
    active = ~forelock & ~close
    radii[index[active]] = profile[active]
    # Keep the lower cheek halo within the soft contour.
    radii[index[cheek & ~close], -2:] *= [.80, .78]
    # Estimate the ramp only on the lofted portion of the ruff.
    shade = pigment_pile(tint, p, zone, index, points, n, value, close, base)
    return dict(guides=guides, fibers=len(index), pressed=int((gap < height + 15).sum()),
                forelock=int(forelock.sum())), shade

def ear_pelt(points, radii, tint, normals, zones, seed):
    """Lay fine honey fibers down the pinna. Keep the inner lining untouched."""
    ear = np.flatnonzero(np.isin(zones, [ZONES.index("outer_ear"), ZONES.index("ear_tip")]))
    rng = np.random.default_rng([seed, 7941])
    keep = np.ones(len(zones), bool)
    keep[ear] = rng.random(len(ear)) < .34
    i = ear[keep[ear]]
    p = points[i, 0]
    x, y, z = p.T
    n = normals[i]
    side = np.sign(x)
    arch = smooth(z, 453, 525)
    curl = smooth(z, 203, 110)
    direction = np.column_stack((side * (.28 + .69*arch - .46*curl),
                                 .35 - .2*curl, -1 + .97*arch))
    flow = unit(direction - n * dot(n, direction)[:, None])
    cross = unit(np.cross(n, flow))
    # Transverse coordinates stay nearly constant along the resting nap.
    u = .76 * (y + .33*z) - .51 * (abs(x) + .28*z)
    group = np.floor((u + 1.3*np.sin(.08*z + .05*y)) / 3.5)
    phase = group * 2.43 + .047*z + 1.9*np.sin(group*1.36 + .014*z)
    noise = rng.uniform(-1, 1, (len(i), 4)).astype("f")
    rear = smooth(n[:, 1], .29, .80)
    front = smooth(-n[:, 1], .41, .90)
    edge = np.maximum(rear, .67 * front) * smooth(z, 103, 168) * smooth(z, 494, 441)
    # Vary the size and placement of the rear fringe. Project a few
    # groups beyond the smooth margin, swept down the edge.
    along = z + 1.8*np.sin(.14*z) + 2.3*np.cos(.095*z)
    k = np.floor(along / 16)
    center = 16*k + 8 + 1.65*np.sin(k*1.8)
    tuft = smooth(abs(along-center), 8, .2)
    lift = 4.8 + edge * (1.3 + (4.2 + 1.8*np.cos(k*3.4))*tuft**1.6)
    lift += .75*np.cos(phase)
    lift += smooth(z, 141, 94) * 7.7
    lift *= 1 + .16 * noise[:, 0] + .07*edge*noise[:, 0]
    run = (16.5 + 2.4 * np.sin(phase) + 2 * noise[:, 1]) * (1 - .47*arch)
    sway = 2.84 * np.cos(phase) + 1.65*noise[:, 2]
    run += edge * (1.5 + 3.5 * tuft)
    across = u + 1.3*np.sin(.08*z + .05*y) - (group+.5)*3.5
    sway -= np.sign(x) * 1.05 * across
    t = np.array([.25, .5, .75, 1], "f")[None, :, None]
    offset = n[:, None]*lift[:, None, None]*(t + .88*t*(1-t))
    offset += flow[:, None] * run[:, None, None] * t
    offset += cross[:, None] * sway[:, None, None] * t*t
    sweep = np.column_stack((side*.04, .34*rear, -1 + .98*arch))
    offset += (sweep - flow)[:, None] * (edge * run * .84)[:, None, None] * t**2
    offset[:, :, 2] += (edge * tuft * (center-along) * .86)[:, None] * t[:, :, 0]**2
    # The V39 rear margin has a rounded cross-section. Sweep its tips
    # down past the roll toward irregular points along the trailing edge.
    rim = np.interp(z, [150, 200, 250, 300, 350, 400, 450, 500], [66, 57, 50, 40, 23, 0, -24, -33])
    hinge = np.array([176, 194, 219, 231, 253, 284, 305, 319, 343, 361, 387, 407, 429, 444, 469])
    widths = np.array([9, 10, 9, 6, 10, 11, 8, 7, 10, 8, 11, 10, 11, 7, 10])
    j = np.argmin(abs(z[:, None]-hinge), axis=1)
    depth = np.array([11, 14, 12, 16, 13, 19, 10, 14, 16, 11, 20, 14, 17, 12, 15])[j]
    pull = smooth(y-rim, -13, -3)*smooth(abs(z-hinge[j])/widths[j], 1, .13)
    pull *= smooth(n[:, 1], .15, .55)
    offset[:, :, 1] += (pull*(rim - y + depth - offset[:, -1, 1]))[:, None]*t[:, :, 0]**2
    offset[:, :, 2] += (pull*(hinge[j] - z - depth*1.05 - offset[:, -1, 2]))[:, None]*t[:, :, 0]**2
    points[i, 1:] = p[:, None] + offset
    radii[i] = np.array([.188, .173, .144, .088, .018], "f")
    # Compensate for the color boundary traveling down with the new ends.
    tooth = 9*np.sin(.33*u) + 3*np.sin(.66*u) + noise[:, 1]
    brown = smooth(z + tooth, 228, 223)
    gold = np.array([1.63, 1.052, .566], "f") - smooth(z, 435, 233)[:, None] * [.157, .067, .10]
    tip = np.array([.728, .361, .078], "f") + smooth(z, 113, 204)[:, None] * [.49, .53, .334]
    tip += np.array([.018, .055, .019]) * np.exp(-((z-156)/26)**2)[:, None]
    tint[i] = (gold + (tip-gold)*brown[:, None]) * (1 + .022*noise[:, 3, None] + .028*np.sin(phase[:, None]))
    return keep

def lower_throat(p, n, zone):
    """Down-facing neck skin between the bib and the rear of the jaw."""
    x, y, z = p.T
    return ((zone == ZONES.index("mask")) & (z < 337) & (z > 314) &
            (y > -206) & (y < -153) & (abs(x) < 48) &
            (n[:, 2] < -.57) & (n[:, 2] < n[:, 1]))


def jaw_ruff(points, radii, n, zones, seed):
    select = lower_throat(points[:, 0], n, zones)
    p = points[select, 0]
    x, y, z = p.T
    rng = np.random.default_rng([seed, 2438])
    noise = rng.uniform(-1, 1, (len(p), 3)).astype("f")
    amount = smooth(y, -206, -191)
    length = 5 + amount * (24 + 3*np.sin(.31*x + .08*y) + 2*noise[:, 0])
    t = np.array([.25, .5, .75, 1], "f")[None, :, None]
    direction = unit(np.column_stack((.05*np.sign(x), .31 + .16*noise[:, 1], x*0-1)))
    direction += .08*noise
    delta = direction[:, None]*t + n[select, None]*.40*t*(1-t)
    delta[:, :, 1] += (t*t*.21)[:, :, 0]
    points[select, 1:] = p[:, None] + length[:, None, None]*delta
    radii[select] = [.21, .19, .16, .095, .019]
    # Five soft ends along the lower margin of each cheek.
    ix = np.flatnonzero(zones == ZONES.index("cheek"))
    p = points[ix, 0]
    x, y, z = p.T
    sites = np.array([-210, -193, -170, -151, -133], "f")
    k = np.argmin(abs(y[:, None]-sites), axis=1)
    w = smooth(abs(x), 48, 69)*smooth(z, 421, 396)*smooth(z, 345, 367)
    w *= smooth(abs(y-sites[k]), 15, 5) * (rng.random(len(x)) > .18)
    aim = np.column_stack((np.sign(x)*np.array([98, 112, 126, 123, 114])[k],
                           sites[k]+9, np.array([351, 335, 338, 329, 345])[k]))
    change = aim - points[ix, -1]
    w *= np.minimum(.85, 19 / np.maximum(1, np.linalg.norm(change, axis=1)))
    points[ix, 1:] += (w[:, None]*change)[:, None] * t**2
    return select

def crest_locks(points, radii, zones, seed):
    """A backward fan and a forward fringe, with a short supporting pile."""
    x, y, z = points[:, 0].T
    ix = np.flatnonzero((zones == ZONES.index("crown")) & (z > 487)
                        & (abs(x) < 62) & (y < -85))
    p = points[ix, 0]
    # Guide roots and ends on the V39 dome in rest coordinates.
    anchors = np.array([
        [-32, -193, 513, -42, -226, 514], [-11, -206, 509, -16, -237, 500],
        [8, -192, 516, 9, -231, 521], [28, -181, 518, 39, -215, 538],
        [-38, -151, 526, -49, -169, 557], [39, -148, 525, 53, -162, 558],
        [-23, -120, 535, -36, -91, 566], [1, -109, 535, -5, -79, 564],
        [28, -114, 534, 37, -79, 558],
    ], "f")
    distance = np.linalg.norm(p[:, None] - anchors[None, :, :3], axis=2)
    j = distance.argmin(1)
    rng = np.random.default_rng([seed, 433])
    noise = rng.uniform(-1, 1, (len(p), 3)).astype("f")
    t = np.array([.25, .5, .75, 1], "f")[None, :, None]
    strength = smooth(distance.min(1), 14, 6.8)
    tip = anchors[j, 3:] + noise*1.8
    aim = p[:, None] + (tip-p)[:, None]*t
    aim[:, :, 2] += (t*(1-t))[:, :, 0] * np.where(j < 4, 56, 38)[:, None]
    old = points[ix, 1:]
    # Keep shorter loose fibers behind each point and avoid a second crest.
    base = old - p[:, None]
    shorten = smooth(np.linalg.norm(base[:, -1], axis=1), 23, 45)
    support = p[:, None] + base * (1 - .51*shorten[:, None, None])
    strength *= rng.random(len(p)) > .085
    points[ix, 1:] = support + (aim-support)*strength[:, None, None]
    radii[ix[strength > .4]] = [.31, .29, .26, .192, .037]


def high_crest(points, radii, zones, seed):
    """Lift the central forelock and crown on the retained roots."""
    x, y, z = points[:, 0].T
    ids = np.flatnonzero((zones == ZONES.index("crown")) & (z > 491)
                         & (abs(x) < 58) & (y < -84))
    p = points[ids, 0]
    # Three forward locks, four rising behind the horn, two toward the nape.
    # A second pair curves over the shorter forward row.
    guides = np.array([
        [-23, -201, 507, -34, -237, 543], [-2, -211, 503, -6, -263, 537],
        [18, -201, 509, 27, -224, 537], [-36, -173, 520, -47, -148, 577],
        [36, -172, 521, 46, -166, 566], [-16, -130, 542, -27, -104, 594],
        [18, -136, 541, 28, -121, 582], [-4, -111, 535, -9, -74, 572],
        [27, -104, 529, 43, -78, 557],
        [-17, -189, 518, -29, -222, 562], [25, -184, 518, 33, -205, 552],
    ], "f")
    dist = np.linalg.norm(p[:, None] - guides[None, :, :3], axis=2)
    j = dist.argmin(1)
    rng = np.random.default_rng([seed, 4052])
    noise = rng.uniform(-1, 1, (len(ids), 3)).astype("f")
    strength = smooth(dist.min(1), 18, 8.7)
    strength *= rng.random(len(p)) > .07
    t = np.array([.25, .5, .75, 1], "f")[None, :, None]
    tip = guides[j, 3:] + noise * 1.35
    # A pair of smaller ends separates in the last third.
    fork = np.sign(p[:, 0] - guides[j, 0])
    twig = np.column_stack((fork * 2.9, fork * 2.3, fork * 1.9))
    front = (j < 3) | (j >= 9)
    aim = p[:, None] + (tip - p)[:, None] * t
    aim[:, :, 2] += (t * (1 - t))[:, :, 0] * np.where(front, 92, 35)[:, None]
    aim[:, :, 1] += (t * (1 - t))[:, :, 0] * np.where(front, 23, -32)[:, None]
    # Retain the root spread through the middle before gathering the end.
    aim += (p - guides[j, :3])[:, None] * t * (1 - t) * 1.43
    aim += twig[:, None] * np.maximum(0, 3 * t - 2)**2
    original = points[ids, 1:]
    points[ids, 1:] = original + (aim - original) * strength[:, None, None]
    radii[ids[strength > .4], 1:] = [.30, .27, .213, .045]
    return ids[strength > 0]
