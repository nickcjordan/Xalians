"""Verify ground contact on the authored faint action. No pose is saved."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.apply import camera, render
from surface.binding import array, frame_tree


def probe(p, source, draw=False):
    sc = bpy.context.scene
    hair = sc.objects["Hypnopet coat"]
    rig = sc.objects["rig"]
    mod = hair.modifiers[-1]
    if "Floor clamp" not in mod.node_group.interface.items_tree:
        mod.node_group = frame_tree(sc.objects["body"])
    sockets = mod.node_group.interface.items_tree
    sk = sockets["Floor clamp"].identifier
    hk = sockets["Floor height"].identifier
    assert (
        mod.properties.inputs[sk]["value"] and mod.properties.inputs[hk]["value"] == 0
    )

    def evaluate(switch, height):
        mod.properties.inputs[sk]["value"] = switch
        mod.properties.inputs[hk]["value"] = height
        hair.update_tag()
        bpy.context.view_layer.update()
        ob = hair.evaluated_get(bpy.context.evaluated_depsgraph_get())
        xyz = array(ob.data.attributes["position"].data, "vector")
        m = np.asarray(ob.matrix_world, dtype="f")
        return (xyz @ m[2, :3] + m[2, 3]) * 1000

    def check():
        orig = evaluate(False, 0.0)
        raised = evaluate(True, 0.002)
        z = evaluate(True, 0.0)
        diff = np.max(np.abs(z - np.maximum(orig, 0.3)))
        diff2 = np.max(np.abs(raised - np.maximum(orig, 2.3)))
        # Bound the envelope of the finite ribbon at each control point.
        # Its projected vertical half-width is no greater than its radius.
        ob = hair.evaluated_get(bpy.context.evaluated_depsgraph_get())
        radius = 1000 * array(ob.data.attributes["radius"].data, "value", 1)
        radius *= np.linalg.norm(np.asarray(ob.matrix_world)[2, :3])
        stats = {
            "lower_bound_including_radius_mm": float((z - radius).min()),
            "points_with_negative_bound": int((z < radius).sum()),
            "unclamped": float(orig.min()),
            "clamped": float(z.min()),
            "raised": float(raised.min()),
            "count": int((orig < 0.3).sum()),
            "error": float(max(diff, diff2)),
        }
        print(stats, flush=True)
        assert stats["error"] < 0.003
        return stats

    data = {"rest": check()}
    with bpy.data.libraries.load(str(source), link=False) as (assets, imports):
        assert "faint" in assets.actions
        imports.actions = ["faint"]
    for bone in ["chest", "spine"]:
        key = "clip_" + bone
        path = rig.pose.bones[bone].path_from_id("rotation_axis_angle")
        drv = rig.animation_data.drivers.find(path, index=0).driver
        rig[key] = 0.0
        var = drv.variables.new()
        var.name = "clip_offset"
        var.type = "SINGLE_PROP"
        var.targets[0].id = rig
        var.targets[0].data_path = '["' + key + '"]'
        drv.expression += "+" + var.name
    rig.animation_data.action = imports.actions[0]
    sc.frame_set(24)
    data["faint_24"] = check()
    (p / "ground.json").write_text(json.dumps(data, indent=2))
    if draw:
        camera(sc, "touch", 70, 0, 0.94, Vector((0, 0, 0.13)))
        render(sc, p, ["touch"], 1280, 9)


if __name__ == "__main__":
    p, source = map(Path, sys.argv[sys.argv.index("--") + 1 :][:2])
    bpy.ops.wm.open_mainfile(filepath=str(p / "furred.blend"))
    probe(p, source, "--draw" in sys.argv)
