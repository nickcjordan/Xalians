"""Rest-space pigment and grooming fields. Positions, lengths and radii are in mm."""

import numpy as np

# Length, roots/cm2, normal component, clump spacing, attraction, taper exponent, radius.
GROOM = {
    "flank": (11, 220, 0.42, 12, 0.055, 0.65, 0.225),
    "saddle": (11, 220, 0.42, 14, 0.055, 0.72, 0.21),
    "belly": (10, 220, 0.42, 12, 0.055, 0.64, 0.215),
    "rump_patch": (11, 220, 0.42, 12, 0.055, 0.64, 0.22),
    "haunch": (11, 220, 0.42, 11, 0.055, 0.65, 0.215),
    "foreleg": (10.5, 220, 0.42, 11, 0.055, 0.64, 0.215),
    "hind_foot": (5.6, 410, 0.42, 6, 0.055, 0.62, 0.205),
    "sock": (5.5, 410, 0.42, 5, 0.055, 0.6, 0.205),
    "sole": (4.8, 410, 0.31, 3, 0.055, 0.52, 0.21),
    "bib": (11, 220, 0.42, 13, 0.055, 0.72, 0.21),
    "crown": (10, 220, 0.42, 14, 0.055, 0.74, 0.21),
    "cheek": (9, 220, 0.42, 13, 0.055, 0.7, 0.22),
    "mask": (3.9, 590, 0.31, 4, 0.055, 0.55, 0.205),
    "muzzle": (2.45, 1110, 0.31, 2, 0.055, 0.5, 0.21),
    "outer_ear": (6.4, 410, 0.42, 11, 0.055, 0.65, 0.205),
    "ear_tip": (6.6, 410, 0.42, 8, 0.055, 0.66, 0.21),
    "inner_ear": (2.85, 590, 0.31, 2.5, 0.055, 0.52, 0.215),
    "tail_root": (49, 550, 0.42, 4, 0.055, 0.73, 0.215),
    "tail_tip": (49, 600, 0.42, 4, 0.055, 0.73, 0.215),
}
HARD = ("pads", "nose", "tongue", "lining", "lips", "horn")
ZONES = tuple(GROOM) + HARD
SHEET = {
    "flank": (251, 203, 128),
    "ear_tip": (192, 123, 51),
    "saddle": (207, 134, 57),
    "mask": (254, 251, 243),
    "bib": (253, 246, 234),
    "inner_ear": (248, 231, 204),
    "belly": (233, 205, 169),
    "rump_patch": (239, 214, 182),
    "sock": (253, 247, 235),
    "tail_tip": (253, 249, 238),
    "nose": (130, 71, 38),
    "lining": (59, 21, 9),
    "lips": (78, 38, 14),
    "tongue": (198, 112, 84),
    "pads": (127, 70, 37),
    "horn": (234, 240, 247),
}


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-8)


def smooth(x, lo=0.0, hi=1.0):
    a = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return a * a * (3.0 - 2.0 * a)


def pigment(name):
    return ((np.array(SHEET[name], dtype="f") / 255 + 0.055) / 1.055) ** 2.4


def pads(x, y, z, nz):
    values = []
    for cx, cy, rx, ry, angle in [
        (46, -122, 17, 20, 0),
        (27, -164, 6, 10, 0),
        (41, -173, 6.4, 11, 0),
        (55, -173, 6.4, 11, 0),
        (69, -164, 6, 10, 0),
        (109, 125, 19, 24, 0.17),
        (91, 74, 6.4, 11, 0.12),
        (106, 62, 7, 12, 0.08),
        (122, 63, 7, 12, 0.08),
        (137, 77, 6.4, 11, 0.12),
        (92, 168, 7, 10, 0.17),
        (109, 164, 7, 10, 0.17),
    ]:
        u = x - cx + (y - cy) * angle
        v = y - cy - (x - cx) * angle
        values.append(smooth((u / rx) ** 2 + (v / ry) ** 2, 1.1, 0.88))
    return np.maximum.reduce(values) * smooth(-nz, 0.86, 0.95) * smooth(z, 9, 8)


def regions(v, n, family, parts, oral, nose):
    sx, y, z = v.T
    side = np.sign(sx)
    x = np.abs(sx)
    nx, ny, nz = n.T
    ear, front, hind, head, stub = family.T
    ear = smooth(ear, 0.17, 0.66)
    head = np.maximum(smooth(head, 0.22, 0.74), smooth(z, 321, 348)) * (1 - ear)
    tail = np.maximum(smooth(stub, 0.34, 0.72), (parts == 5).astype("f"))
    lock = (
        np.sin(1.16 * sx + 0.28 * y + 0.15 * z)
        + 0.8 * np.sin(0.65 * y + 0.35 * z - 0.48 * x)
        + 0.45 * np.sin(z * 1.7 + sx)
    )
    edge = lock * 1.8
    # At the bridge the two cream arches meet below the crown.
    arch = 502 - 0.017 * (x - 43) ** 2 + edge
    border = -145 + 24 * smooth(z, 455, 372) - 31 * smooth(z, 387, 337)
    face = head * smooth(arch - z, -1.4, 1.4) * smooth(border - y + edge, -1.4, 1.4)
    eye = np.sqrt((x - 40.607) ** 2 + (y + 206.4) ** 2 + (z - 435.8) ** 2)
    close = smooth(eye, 52, 45) * smooth(-y, 182, 208)
    muzzle = head * smooth(-y, 206, 240) * smooth(z, 420, 394) * smooth(x, 64, 37)
    cheek = (
        head
        * smooth(x, 33, 73)
        * smooth(z, 309, 364)
        * smooth(z, 452, 381)
        * (1 - close)
    )
    crown = head * smooth(z, 440, 512) * (1 - close)
    # Inner concavity is on the medial side. Carry the cream around the anterior roll.
    rim = np.interp(
        z,
        [90, 110, 150, 200, 250, 300, 350, 400, 450, 500, 525],
        [209, 202, 195, 183, 162, 149, 139, 130, 121, 109, 82],
    ).astype("f")
    inner = (
        ear * smooth(rim - x, -1.8, 1.8) * smooth(ny, 0.7, 0.19) * smooth(z, 537, 483)
    )
    inner = np.maximum(
        inner,
        ear
        * smooth(rim - x, -0.5, 3)
        * smooth(z, 206, 171)
        * smooth(z, 95, 119)
        * smooth(ny, 1.1, 0.6),
    )
    # The forward roll is visible in profile even where the ear faces outward.
    leading = np.interp(
        z,
        [94, 110, 125, 150, 175, 200, 250, 300, 350, 400, 450, 500, 525],
        [32, 6, -12, -32, -45, -57, -75, -93, -112, -126, -126, -133, -139],
    ).astype("f")
    piping = (
        ear * smooth(y - leading, 10.0, 5.0) * smooth(z, 114, 145) * smooth(z, 506, 456)
    )
    ridge = np.interp(
        z,
        [94, 110, 125, 150, 175, 200, 250, 300, 350, 400, 450, 500, 525],
        [214, 226, 225, 217, 212, 205, 182, 165, 153, 144, 137, 122, 110],
    ).astype("f")
    wrap = (
        ear
        * smooth(ridge - x, 0, 5)
        * smooth(ny, 1.12, 0.75)
        * smooth(z, 100, 137)
        * smooth(z, 519, 467)
    )
    inner = np.maximum.reduce([inner, wrap, piping])
    inner = np.maximum(
        inner,
        ear * smooth(ridge + 3 - x, -2, 2) * smooth(z, 102, 129) * smooth(z, 474, 432),
    )
    # Clip the lining at the medial fold, before the ear turns onto its back.
    fold_y = np.interp(
        z,
        [105, 115, 125, 150, 175, 200, 250, 300, 350, 400, 450, 475, 500],
        [49, 50, 49, 46, 40, 37, 26, 11, -8, -29, -46, -71, -69],
    ).astype("f")
    inner *= smooth(fold_y - y + 14 * smooth(z, 423, 475), 2, 10) * smooth(z, 111, 132)
    inner *= smooth(z - 117 - 0.013 * (x - 187) ** 2, 0, 12)
    wave = 4.2 * np.sin(0.34 * sx + 0.23 * y) + 3.1 * np.sin(0.54 * y - 0.09 * sx)
    tip = ear * smooth(z + edge + 1.7 * wave, 239, 207) * (1 - inner)
    caramel = smooth(z + wave, 227, 107)
    bib = (
        smooth(-y, 75, 120)
        * smooth(63 - abs(x) - 0.0035 * (z - 274) ** 2 + edge, -4, 4)
        * smooth(z, 139, 182)
        * smooth(z, 358, 336)
        * (1 - ear)
    )
    back = (
        smooth(z, 242, 287)
        * smooth(y, -100, -45)
        * smooth(z, 364, 321)
        * smooth(16 - x + edge, -12, 10)
        * smooth(y, 221, 171)
        * (1 - ear)
        * (1 - tail)
    )
    belly = (
        smooth(z, 192, 148)
        * smooth(y, -125, -54)
        * smooth(y, 170, 114)
        * smooth(x, 62, 37)
    )
    rump = (
        smooth(y, 154, 189)
        * smooth(x - edge, 42, 28)
        * smooth(z, 255, 235)
        * (1 - tail)
    )
    fore = np.maximum(
        smooth(front, 0.2, 0.7), smooth(-y, 24, 58) * smooth(z, 186, 140)
    ) * (1 - ear)
    rear = np.maximum(
        smooth(hind, 0.18, 0.7), smooth(y, 0, 20) * smooth(z, 167, 123)
    ) * (1 - ear)
    foot = rear * smooth(z, 125, 78)
    sock = fore * smooth(z + edge - 0.23 * (-y - 125), 59, 49)
    stocking = foot * smooth(
        y + 0.76 * z + edge * 2 + 7 * np.sin(x * 0.39 + z * 0.24), 181, 142
    )
    sole = smooth(z, 23, 11) * smooth(-nz, 0.16, 0.68)
    puff = tail * smooth(y + 0.17 * (z - 255) + edge * 0.45, 232, 236)
    # Each color transition follows the underlying region weights.
    color = np.tile(pigment("flank"), (len(x), 1))

    def paint(w, name):
        color[:] += w[:, None] * (pigment(name) - color)

    for w, name in [
        (belly, "belly"),
        (rump, "rump_patch"),
        (back * 0.62, "saddle"),
        (bib, "bib"),
        (face, "mask"),
        (inner, "inner_ear"),
        (tip * (0.38 + 0.62 * caramel), "ear_tip"),
        (sock, "sock"),
        (stocking, "sock"),
        (sole, "sock"),
        (puff, "tail_tip"),
    ]:
        paint(w, name)
    pale = np.maximum.reduce(
        [face, belly, rump, inner, stocking, sock, bib, puff, sole]
    )
    color *= np.array([1.03, 1.19, 1.49], "f") + pale[:, None] * np.array(
        [0.08, -0.09, -0.32], "f"
    )
    color *= (
        1
        + 0.09 * back[:, None]
        + 0.11 * fore[:, None]
        + 0.19 * rear[:, None]
        + 0.98 * rump[:, None]
        + 1.04 * belly[:, None]
    )
    color *= (
        1
        + 0.60 * inner[:, None]
        + 0.145 * bib[:, None]
        + 0.51 * tip[:, None]
        + 0.14 * tail[:, None]
    )
    # The original tongue and lining are embedded in the skin. Preserve the face masks.
    horn = (parts == 2).astype("f")
    edge_z = 346.5 + 0.009 * x * x + 0.000023 * x**4
    # Roll the bottom edge up into the corners of the tongue and lip.
    aperture = smooth(x, 19.6, 16.3)
    nose *= smooth(-y, 271.5, 277)
    tongue = (
        smooth(z - edge_z, -0.5, 0.85)
        * aperture
        * smooth(y, -215, -225)
        * smooth(z, 375, 372)
        * smooth(y, -258, -254)
    )
    oral = np.maximum(
        oral,
        smooth(z - edge_z, -0.6, 0.6)
        * aperture
        * smooth(z, 379, 375)
        * smooth(-y, 198, 204)
        * smooth(y, -255, -250),
    )
    lips = smooth(oral, 0.01, 0.52) * smooth(oral, 1.0, 0.7) * (1 - tongue)
    lips = np.maximum(
        lips,
        smooth(abs(z - edge_z), 1.45, 0.45) * smooth(x, 20, 16) * smooth(-y, 241, 248),
    )
    # Emphasize the curved smile just inside the rolled lower lip.
    corner = 18 + smooth(z, 352, 376) * 10
    smile = (
        smooth(abs(x - corner), 2.2, 0.25)
        * smooth(z, 352, 356)
        * smooth(z, 383, 377)
        * smooth(y, -251, -244)
        * smooth(y, -222, -232)
    )
    lips = np.maximum(lips, smile)
    # Follow the leading edge of the rolled jaw in side projection.
    roll_y = np.interp(
        z,
        [345, 350, 355, 360, 365, 370, 376, 379],
        [-253, -251, -248, -245, -242, -240, -238, -237],
    )
    roll_x = np.interp(
        z, [345, 350, 355, 360, 365, 370, 376, 379], [14, 19, 22, 25, 27, 29, 31, 30]
    )
    roll = (
        smooth(abs(x - roll_x), 7.0, 2.7)
        * smooth(abs(y - roll_y), 5.0, 2.5)
        * smooth(z, 345, 350)
        * smooth(z, 381, 376)
    )
    # Wrap the chocolate lip around the outer return of the jaw. The
    # forward edge alone is less than one pixel wide in a 1x profile.
    seam_y = np.interp(
        z,
        [345, 350, 355, 360, 365, 369, 372],
        [-254, -251, -248.3, -245.6, -243, -241, -240],
    )
    reach = 1.5 + 5.8 * smooth(z, 345, 353) * smooth(z, 371, 366)
    return_lip = smooth(y - seam_y, reach + 1.0, reach - 1.0) * smooth(
        y - seam_y, -3, -0.5
    )
    return_lip *= (
        smooth(z, 345, 352)
        * smooth(z, 372, 368)
        * smooth(x, 19, 24)
        * smooth(x, 40, 36)
    )
    lips = np.maximum.reduce([lips, roll, return_lip])
    hard = {
        "pads": pads(x, y, z, nz),
        "nose": nose,
        "tongue": tongue,
        "lining": oral * (1 - tongue),
        "lips": lips,
        "horn": horn,
    }
    for name, w in hard.items():
        paint(w, name)
    fields = dict(
        flank=(1 - ear) * (1 - head) * (1 - tail) * (1 - fore) * (1 - rear),
        saddle=back,
        belly=belly,
        rump_patch=rump,
        haunch=rear,
        foreleg=fore,
        hind_foot=foot,
        sock=sock,
        sole=sole,
        bib=bib,
        crown=crown,
        cheek=cheek,
        mask=face,
        muzzle=muzzle,
        outer_ear=ear * (1 - inner),
        ear_tip=tip,
        inner_ear=inner,
        tail_root=tail * (1 - puff),
        tail_tip=puff,
        **hard,
    )
    zone = np.zeros(len(x), "i")
    for i, name in enumerate(ZONES):
        zone[fields[name] > 0.5] = i
    # The face pattern and the cut are independent at the cheek and forehead.
    zone[(cheek > 0.35) & (ear < 0.5)] = ZONES.index("cheek")
    zone[(head > 0.5) & (face < 0.5) & (cheek <= 0.35)] = ZONES.index("crown")
    zone[close > 0.25] = ZONES.index("muzzle")
    for name, w in hard.items():
        zone[w > 0.025] = ZONES.index(name)
    # Direction fields prior to projection into the tangent plane.
    flow = np.stack((nx * 0.06, np.ones_like(z), -0.42 - 0.62 * smooth(z, 300, 195)), 1)

    def comb(w, a, b, c):
        flow[:] += w[:, None] * (
            np.stack(np.broadcast_arrays(a, b, c, z)[:3], 1) - flow
        )

    comb(fore, side * 0.17, -0.22, -1.0)
    hip = smooth(y, 29, 121) * smooth(z, 294, 161) * (1 - ear)
    comb(hip, side * 0.22, 0.38, -1.0)
    comb(foot + sock, side * 0.18, -1.0, -0.8)
    comb(bib, -sx / 58, -0.54, -1.3)
    comb(head, side * 0.7, 1.0, 0.65 * smooth(z, 404, 471) - 0.46)
    comb(cheek, side * 0.4, 0.52, -1.4)
    # Blend the rear crown across the center line into a single downward sweep.
    nape = head * smooth(y, -132, -71) * smooth(z, 324, 355)
    comb(nape, -sx / 96 + 0.12 * np.sin(z * 0.08), 0.36, -1.2)
    comb(muzzle, side * 0.88, 0.16, 0.28)
    comb(muzzle * smooth(z, 382, 374), side * 0.83, 0.35, -0.8)
    comb(crown, side * 0.55, 1.25, 0.62)
    comb(
        ear,
        side * (0.23 + 0.8 * smooth(z, 454, 531)),
        0.27,
        -1.0 + 0.95 * smooth(z, 468, 547),
    )
    comb(tail, sx, y - 226, z - 254)
    # Retain a small warm light return in the mouth.
    color *= 1 + 2.1 * hard["pads"][:, None]
    color += tongue[:, None] * np.array([0.38, 0.19, 0.125], "f")
    color *= 1 + 0.13 * nose[:, None] + 4.0 * hard["lining"][:, None]
    # Keep the grooves between toes from disappearing under adjoining long locks.
    front_band = fore * smooth(-y, 145, 182) * smooth(z, 46, 19)
    rear_band = foot * smooth(y, 95, 45) * smooth(z, 62, 42)
    groove = np.zeros_like(x)
    for band, centers in [(front_band, [33, 48, 63]), (rear_band, [93, 114, 134])]:
        for center in centers:
            dx = x - center
            groove = np.maximum(groove, band * smooth(abs(dx), 4.65, 0.65))
            flow[:, 0] += side * band * dx * np.exp(-0.066 * dx * dx) * 0.22
    color *= 1 - groove[:, None] * np.array([0.34, 0.47, 0.54], "f")
    color *= 1 + 0.30 * smooth(ny, 0.28, 0.88)[:, None]
    # Restore cream in the ventral and shaded zones under the studio key.
    away = smooth(0.68 * nx - 0.43 * ny + 0.72 * nz, 0.52, -0.32)
    color *= (
        1
        + 0.32 * away[:, None]
        + 0.04 * face[:, None]
        + 0.16 * bib[:, None]
        + 0.20 * sole[:, None]
    )
    color *= 1 + 0.085 * (1 - ear[:, None]) * (1 - horn[:, None])
    color *= 1 - 0.32 * hard["pads"][:, None] - 0.38 * lips[:, None]
    color *= 1 + 0.21 * stocking[:, None] - 0.17 * puff[:, None]
    color *= 1 + 0.28 * belly[:, None] + 0.20 * sole[:, None]
    # Sweep through the fold at the upper thigh. Its divergent normals otherwise part the coat.
    flank_band = (
        smooth(x, 49, 73)
        * smooth(y, 17, 57)
        * smooth(z, 135, 183)
        * smooth(z, 293, 245)
        * (1 - ear)
    )
    comb(flank_band, side * 0.2, 0.78, -0.92)
    # Caramel deepens toward the bottom and the pale velvet stays nearly white.
    fiber = (zone < len(GROOM))[:, None]
    color *= 1 + fiber * (
        (1 - pale[:, None]) * np.array([0.105, 0.18, 0.125], "f")
        + pale[:, None] * np.array([0.13, 0.20, 0.26], "f")
    )
    color *= 1 + inner[:, None] * np.array([0.12, 0.21, 0.32], "f")
    color *= 1 - (tip * caramel)[:, None] * np.array([0.49, 0.32, 0.10], "f")
    color *= 1 - 0.17 * hard["pads"][:, None]
    color *= 1 + 0.12 * sole[:, None]
    gains = np.ones((len(ZONES), 3), "f")
    for name, rgb in {
        "crown": (0.86, 0.78, 0.76),
        "bib": (1.35, 1.49, 1.51),
        "foreleg": (1.08, 1.14, 1.33),
        "ear_tip": (0.91, 0.77, 0.60),
        "outer_ear": (0.96, 0.97, 1.03),
        "haunch": (1.055, 0.96, 1.1),
        "flank": (1.06, 0.98, 1.11),
        "mask": (0.96, 0.94, 0.92),
        "inner_ear": (0.89, 0.83, 0.77),
        "cheek": (1.21, 1.22, 1.22),
        "tail_tip": (0.89, 0.92, 0.94),
        "tongue": (1.18, 1.26, 1.27),
        "tail_root": (0.98, 0.87, 1.02),
        "pads": (0.225, 0.205, 0.165),
        "sock": (1.04, 1.09, 1.09),
        "muzzle": (0.95, 0.91, 0.86),
        "lining": (1.5, 1.6, 1.5),
    }.items():
        gains[ZONES.index(name)] = rgb
    # Preserve warm reds in the shadow-facing down and the rear view.
    gold = (1 - pale) * (zone < len(GROOM))
    color *= 1 + (away * gold)[:, None] * np.array([0.25, 0.015, 0.07], "f")
    color *= gains[zone]
    # Gently streak the value across the comb. Keep one persistent pattern in rest space.
    across = np.where(
        (fore + rear + ear + head) > 0.5, sx + 0.24 * y - 0.08 * z, z + 0.18 * sx
    )
    streak = np.sin(1.39 * across + 1.14 * np.sin(0.22 * across) + 0.13 * z + 0.08 * y)
    color *= 1 + 0.04 * streak[:, None] * fiber
    # Keep the light piping narrow. The medial ear is in the head's shadow.
    color *= (
        1 + inner[:, None] * (0.56 * smooth(-nx * side, 0.18, 0.83) - 0.15)[:, None]
    )
    color *= 1 + (fore * gold)[:, None] * np.array([0.18, 0.22, 0.26], "f")
    color *= 1 + 0.23 * (bib * away)[:, None] * np.array([1.2, 1.0, 0.9], "f")
    color *= 1 + 0.18 * (pale * away * smooth(ny, 0.3, -0.5))[:, None]
    color *= 1 - 0.24 * (sock * smooth(ny, 0.3, 0.85))[:, None]
    color *= 1 + (rear * gold)[:, None] * np.array([0, 0.075, 0.12], "f")
    # Preserve detail on forward-facing ivory while keeping the shaded fold warm.
    color *= 1 - (zone == ZONES.index("mask"))[:, None] * np.array(
        [0.115, 0.035, 0.005], "f"
    )
    color *= 1 - inner[:, None] * np.array([0.105, 0.035, -0.04], "f")
    color *= 1 + inner[:, None] * smooth(-nx * side, 0.63, 0.95)[:, None] * np.array(
        [0.34, 0.41, 0.47], "f"
    )
    color *= 1 + 0.04 * bib[:, None]
    color *= 1 + (gold * smooth(ny, 0.2, 0.9))[:, None] * np.array(
        [-0.10, 0.07, 0.09], "f"
    )
    color *= 1 + (zone == ZONES.index("flank"))[:, None] * np.array(
        [0.021, 0.071, 0.102], "f"
    )
    # Leg-specific color boosts pushed green too high under the key. Ease
    # the correction through the wrist, hock and shaded stifle.
    color *= 1 + (fore * gold)[:, None] * np.array([0.038, -0.131, -0.123], "f")
    color *= 1 + (rear * gold)[:, None] * np.array([-0.053, -0.078, -0.022], "f")
    color *= 1 + (foot * gold)[:, None] * np.array([0.064, 0.014, 0.094], "f")
    color *= 1 + (away * (zone == ZONES.index("flank")))[:, None] * np.array(
        [0.073, 0.395, 0.19], "f"
    )
    color *= 1 + (zone == ZONES.index("belly"))[:, None] * np.array(
        [0.21, 0.55, 0.85], "f"
    )
    color *= 1 + (zone == ZONES.index("crown"))[:, None] * np.array(
        [0.18, 0.20, 0.12], "f"
    )
    color *= 1 + nose[:, None] * np.array([0.63, 0.65, 1.0], "f")
    color *= 1 + tongue[:, None] * np.array([0.10, 0.10, 0.19], "f")
    color *= 1 + (stocking * foot)[:, None] * np.array([0.14, 0.20, 0.28], "f")
    color *= 1 + ((zone == ZONES.index("flank")) * smooth(nx, 0.36, -0.12))[
        :, None
    ] * np.array([-0.135, 0.173, -0.018], "f")
    # Gold on the shaded side blends into the pale short fur behind the ruff.
    flank = zone == ZONES.index("flank")
    low = flank * smooth(z, 188, 150) * smooth(x, 62, 36) * smooth(y, 42, -28)
    color[flank, 1] = np.minimum(color[flank, 1], 0.86 * color[flank, 0])
    color += low[:, None] * (np.array([2.45, 1.85, 1.28], "f") - color)
    return fields, zone, color, flow, eye
