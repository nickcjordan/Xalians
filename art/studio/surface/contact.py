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


def clearance(sc, v, indices, weights, zone, points):
    # Evaluate the native controls transiently, without keyframes or geometry edits.
    rig = sc.objects["rig"]
    body = sc.objects["body"]
    saved = {k: rig[k] for k in ["mouth", "blink"]}
    keep = np.ones(len(zone), bool)
    near = np.flatnonzero(
        np.isin(zone, [ZONES.index(k) for k in ["muzzle", "mask", "cheek"]])
    )
    ids = indices[near]
    local = np.einsum(
        "ijk,ilk->ijl", (points[near] - points[near, :1]) * 0.001, frame(v, ids)
    )
    oral = oral_triangles(body.data)
    try:
        for mouth, blink in [
            (0, 0),
            (-1, 0.25),
            (0.5, 0.5),
            (0.85, 0.75),
            (1, 0.9571),
            (1, 1),
            (0, 1),
        ]:
            controls(sc, mouth=mouth, blink=blink)
            dg = bpy.context.evaluated_depsgraph_get()
            skin = array(body.evaluated_get(dg).data.vertices, "co")
            root = np.einsum("ij,ijk->ik", weights[near], skin[ids])
            face = root[:, None] + np.einsum("ijk,ikl->ijl", local, frame(skin, ids))
            keep[near[crossing_ids(face, skin, oral)]] = False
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
