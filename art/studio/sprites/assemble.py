"""Append the motion library to a copy of the look and attach seven sockets."""
import argparse
import json
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transfer import digest, verify
from scene import array, pose, render_settings, CONTROLS


def read_motion(path, rows, legacy):
    """Capture the animation rig contract independently of the look file."""
    bpy.ops.wm.open_mainfile(filepath=str(path))
    scene = bpy.context.scene
    rig = scene.objects["rig"]
    for obj in scene.objects:
        if obj != rig:
            obj.hide_viewport = True
    modes = {b.name: b.rotation_mode for b in rig.pose.bones}
    drivers = {}
    for key in (("spine", "chest") if legacy else ()):
        prop = "clip_" + key
        target = rig.pose.bones[key].path_from_id("rotation_axis_angle")
        driver = rig.animation_data.drivers.find(target, index=0).driver
        var, = [v for v in driver.variables if v.type == "SINGLE_PROP" and
                v.targets[0].id == rig and v.targets[0].data_path == f'["{prop}"]']
        drivers[prop] = (target, driver.expression, var.name)
    poses = {}
    for row in rows:
        name = row["name"]
        matrices = []
        for index in range(row["frames24"]):
            dg = pose(scene, name, index)
            active = rig.evaluated_get(dg)
            matrices.append([np.array(active.pose.bones[b].matrix, "f") for b in modes])
        poses[name] = np.array(matrices)
        print("Reference", name, poses[name].shape, flush=True)
    return modes, drivers, poses, rig.id_properties_ui("fur_glow").as_dict()["max"]


def install_motion(rig, modes, drivers, glow_max):
    rig.animation_data_create().action = None
    rig.id_properties_ui("fur_glow").update(max=glow_max, soft_max=glow_max)
    for name, mode in modes.items():
        rig.pose.bones[name].rotation_mode = mode
    for prop, (path, expression, varname) in drivers.items():
        rig[prop] = 0.0
        driver = rig.animation_data.drivers.find(path, index=0).driver
        var = driver.variables.get(varname) or driver.variables.new()
        var.name, var.type = varname, "SINGLE_PROP"
        var.targets[0].id = rig
        var.targets[0].data_path = f'["{prop}"]'
        driver.expression = expression
        print("Installed", path, expression, flush=True)
    rig.update_tag()


def iris(eye):
    # The globe center is buried behind the white mask in profile.
    # Anchor in the iris rim plane, 45 degrees from the native gaze axis.
    points = array(eye.data.vertices, "co", 3)
    center = (points.min(0) + points.max(0)) / 2
    radius = np.linalg.norm(points - center, axis=1).mean()
    gaze = Vector(eye["gaze"]).normalized()
    return Vector(center) + gaze * float(radius / np.sqrt(2))


def closed_lips(mesh):
    closed = array(mesh.shape_keys.key_blocks["V39 closed mouth"].data, "co", 3)
    lips = closed[array(mesh.attributes["look_lips"].data) > 0.5]
    mid = lips[np.abs(lips[:, 0]) < 0.008]
    front = mid[:, 1].min()
    return Vector((0, front - 0.006, np.median(mid[mid[:, 1] < front + 0.003, 2])))


def sockets(scene):
    rig, body = scene.objects["rig"], scene.objects["body"]

    def empty(name):
        if name in scene.objects:
            raise ValueError("Socket name collision: " + name)
        ob = bpy.data.objects.new(name, None)
        scene.collection.objects.link(ob)
        ob.empty_display_size = 0.009
        return ob

    def attached(name, point):
        ob = empty(name)
        bone = rig.data.bones["skull"]
        ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", bone.name
        rest = bone.matrix_local @ Matrix.Translation((0, bone.length, 0))
        ob.location = rest.inverted() @ Vector(point)
        return ob

    empty("ground")
    skull = rig.data.bones["skull"]
    center = (skull.head_local + skull.tail_local) * 0.5
    head = attached("head", center)
    mesh = body.data
    points = array(mesh.vertices, "co", 3)
    horn = points[array(mesh.attributes["look_horn"].data) > 0.5]
    tip = horn[np.argmax(horn[:, 2])]
    attached("emitter", tip)
    attached("carry", closed_lips(mesh))
    status = empty("status")
    status.location = Vector(tip) + Vector((0, 0, 0.10)) - center
    constraint = status.constraints.new("COPY_LOCATION")
    constraint.target = head
    constraint.use_offset = True
    for side in ("left", "right"):
        eye = scene.objects["eye-" + side]
        ob = empty("eye_" + side[0])
        ob.parent = eye
        ob.location = iris(eye)


def floor_switch(scene, enable):
    mod = scene.objects["Hypnopet coat"].modifiers[-1]
    tree = mod.node_group.interface.items_tree
    settings = mod.properties.inputs
    switch = settings[tree["Floor clamp"].identifier]
    if enable:
        switch["value"] = True
        scene.objects["Hypnopet coat"].update_tag()
    if not switch["value"]:
        raise ValueError("Floor clamp did not persist")
    if tree.get("Guard coat"):
        guard = settings[tree["Guard coat"].identifier]
        if enable:
            guard["value"] = True
            scene.objects["Hypnopet coat"].update_tag()
        if not guard["value"]:
            raise ValueError("Guard coat did not persist")
        print("Guard coat on", flush=True)
    height = settings[tree["Floor height"].identifier]["value"]
    print("Floor clamp on, height", height, flush=True)
    return height


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("look", type=Path)
    p.add_argument("clips", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--yawn-only", action="store_true", help="Isolate the replacement after a full bridge check")
    p.add_argument("--mouth-exception", action="append", help="One allowed expressive action per option")
    p.add_argument("--horn-mask", action="store_true", help="Include a separate visible horn AOV with emission")
    p.add_argument("--eye-mask", action="store_true", help="Save visible eyeball coverage in the same render")
    p.add_argument("--emit", action="store_true", help="Save the Cycles emission pass for export")
    p.add_argument("--floor-clamp", action="store_true", help="Enable the supplied coat contact switch")
    p.add_argument("--bridge", action="store_true",
                   help="Install the reviewed rig_bridge.py from the supplied clips release")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if a.yawn_only and (not a.bridge or "emote.yawn" not in (a.mouth_exception or [])):
        raise ValueError("The yawn replacement requires the bridge and yawn mouth exception")
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if out.name == "final" and not a.bridge:
        raise ValueError("Final assembly requires the delivered rig bridge")
    if (out / "cache/settings.json").exists():
        raise ValueError("Do not overwrite a scene with a live cache")
    rows = json.loads((a.clips / "clips.json").read_text("utf-8-sig"))
    names = [r["name"] for r in rows]
    library = (a.clips / "animated.blend").resolve()
    modes, drivers, reference, glow_max = read_motion(library, rows, not a.bridge)
    bpy.ops.wm.open_mainfile(filepath=str(a.look.resolve()))
    scene = bpy.context.scene
    floor = floor_switch(scene, True) if a.floor_clamp else None
    bridge_hash = None
    if a.bridge:
        bridge = (a.clips / "rig_bridge.py").resolve()
        bridge_hash = digest(bridge)
        consumer = runpy.run_path(str(bridge))
        consumer["install"](scene.objects["rig"])
    else:
        install_motion(scene.objects["rig"], modes, drivers, glow_max)
    render_settings(scene, 12)
    if a.emit:
        bpy.context.view_layer.use_pass_emit = True
    if a.horn_mask:
        if not a.emit:
            raise ValueError("Horn coverage requires --emit")
        from scene import add_horn_pass
        add_horn_pass(scene)
    if a.eye_mask:
        if not a.horn_mask:
            raise ValueError("Eye coverage requires --horn-mask")
        from scene import add_eye_pass
        add_eye_pass(scene)
    scene.render.fps = 24
    scene.render.fps_base = 1
    scene.frame_start = 1
    scene.frame_end = max(r["frames24"] for r in rows)
    with bpy.data.libraries.load(str(library)) as (src, dst):
        if set(names) - set(src.actions) or set(names) & set(bpy.data.actions.keys()):
            raise ValueError("Missing or conflicting actions")
        dst.actions = names.copy()
    for action in dst.actions:
        action.use_fake_user = True
        bag = action.layers[0].strips[0].channelbag(action.slots[0])
        paths = {c.data_path for c in bag.fcurves}
        missing = [key for key in (*CONTROLS, "clip_spine", "clip_chest") if f'["{key}"]' not in paths]
        print(action.name, list(action.frame_range), len(paths), missing, flush=True)
        if missing:
            raise ValueError("Incomplete action")
    sockets(scene)
    pose(scene, "idle", 0)
    if scene.objects["head"].matrix_world.translation.z < 0.3:
        raise ValueError("Head socket outside skull")
    for ob in scene.objects:
        if ob.type == "EMPTY":
            print(ob.name, list(ob.matrix_world.translation), flush=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"), compress=True)
    meta = dict(look=str(a.look.resolve()), clips=str(a.clips.resolve()), rows=rows, bones=list(modes),
                bridgeSha256=bridge_hash, floorClampHeight=floor, lookSha256=digest(a.look),
                motionSha256=digest(library), clipsSha256=digest(a.clips / "clips.json"))
    if a.mouth_exception:
        if not a.bridge or set(a.mouth_exception) - set(names):
            raise ValueError("Require the delivered bridge and the declared mouth exception")
        meta["mouthException"] = a.mouth_exception if len(a.mouth_exception)>1 else a.mouth_exception[0]
    if a.emit:
        meta["emit"] = True
        meta["hornMask"] = a.horn_mask
        if a.eye_mask:
            meta["eyeMask"] = True
    if a.bridge:
        # Verify the serialized scene without reinstalling the bridge. Skip only groom
        # evaluation in this temporary check. The full geometry sweep reopens the file.
        bpy.ops.wm.open_mainfile(filepath=str(out / "scene.blend"))
        scene = bpy.context.scene
        if a.floor_clamp and floor_switch(scene, False) != floor:
            raise ValueError("Floor height changed")
        for ob in scene.objects:
            if ob.type == "CURVES":
                ob.hide_viewport = True
        results = consumer["check"](scene.objects["rig"], scene.objects["body"], a.clips.resolve())
        verify(rows, results)
        if a.yawn_only:
            (out/"consumer-full.json").write_text(json.dumps(results, indent=1))
            key = "emote.yawn"
            print("Verified all", sum(map(len, results.values())), "samples before isolating", key)
            meta.update(rows=[row for row in rows if row["name"] == key], mouthException=key,
                        fullConsumerSha256=digest(out/"consumer-full.json"))
            results = {key: results[key]}
            reference = {key: reference[key]}
        report = out / "consumer.json"
        report.write_text(json.dumps(results, indent=1))
        meta.update(consumerSha256=digest(report), sceneSha256=digest(out / "scene.blend"),
                    referenceSha256=digest(a.clips / "reference.npz"))
    np.savez_compressed(out / "motion.npz", **reference)
    (out / "source.json").write_text(json.dumps(meta, indent=2), "utf-8")


if __name__ == "__main__":
    main()
