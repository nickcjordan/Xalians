"""Reopen the clean rig and saved scene and compare protected anatomy and rig data."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.binding import array


def digest(*components):
    h = hashlib.sha256()
    for x in components:
        if isinstance(x, np.ndarray):
            h.update(np.ascontiguousarray(x).tobytes())
        else:
            h.update(json.dumps(x, sort_keys=True).encode())
    return h.hexdigest()


def lip_evidence(mesh, coat, lengths):
    """Check the saved paint against rest coordinates, independently of the build."""
    from surface.smile import inner_lip, root_digest

    if "inner_lip" not in mesh.attributes and "inner_lip" not in coat.attributes:
        return {}
    points = array(coat.attributes["position"].data, "vector")
    roots = points[np.cumsum(lengths) - lengths] * 1000
    expected, _ = inner_lip(roots)
    band = array(coat.attributes["smile_band"].data, "value", 1)
    expected[expected <= band] = 0
    paint = array(coat.attributes["inner_lip"].data, "value", 1)
    np.testing.assert_array_equal(paint, expected)
    skin = array(mesh.attributes["inner_lip"].data, "value", 1)
    depth = array(mesh.attributes["lip_depth"].data, "value", 1)
    mask, blend = inner_lip(array(mesh.vertices, "co") * 1000)
    for key in ("look_tongue", "look_lining", "look_lips"):
        mask[array(mesh.attributes[key].data, "value", 1) >= 0.99] = 0
    np.testing.assert_array_equal(skin, mask)
    np.testing.assert_array_equal(depth, blend * (mask > 0))
    assert paint.any() and skin.any() and depth.any()
    for data in (mesh, coat):
        assert any(
            n.type == "ATTRIBUTE" and n.attribute_name == "inner_lip"
            and n.outputs["Fac"].is_linked
            for n in data.materials[0].node_tree.nodes
        )
    return {
        "inner_lip": {
            "count": len(lengths),
            "roots": root_digest(points, lengths),
            "painted_vertices": int(np.count_nonzero(skin)),
            "recolored_curves": int(np.count_nonzero(paint)),
            "skin_sha256": digest(skin),
            "depth_sha256": digest(depth),
        }
    }


def signature(path, *, saved=False):
    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()))
    sc = bpy.context.scene
    # The delivered home is closed. Compare both native expressions at
    # the same control values without saving either input.
    rig = sc.objects["rig"]
    if saved:
        assert rig["mouth"] == 1.0
    rig["mouth"] = 0.0
    rig.update_tag()
    sc.frame_set(1)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    rig = sc.objects["rig"]
    result = {
        "bones": digest(
            [
                (
                    b.name,
                    b.parent and b.parent.name,
                    list(b.head_local),
                    list(b.tail_local),
                    np.array(b.matrix_local).tolist(),
                )
                for b in rig.data.bones
            ]
        )
    }
    for ob in sc.objects:
        if ob.type != "MESH":
            continue
        mesh = ob.data
        result[ob.name + " base"] = digest(
            array(mesh.vertices, "co"),
            array(mesh.loops, "vertex_index", 1, "i"),
            array(mesh.polygons, "loop_total", 1, "i"),
            array(mesh.edges, "vertices", 2, "i"),
        )
        ev = ob.evaluated_get(dg)
        result[ob.name + " frame 1"] = digest(
            array(ev.data.vertices, "co"), np.array(ev.matrix_world)
        )
        if mesh.shape_keys:
            for key in mesh.shape_keys.key_blocks:
                result[ob.name + " key " + key.name] = digest(array(key.data, "co"))
        if ob.vertex_groups:
            h = hashlib.sha256()
            h.update(json.dumps(ob.vertex_groups.keys()).encode())
            for v in mesh.vertices:
                groups = v.groups
                h.update(struct.pack("<I", len(groups)))
                for group in groups:
                    h.update(struct.pack("<If", group.group, group.weight))
            result[ob.name + " weights"] = h.hexdigest()
        for key in ["gaze", "shading", "lidRig", "blinkFrameBone", "pivot"]:
            if key in ob:
                value = ob[key]
                result[ob.name + " " + key] = digest(
                    value if isinstance(value, str) else list(value)
                )
    rig["mouth"] = 1.0
    rig.update_tag()
    sc.frame_set(1)
    bpy.context.view_layer.update()
    for ob in sc.objects:
        if ob.type == "MESH":
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
            result[ob.name + " closed frame 1"] = digest(
                array(ev.data.vertices, "co"), np.array(ev.matrix_world)
            )
    return result


if __name__ == "__main__":
    source, folder = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    before = signature(source)
    after = signature(folder / "furred.blend", saved=True)
    coat = bpy.context.scene.objects["Hypnopet coat"].data
    mesh = bpy.context.scene.objects["body"].data
    from surface.coat import GROOM

    zones = array(mesh.attributes["coat_zone"].data, "value", 1, "i")
    forbidden = 0
    for suffix in "abc":
        indices = array(coat.attributes["vertex_" + suffix].data, "value", 1, "i")
        forbidden += int((zones[indices] >= len(GROOM)).sum())
    assert forbidden == 0
    from surface.strands import unpack

    lengths = array(coat.attributes["point_count"].data, "value", 1, "i")
    p = unpack(array(coat.attributes["position"].data, "vector"), lengths) * 1000
    x, y, z = p[:, 0].T
    jaw = (abs(x) < 49) & (z < 395) & (z > 313) & (y < -150)
    jaw |= array(coat.attributes["zone"].data, "value", 1, "i") == list(GROOM).index(
        "muzzle"
    )
    sphere = np.column_stack(
        (40.607 * np.sign(x), np.full(len(x), -206.4), np.full(len(x), 435.8))
    )
    jaw |= np.linalg.norm(p[:, 0] - sphere, axis=1) < 48
    arc = np.linalg.norm(np.diff(p[jaw], axis=1), axis=2).sum(axis=1)
    chin_stats = {
        "mean": float(arc.mean()),
        "max": float(arc.max()),
        "count": len(arc),
        "above_2_5_mm": int((arc > 2.5001).sum()),
    }
    print("Lower face cut", chin_stats)
    del p, x, y, z
    # Verify the saved surface, independent of Blender's file metadata.
    groom = {
        a.name: digest(array(a.data, key, width, kind))
        for a in coat.attributes
        for typ, key, width, kind in [
            ("FLOAT_VECTOR", "vector", 3, "f"),
            ("FLOAT_COLOR", "color", 4, "f"),
            ("FLOAT", "value", 1, "f"),
            ("INT", "value", 1, "i"),
        ]
        if a.data_type == typ and not a.name.startswith(".")
    }
    # A separate digest of every original array verifies preservation of
    # the complete undercoat when extra guards are appended to the file.
    stats = json.loads((folder / "groom.json").read_text())
    count = stats.get("undercoat_count", len(lengths))
    point_end = int(lengths[:count].sum())
    hair = bpy.context.scene.objects["Hypnopet coat"]
    mod = hair.modifiers[-1]
    key = mod.node_group.interface.items_tree["Guard coat"].identifier
    switch = mod.properties.inputs[key]
    assert switch["value"] and bpy.context.scene.objects["rig"]["mouth"] == 1
    counts = []
    for enabled in (True, False, True):
        switch["value"] = enabled
        hair.update_tag()
        bpy.context.view_layer.update()
        evaluated = hair.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        counts.append(len(evaluated.curves))
    assert counts == [len(lengths), count, len(lengths)], counts
    prefix = {
        a.name: digest(
            array(a.data, key, width, kind)[
                : count if a.domain == "CURVE" else point_end
            ]
        )
        for a in coat.attributes
        for typ, key, width, kind in [
            ("FLOAT_VECTOR", "vector", 3, "f"),
            ("FLOAT_COLOR", "color", 4, "f"),
            ("FLOAT", "value", 1, "f"),
            ("INT", "value", 1, "i"),
        ]
        if a.data_type == typ
        and not a.name.startswith(".")
        and a.name not in ("guard_lock", "smile_band", "limb_side", "inner_lip")
    }
    mismatch = [
        k for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)
    ]
    drivers = {
        m.name: [
            (c.data_path, c.driver.is_valid) for c in m.node_tree.animation_data.drivers
        ]
        for m in bpy.data.materials
        if m.node_tree and m.node_tree.animation_data
    }
    (folder / "integrity.json").write_text(
        json.dumps(
            {
                "source": before,
                "saved": after,
                "different": mismatch,
                "drivers": drivers,
                "curve_attributes": groom,
                "undercoat": prefix,
                "guard_on_off_on": counts,
                "lower_face_mm": chin_stats,
                "forbidden_root_corners": forbidden,
                **lip_evidence(mesh, coat, lengths),
            },
            indent=2,
        )
    )
    assert not mismatch, mismatch
    valid = [ok for group in drivers.values() for _, ok in group]
    assert len(valid) >= 4 and all(valid), drivers
    print("Verified", len(before), "protected hashes and", drivers)
