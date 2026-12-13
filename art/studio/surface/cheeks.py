"""Optional local groom on the finished V39 double coat. Distances in mm."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.coat import ZONES, smooth, unit


def fields(p, n, zones):
    """Blend across the cut boundary. Preserve the eye ring and lip roll."""
    sx, y, z = p.T
    x = abs(sx)
    eye = np.sqrt((x - 40.607)**2 + (y + 206.4)**2 + (z - 435.8)**2)
    cheek = zones == ZONES.index("cheek")
    mask = zones == ZONES.index("mask")
    chin = zones == ZONES.index("muzzle")
    side = smooth(x, 40, 60) * smooth(y, -246, -220)
    side *= smooth(eye, 48, 62)
    # Continue the side cut over the mask edge and under the jaw. The
    # throat behind it carries its own long pile and stays at full depth.
    edge = mask * smooth(z, 451, 419) * smooth(x, 47, 62)
    jaw = smooth(z, 358, 339) * smooth(y, -266, -243) * smooth(y, -184, -208)
    jaw *= smooth(n[:, 2], .05, -.51) * (mask | chin)
    lower = smooth(z, 369, 355) * smooth(z, 323, 342) * smooth(x, 17, 40)
    lower *= smooth(y, -252, -224) * smooth(y, -125, -160)
    lower *= smooth(n[:, 0] * np.sign(sx), .02, .40) * (mask | chin | cheek)
    weight = np.maximum.reduce([jaw, lower, side * np.maximum(cheek, edge)])
    # Leave the entire original corner undisturbed, including its fine
    # unpainted border that can project over the smile when the head tilts.
    corner = smooth(z, 350, 367) * smooth(y, -215, -236) * smooth(x, 68, 53)
    weight *= 1 - corner
    weight = np.where(weight < .015, 0, weight)
    fullness = smooth(eye, 48, 86) * smooth(x, 44, 70) * smooth(y, -246, -205)
    fullness *= smooth(z, 449, 400) * smooth(z, 335, 376)
    return weight, fullness, jaw, lower


def sweep(p, n, zones, original, style, seed=654):
    """Lay a curved nap along the skull and taper it into the jaw."""
    if style == "original":
        return original.copy()
    weight, full, jaw, lower = fields(p, n, zones)
    sx, y, z = p.T
    side = np.sign(sx)
    noise = np.random.default_rng([seed, 731]).uniform(-1, 1, p.shape).astype("f")
    if style == "smooth":
        reach, rise, drop = 8, 3, .08
    elif style == "swept":
        reach, rise, drop = 14, 10, .32
    elif style == "round":
        reach, rise, drop = 16, 27, .48
    else:
        raise ValueError(style)
    # Tuck the lower half inward. The underside points into the throat.
    roll = smooth(z, 393, 345)
    direction = np.column_stack((side * (.16 - .58 * roll), np.ones_like(y),
                                 -drop * (1 - roll)))
    direction += .09 * noise
    tangent = unit(direction - (direction * n).sum(1)[:, None] * n)
    run = (4 + (reach - 4) * full) * (1 + .095 * noise[:, 0])
    lift = (2 + (rise - 2) * full + 1.7 * jaw) * (1 + .12 * noise[:, 1])
    t = np.linspace(.25, 1, 4, dtype="f")[None, :, None]
    path = (n * lift[:, None])[:, None] * (t + .62*t*(1-t))
    path += (tangent * run[:, None])[:, None] * (t - .39*t*(1-t))
    # Round off the concavity below the smile. Fan out the hair at the
    # base of the cheek so the jaw meets it from below, even in profile.
    cheek = zones == ZONES.index("cheek")
    base = cheek * smooth(z, 397, 366) * smooth(y, -242, -212)
    base *= smooth(y, -111, -153)
    curve = np.maximum(lower, base)
    width = {"smooth": 6, "swept": 14, "round": 20}[style]
    # Follow a single lower contour across the break between the narrow
    # mandible and broad upper cheek, tapering back to the chin in front.
    level = 325 + .009 * (abs(sx) - 22)**2 + 6*smooth(y, -183, -128)
    fan = np.column_stack((side * (width + 1.2 * noise[:, 0]),
                           7 + noise[:, 1], np.maximum(-22, level - z) + 1.5 * noise[:, 2]))
    bent = fan[:, None]*t + (n*5)[:, None]*t*(1-t)
    path += curve[:, None, None] * (bent - path)
    # Keep the narrow wedge under the ear covered when the face turns.
    rear = cheek * smooth(y, -147, -103) * smooth(z, 427, 402)
    rear *= smooth(z, 349, 374)
    # Turn the back edge around the skull. The extra reach is along
    # the head, with the tips contained inside its rounded silhouette.
    seam = smooth(z, 404, 380) * smooth(y, -122, -93)
    length = 29 + 5 * noise[:, 1] + 9 * seam
    dx = np.minimum(18 + 3 * noise[:, 0] + 6 * seam, 94 - abs(sx))
    dz = np.maximum(347 - z, -20 + 4*noise[:, 2] - 5 * seam)
    back = np.column_stack((side*dx, length, dz))
    backing = back[:, None]*t + (n*8)[:, None]*t*(1-t)
    path += rear[:, None, None]*(backing - path)
    if style == "smooth":
        # A short, continuous sweep up toward the base of the ear.
        turn = cheek * smooth(z, 338, 367) * smooth(z, 411, 379)
        turn *= smooth(y, -242, -199)
        incline = smooth(y, -207, -121)
        edge = np.column_stack((side * (3 + noise[:, 0]), 10 + 2*noise[:, 1],
                                -6 + 8*incline + noise[:, 2]))
        contour = edge[:, None]*t + (n*6)[:, None]*t*(1-t)
        path += turn[:, None, None] * (1 - rear[:, None, None]) * (contour - path)
        path[:, :, 2] += (rear * 7)[:, None] * t[:, :, 0]
    elif style == "round":
        # Fan the upper cheek outward, then roll the tips back inward
        # above the jaw. Keep the ear pocket clear behind the fan.
        shell = smooth(y, -236, -189) * smooth(y, -102, -157)
        shell *= smooth(z, 347, 374) * smooth(z, 421, 396) * cheek
        shape = np.column_stack((side * (31 + 2*noise[:, 0]), 8 + noise[:, 1],
                                 -17 + 3*noise[:, 2]))
        arc = shape[:, None]*t + (n*21)[:, None]*t*(1-t)
        path += shell[:, None, None] * (arc - path)
    elif style == "swept":
        # Four uneven fans, each gathered only at the tips. Leave a
        # continuous layer of loose fur between the converging groups.
        guides = np.array([[-194, 365], [-175, 379], [-158, 394], [-144, 408]], "f")
        dist = np.linalg.norm((p[:, None, 1:] - guides) / [16, 12], axis=2)
        k = dist.argmin(1)
        gather = smooth(dist.min(1), 1.35, .54) * (noise[:, 2] > -.59)
        gather *= cheek * smooth(abs(sx), 48, 69)
        ends = np.array([[-173, 346], [-149, 363], [-130, 382], [-120, 397]], "f")
        tip = ends[k] - p[:, 1:] - path[:, -1, 1:]
        path[:, :, 1:] += (gather[:, None] * tip)[:, None] * smooth(t, .44, 1)
        outward = np.array([80, 101, 112, 108], "f")[k] - abs(sx) - side * path[:, -1, 0]
        path[:, :, 0] += (side * gather * outward)[:, None] * t[:, :, 0]**2
    target = p[:, None] + path
    result = original.copy()
    result[:, 1:] += weight[:, None, None] * (target - original[:, 1:])
    return result


def cream_edge(p, zones, color, cream):
    """Warm existing ivory and wrap the temple gold around the cheek."""
    sx, y, z = p.T
    x = abs(sx)
    cheek = zones == ZONES.index("cheek")
    mask = zones == ZONES.index("mask")
    pale = np.where(cheek, smooth(z, 346, 369), mask * smooth(z, 388, 403))
    eye = np.sqrt((x - 40.607)**2 + (y + 206.4)**2 + (z - 435.8)**2)
    warmth = pale * cream * smooth(y, -255, -209) * smooth(eye, 46, 71)
    rgb = color.copy()
    rgb[:, :3] *= 1 - warmth[:, None] * [.015, .118, .234]
    # Offset the color boundary forward to allow for the backward nap.
    # Broader, angled cream points sit over a softer gold underlayer.
    phase = z + .35*(y+150) + .001*(z-400)**2
    fringe = np.interp(phase, [345, 358, 365, 375, 381, 399, 405, 427, 434, 453, 464],
                       [-6, 9, -4, 13, -4, 10, -6, 7, -2, 5, 0])
    border = -155 + 10*smooth(z, 450, 390) - 36*smooth(z, 391, 347)
    amount = smooth(y - border - fringe, -10, 9) * smooth(x, 47, 68)
    amount *= (cheek | mask) * smooth(z, 482, 448) * smooth(z, 341, 363)
    amount *= np.where(cheek, 1, cream)
    gold = np.array([1.48, .825, .287], "f")
    rgb[:, :3] += amount[:, None] * (gold - rgb[:, :3])
    tint = np.ones_like(rgb)
    tint[:, :3] -= warmth[:, None] * [.015, .062, .15]
    tint[:, :3] += amount[:, None] * ([.83, .55, .24] - tint[:, :3])
    return rgb, cream * (1 - amount), tint


def temple(p, zones, extent, tips=None):
    """Wrap crown pigment around the cheek, with gold tips over light roots."""
    sx, y, z = p.T
    x = abs(sx)
    cheek = zones == ZONES.index("cheek")
    mask = zones == ZONES.index("mask")
    limit = (cheek | mask) * smooth(x, 18, 49) * smooth(z, 487, 460)
    limit *= smooth(y, -233, -206) * smooth(z, 317, 332)
    # On a turned head the narrow mandible shows underneath the cheek.
    # Carry the light chin out to meet the front of the cheek there.
    limit *= 1 - smooth(x, 76, 49) * smooth(y, -165, -207) * smooth(z, 399, 371)
    eye = np.sqrt((x - 40.607)**2 + (y + 206.4)**2 + (z - 435.8)**2)
    limit *= smooth(eye, 43, 53)
    if extent == "mid":
        if tips is None:
            raise ValueError("Mid needs the saved tips of the finished groom")

        # Use the saved tips to follow the visible surface. A boundary
        # painted at the roots alone would travel backward with the nap.
        def edge(y, z):
            fringe = np.interp(z, [338, 353, 359, 373, 380, 393, 398, 412, 419, 437],
                               [0, 6, -12, 7, -13, 7, -12, 6, -8, 0])
            return y + 153 - fringe + 26 * smooth(z, 349, 331)

        root = smooth(edge(y, z), -1, 7)
        end = smooth(edge(tips[:, 1], tips[:, 2]), -6, 2)
        # Keep the gold against the ear and down the side of the neck.
        near_root, near_tip = temple(p, zones, "near")
        front = smooth(z, 341, 357) * smooth(y, -112, -137)
        return ((1 - front) * near_root + front * limit * root,
                (1 - front) * near_tip + front * limit * np.maximum(root, end))
    # Behind the exposed eye the rear contour curves toward the jaw.
    # Anticipate the swept-back nap below the temple.
    edge_y = {"near": -158, "far": -104}[extent]
    border = edge_y - 48 * smooth(z, 441, 388) - 31 * smooth(z, 396, 347)
    if extent == "far":
        # The wider mask still needs to turn forward under the cheek.
        border -= 40 * smooth(z, 431, 356)
    phase = z + .46 * (y + 160) + .075 * (x - 70)
    fringe = np.interp(phase, [318, 336, 356, 362, 377, 388, 395, 415, 422, 444, 451, 480],
                       [0, -4, 7, -5, 10, 1, -9, 9, -5, 6, -3, 0])
    distance = y - border - fringe
    return limit * smooth(distance, 0, 13), limit * smooth(distance, -15, 0)


def soften(p):
    """Lift the shaded fold to either side of the narrow mandible."""
    sx, y, z = p.T
    x = abs(sx)
    band = smooth(x, 14, 31) * smooth(x, 64, 42)
    band *= smooth(z, 316, 339) * smooth(z, 378, 357)
    return band * smooth(y, -269, -241) * smooth(y, -178, -212)


def gold_layer(g, data, ids, weights, gold, lobe):
    """Use the existing gold hair branch in place of the pale diffuse mix."""
    from surface.binding import attr

    for key, values in zip(("gold_root", "gold_tip"), weights):
        field = np.zeros(len(data.curves), "f")
        field[ids] = values
        attr(data, key, field, "FLOAT", "CURVE")
    tip = g.node("MapRange", Value=g.node("HairInfo").outputs["Intercept"],
                 From_Min=.31, From_Max=.84, To_Min=0, To_Max=1).outputs[0]
    root = g.attribute("gold_root", "Fac")
    delta = g.math("SUBTRACT", g.attribute("gold_tip", "Fac"), root)
    amount = g.math("ADD", root, g.math("MULTIPLY", delta, tip))
    original, = [n for n in g.tree.nodes if n.type == "ATTRIBUTE"
                 and n.attribute_name == "coat_color"]
    socket = original.outputs["Color"]
    targets = [link.to_socket for link in socket.links]
    color = g.mix(amount, socket, tuple(gold))
    for target in targets:
        g.put(target, color)
    velvet = lobe.outputs[0].links[0].to_node
    fac = velvet.inputs[0]
    g.put(fac, g.math("MULTIPLY", fac.links[0].from_socket, g.math("SUBTRACT", 1, amount)))


def tint_velvet(data, ids, tint, weights=None, gold=None):
    """The ivory diffuse lobe has its own color independent of coat_color."""
    from surface.binding import attr
    from surface.materials import Graph

    g = Graph.existing(data.materials[0])
    lobe, = [node for node in g.tree.nodes if node.type == "BSDF_DIFFUSE"
             and node.inputs["Normal"].is_linked and node.inputs["Roughness"].default_value == 0]
    colors = np.ones((len(data.curves), 4), "f")
    colors[ids] = tint
    attr(data, "face_tint", colors, "FLOAT_COLOR", "CURVE")
    socket = lobe.inputs["Color"]
    mul = g.node("MixRGB", Fac=1.0)
    mul.blend_type = "MULTIPLY"
    g.put(mul.inputs[1], socket.links[0].from_socket)
    g.put(mul.inputs[2], g.attribute("face_tint"))
    g.put(socket, mul.outputs[0])
    if weights is not None:
        gold_layer(g, data, ids, weights, gold, lobe)
    g.finish(g.output.inputs[0].links[0].from_socket)


def apply(scene, groom, style="original", warm=False, extent=None, soft_chin=False):
    """Edit packed curves in place, retaining all roots and original sampling."""
    if style == "original" and not (warm or extent or soft_chin):
        return
    from surface.binding import array, attr
    from surface.strands import unpack

    data = scene.objects["Hypnopet coat"].data
    mesh = scene.objects["body"].data

    def field(name, dtype="f"):
        return array(data.attributes[name].data, "value", 1, dtype)

    zone = field("zone", "i")
    count = field("point_count", "i")
    positions = array(data.attributes["position"].data, "vector")
    ids = np.flatnonzero(np.isin(zone, [ZONES.index(k) for k in ("cheek", "mask", "muzzle")]))
    packed = np.repeat(np.isin(np.arange(len(zone)), ids), count)
    points = unpack(positions[packed], count[ids]) * 1000
    p = points[:, 0]
    zones = zone[ids]
    record = dict(shape=style, cream_edge=warm)
    if style != "original":
        vertices = np.column_stack([field("vertex_" + k, "i")[ids] for k in "abc"])
        weights = np.column_stack([field("weight_" + k)[ids] for k in "abc"])
        normal = unit(np.einsum("ij,ijk->ik", weights, array(mesh.vertices, "normal")[vertices]))
        new = sweep(p, normal, zones, points, style, groom["seed"])
        changed = (new != points).any(axis=(1, 2))
        record["reshaped"] = int(changed.sum())
        stored = (np.arange(5) % 2 == 0) | (count[ids, None] == 5)
        write = changed[:, None] & stored & (np.arange(5) > 0)
        index = np.flatnonzero(packed)[write[stored]]
        positions[index] = new[write] * .001
        attr(data, "position", positions, "FLOAT_VECTOR")
        a, b, c = array(mesh.vertices, "co")[vertices].transpose(1, 0, 2) * 1000
        tangent = unit(b-a)
        face = unit(np.cross(tangent, c-a))
        delta = (new - p[:, None]) * .001
        for key, axis in zip("xyz", (tangent, np.cross(face, tangent), face)):
            name = "offset_" + key
            offsets = field(name)
            offsets[index] = np.einsum("ijk,ik->ij", delta, axis)[write]
            attr(data, name, offsets)
        saved = unpack(positions[packed], count[ids]) * 1000
        arc = np.linalg.norm(np.diff(saved, axis=1), axis=2).sum(1)
        lift = (normal * (saved[:, -1] - p)).sum(1)
        for j in np.unique(zones):
            mask = zones == j
            groom["regions"][ZONES[j]].update(length=float(arc[mask].mean()), lift=float(lift[mask].mean()))
    if warm or extent or soft_chin:
        color = array(data.attributes["coat_color"].data, "color", 4)
        cream = field("cream_fraction")
        tint = np.ones((len(ids), 4), "f")
        weights = gold = None
        protected = (field("smile_band")[ids] > 0) | (field("inner_lip")[ids] > 0)
        if extent:
            crown = (zone == ZONES.index("crown")) & (cream < .03)
            gold = np.median(color[crown], axis=0)
            tips = points[:, -1] if style == "original" else saved[:, -1]
            weights = temple(p, zones, extent, tips)
            for w in weights:
                w[protected] = 0
            pale = (zones != ZONES.index("muzzle")) * cream[ids] * ~protected
            pale *= smooth(p[:, 2], 335, 376)
            tint[:, :3] -= pale[:, None] * [.02, .075, .18]
            record.update(temple=extent, crown_color=gold.tolist(),
                          gold_strands=int((weights[1] > 0).sum()))
        elif warm:
            color[ids], cream[ids], tint = cream_edge(p, zones, color[ids], cream[ids])
            attr(data, "coat_color", color, "FLOAT_COLOR", "CURVE")
            attr(data, "cream_fraction", cream, "FLOAT", "CURVE")
        if soft_chin:
            tint[:, :3] *= 1 + (1.05 * soften(p) * ~protected)[:, None]
            record["soft_chin"] = True
        tint_velvet(data, ids, tint, weights, gold)
    groom["face_groom"] = record
    data.update_tag()


if __name__ == "__main__":
    import bpy

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cheeks", choices=("original", "smooth", "swept", "round"), default="original")
    pigment = parser.add_mutually_exclusive_group()
    pigment.add_argument("--cream-edge", action="store_true")
    pigment.add_argument("--temple", choices=("near", "mid", "far"))
    parser.add_argument("--soft-chin", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    target = args.output / "furred.blend"
    if target.exists():
        raise FileExistsError(target)
    groom = json.loads((args.source / "groom.json").read_text())
    args.output.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.open_mainfile(filepath=str(args.source / "furred.blend"))
    apply(bpy.context.scene, groom, args.cheeks, args.cream_edge, args.temple, args.soft_chin)
    (args.output / "groom.json").write_text(json.dumps(groom, indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
