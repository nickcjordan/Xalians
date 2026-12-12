"""Remove fibers crossing rigged lips or eyelids before attaching the groom."""

import bpy
import numpy as np

from surface.binding import array
from surface.coat import ZONES, unit


def frame(vertices, ids):
    a, b, c = vertices[ids].transpose(1, 0, 2)
    axis = unit(b - a)
    n = unit(np.cross(axis, c - a))
    return np.stack([axis, np.cross(n, axis), n], axis=1)


def pile_samples(rig_path, clips):
    """Sample V5 skin folds in a disposable copy. Reopen the clean rig afterward."""
    from surface.clip_frames import attach, world

    bpy.ops.wm.open_mainfile(filepath=str(rig_path))
    sc = bpy.context.scene
    rig, body = sc.objects["rig"], sc.objects["body"]
    actions = attach(sc, clips, None, False)
    poses = {}
    for name, number in (
        ("idle", 1), ("evade", 7), ("emote.cheer", 13), ("faint", 33),
        *(("evade", i) for i in (3, 4, 5, 6, 11, 12)),
        *(("emote.yawn", i) for i in (12, 13, 14, 16, 17, 44, 45)),
        ("emote.happy", 4), ("emote.happy", 36), ("emote.cheer", 30),
        ("sig.empathic-steadying", 22), ("emote.yawn", 28), ("act.heavy", 15),
        ("act.heavy", 16), ("act.heavy", 17), ("idle", 25), ("emote.happy", 10),
    ):
        rig.animation_data.action = actions[name]
        sc.frame_set(number)
        bpy.context.view_layer.update()
        skin = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        poses[f"{name}@{number}"] = world(skin, array(skin.data.vertices, "co")) * 1000
    return poses


def fold_limits(curves, vertices, triangles, *, first=False):
    """Limit curves entering and exiting the opposing skin. At the tail trim on entry."""
    from mathutils.bvhtree import BVHTree

    ids, local = np.unique(triangles, return_inverse=True)
    coords = vertices[ids]
    tree = BVHTree.FromPolygons(
        coords.tolist(), local.reshape(-1, 3).tolist(), all_triangles=True
    )
    overlaps = (
        (curves.max(axis=1) >= coords.min(axis=0))
        & (curves.min(axis=1) <= coords.max(axis=0))
    ).all(axis=1)
    selected = np.flatnonzero(overlaps)
    directions = np.diff(curves[selected], axis=1)
    lengths = np.linalg.norm(directions, axis=2)
    for i, delta, spans in zip(selected, directions, lengths):
        entry = None
        for j, (vec, span) in enumerate(zip(delta, spans)):
            if not span:
                continue
            p = curves[i, j]
            distance = tree.ray_cast(p, vec, float(span))[3]
            if distance is None:
                continue
            if entry is not None:
                yield i, entry
                break
            entry = max(.005, j + (distance - .6) / span)
            if first:
                yield i, entry
                break
            advance = distance + .01
            if advance < span and tree.ray_cast(
                p + vec * (advance / span), vec, float(span - advance)
            )[0] is not None:
                yield i, entry
                break


def trim_crest(poses, mesh, v, zid, ids, weights, points, crest):
    """Clear the horn base and the sweep of the lifting pinnae."""
    from surface.pile import checks_fold, truncate
    from surface.strands import point_counts

    triangles = array(mesh.loop_triangles, "vertices", 3, "i")
    horn = triangles[(zid[triangles] == ZONES.index("horn")).all(1)]
    ears = np.isin(zid, [ZONES.index(k) for k in ("outer_ear", "ear_tip", "inner_ear")])
    ear = triangles[ears[triangles].all(1)]
    verts = ids[crest]
    samples = poses or {"rest": v}
    counts = {"curves": len(crest)}
    for name, faces in (("horn", horn), ("ear", ear)):
        offsets = points[crest] - points[crest, :1]
        local = np.einsum("ijk,ilk->ijl", offsets, frame(v, verts))
        short = point_counts(points[crest]) == 3
        end = np.full(len(crest), 4, "f")
        for key, skin in samples.items():
            if not checks_fold(key, name):
                continue
            root = np.einsum("ij,ijk->ik", weights[crest], skin[verts])
            curves = root[:, None] + np.einsum("ijk,ikl->ijl", local, frame(skin, verts))
            curves[short, 1::2] = (curves[short, :4:2] + curves[short, 2:5:2]) * .5
            for i, stop in fold_limits(curves, skin, faces, first=name == "horn"):
                end[i] = min(end[i], stop)
        cut = end < 4
        points[crest[cut]] = truncate(points[crest[cut]], end[cut])
        counts[name] = int(cut.sum())
    print("Crest trim", counts, flush=True)
    return counts


def trim_folds(poses, mesh, v, zid, ids, weights, zones, points):
    """Trim in rest space, preserving every root and the existing binding."""
    from surface.pile import checks_fold, eligible, truncate
    from surface.strands import point_counts

    tri = array(mesh.loop_triangles, "vertices", 3, "i")
    _, y, z = points[:, 0].T

    def region(names):
        return np.isin(zid, [ZONES.index(name) for name in names])

    folds = [
        ("oral", np.isin(zones, [ZONES.index(k) for k in ("mask", "muzzle", "cheek")])
         & (y < -165) & (z > 301) & (z < 404), region(["lips", "tongue", "lining"])),
        ("elbow", (zones <= ZONES.index("belly")) & (y < 0) & (z < 245),
         region(["foreleg"])),
        ("chest", (zones == ZONES.index("foreleg")) & (z > 116),
         region(["flank", "belly", "bib"])),
        ("knee", (zones <= ZONES.index("rump_patch")) & (y > 0) & (z < 205),
         region(["haunch"])),
        ("heel", (zones == ZONES.index("haunch")) & (z > 130), region(["hind_foot"])),
        ("wrist", (zones == ZONES.index("foreleg")) & (z > 81), region(["sock"])),
        ("neck", (zones == ZONES.index("bib")) & (z > 255), region(["mask", "muzzle"])),
        ("ear", eligible(zones) & (z > 112) & (abs(points[:, 0, 0]) > 18),
         region(["outer_ear", "ear_tip", "inner_ear"])),
        # The back edge of the hanging ear can also graze the shoulder
        # as it lifts. Clip the return crossing in the other direction.
        ("fringe", np.isin(zones, [ZONES.index("outer_ear"), ZONES.index("ear_tip")])
         & (z < 435), zid <= ZONES.index("foreleg")),
        ("tail", zones >= ZONES.index("tail_root"),
         region(["flank", "saddle", "rump_patch", "haunch"]) & (v[:, 1] > 165)),
    ]
    counts = {}
    for label, source, target in folds:
        idx = np.flatnonzero(source)
        faces = tri[target[tri].all(1)]
        verts = ids[idx]
        offsets = points[idx] - points[idx, :1]
        local = np.einsum("ijk,ilk->ijl", offsets, frame(v, verts))
        short = point_counts(points[idx]) == 3
        end = np.full(len(idx), 4, "f")
        for key, skin in poses.items():
            if not checks_fold(key, label):
                continue
            root = np.einsum("ij,ijk->ik", weights[idx], skin[verts])
            curves = root[:, None] + np.einsum("ijk,ikl->ijl", local, frame(skin, verts))
            curves[:, :, 2] = np.maximum(.3, curves[:, :, 2])
            curves[short, 1::2] = (curves[short, :4:2] + curves[short, 2:5:2]) * .5
            for i, stop in fold_limits(curves, skin, faces, first=label in ("tail", "oral")):
                end[i] = min(end[i], stop)
        cut = end < 4
        if label == "oral":
            counts["oral_roots_mm"] = points[idx[cut], 0].tolist()
        points[idx[cut]] = truncate(points[idx[cut]], end[cut])
        counts[label] = int(cut.sum())
        print("Fold trim", label, counts[label], flush=True)
    return counts


def clearance(sc, v, indices, weights, zone, points, *, pile=False):
    # Evaluate the native controls transiently, without keyframes or geometry edits.
    rig = sc.objects["rig"]
    body = sc.objects["body"]
    saved = {k: rig[k] for k in ["mouth", "blink"]}
    keep = np.ones(len(zone), bool)
    near = np.arange(len(zone)) if pile else np.flatnonzero(
        np.isin(zone, [ZONES.index(k) for k in ["muzzle", "mask", "cheek"]])
    )
    ids = indices[near]
    local = np.einsum(
        "ijk,ilk->ijl", (points[near] - points[near, :1]) * 0.001, frame(v, ids)
    )
    if pile:
        from surface.strands import point_counts

        short = point_counts(points[near]) == 3
        local[short, 1::2] = (local[short, :4:2] + local[short, 2:5:2]) * .5
    oral = oral_triangles(body.data)
    try:
        poses = [
            (0, 0),
            (-1, 0.25),
            (0.5, 0.5),
            (0.85, 0.75),
            (1, 0.9571),
            (1, 1),
            (0, 1),
        ]
        if pile:
            poses.extend((m, b) for m in (1, 0, -0.25, -0.5, -1)
                         for b in (0, 1) if (m, b) not in poses)
        for mouth, blink in poses:
            controls(sc, mouth=mouth, blink=blink)
            dg = bpy.context.evaluated_depsgraph_get()
            skin = array(body.evaluated_get(dg).data.vertices, "co")
            root = np.einsum("ij,ijk->ik", weights[near], skin[ids])
            face = root[:, None] + np.einsum("ijk,ikl->ijl", local, frame(skin, ids))
            keep[near[crossing_ids(face, skin, oral)]] = False
            if pile:
                for name in ("eye-left", "eye-right"):
                    eye = sc.objects[name].evaluated_get(dg)
                    center = np.array(eye.matrix_world.translation, "f")
                    # Closest point on each stored segment to the sphere.
                    d = np.diff(face, axis=1)
                    q = center - face[:, :-1]
                    t = (q*d).sum(2) / np.maximum(1e-15, (d*d).sum(2))
                    dist = np.linalg.norm(q - np.clip(t, 0, 1)[:, :, None] * d, axis=2)
                    keep[near[(dist < .03865).any(axis=1)]] = False
            for obj in sc.objects:
                if not obj.get("lidRig"):
                    continue
                lid = obj.evaluated_get(dg)
                vtx = array(lid.data.vertices, "co")
                mat = np.asarray(lid.matrix_world)
                verts = vtx @ mat[:3, :3].T + mat[:3, 3]
                tri = array(lid.data.loop_triangles, "vertices", 3, "i")
                keep[
                    near[crossing_ids(face, verts, tri, 0.00016 if blink > 0.9 else 0)]
                ] = False
            print("Expression clearance", mouth, blink, int((~keep).sum()), flush=True)
    finally:
        controls(sc, **saved)
    return keep


def controls(sc, **kw):
    rig = sc.objects["rig"]
    for k, value in kw.items():
        rig[k] = float(value)
    rig.update_tag()
    sc.frame_set(sc.frame_current, subframe=sc.frame_subframe)
    bpy.context.view_layer.update()


def oral_triangles(mesh):
    zones = array(mesh.attributes["coat_zone"].data, "value", 1, "i")
    regions = [ZONES.index(k) for k in ("lips", "tongue", "lining")]
    tris = array(mesh.loop_triangles, "vertices", 3, "i")
    return tris[np.isin(zones, regions)[tris].all(axis=1)]


def crossing_ids(curves, vertices, triangles, margin=0):
    """Test trimmed strand centerlines against evaluated mouth and eyelid surfaces."""
    from mathutils.bvhtree import BVHTree

    ids, local = np.unique(triangles, return_inverse=True)
    coords = vertices[ids]
    tree = BVHTree.FromPolygons(
        coords.tolist(), local.reshape(-1, 3).tolist(), all_triangles=True
    )
    overlaps = (
        (curves.max(axis=1) >= coords.min(axis=0))
        & (curves.min(axis=1) <= coords.max(axis=0))
    ).all(axis=1)
    segments = curves[overlaps]
    delta = np.diff(segments, axis=1)
    lengths = np.linalg.norm(delta, axis=-1)
    crossed = []
    for idx, (curve, directions, lens) in enumerate(zip(segments, delta, lengths)):
        if margin and any(tree.find_nearest(pt, margin)[0] is not None for pt in curve):
            crossed.append(idx)
            continue
        for pos, direction, distance in zip(curve, directions, lens):
            if (
                distance
                and tree.ray_cast(pos, direction, float(distance))[0] is not None
            ):
                crossed.append(idx)
                break
    return np.flatnonzero(overlaps)[crossed]
