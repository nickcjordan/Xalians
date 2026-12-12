"""Optional finishing passes for the painted V39 double coat."""

import argparse
from pathlib import Path
import sys


BLINK = 0.5
SHUT = 1.0
PROFILE_X = 0.84  # Incoming X is 0.936 in profile and 0.683 in three-quarter.


def options(args):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--blink-velvet", action="store_true")
    parser.add_argument("--profile-lining", action="store_true")
    return parser.parse_args(args)


def blend(g, weight, existing, replacement):
    node = g.node("MixShader", Fac=weight)
    g.put(node.inputs[1], existing)
    g.put(node.inputs[2], replacement)
    return node.outputs[0]


def shadow_switch(ob, rig):
    # The eyeball inside the socket blocks the key on the downturned face.
    # Suppress its cast shadow and the two overlapping shells at closure.
    driver = ob.driver_add("visible_shadow").driver
    var = driver.variables.new()
    var.name = "blink"
    var.type = "SINGLE_PROP"
    var.targets[0].id = rig
    var.targets[0].data_path = '["blink"]'
    driver.expression = f"blink < {SHUT}"


def lid_nap(g, rig):
    # Local texture follows the lid. Stretched fibers break the spherical
    # highlight. Leave the black margin and the existing pulse independent.
    diffuse, = (n for n in g.tree.nodes if n.type == "BSDF_DIFFUSE")
    target, = (link.to_socket for link in diffuse.outputs[0].links)
    lash = g.attribute("lash", "Fac")
    blink = g.control(rig, "blink")
    active = g.math("SUBTRACT", 1, g.math("LESS_THAN", blink, BLINK))
    # Preserve the original indirect return into a still-visible eye.
    shut = g.math("SUBTRACT", 1, g.math("LESS_THAN", blink, SHUT))
    visible = g.math("MAXIMUM", shut, g.node("LightPath").outputs["Is Camera Ray"])
    amount = g.math("MULTIPLY", g.math("MULTIPLY", active, visible),
                    g.math("SUBTRACT", 1, lash))
    tex = g.node("TexCoord").outputs["Object"]
    stretch = g.node("VectorMath")
    stretch.operation = "MULTIPLY"
    g.put(stretch.inputs[0], tex)
    stretch.inputs[1].default_value = (0.48, 0.8, 1.7)
    noise = g.node("TexNoise", Vector=stretch.outputs[0], Scale=318, Detail=2)
    nap = g.node("MapRange", Value=noise.outputs["Fac"], From_Min=.2, From_Max=.8,
                 To_Min=0, To_Max=1).outputs[0]
    pigment = g.mix(nap, (1.08, 1.05, .98, 1), (1.69, 1.66, 1.61, 1))
    # Use a thin layer of fibers with reflected and transmitted lobes.
    # A fixed split overexposes the upward surface of the shell.
    normal = diffuse.inputs["Normal"].links[0].from_socket
    face = g.node("BsdfDiffuse", Color=pigment, Normal=normal, Roughness=0)
    down = g.node("SeparateXYZ", Vector=g.node("NewGeometry").outputs["Normal"]).outputs["Z"]
    through = g.node("MapRange", Value=down, From_Min=.28, From_Max=-.72,
                     To_Min=.10, To_Max=1.0).outputs[0]
    silk = g.node("VectorMath")
    silk.operation = "SCALE"
    g.put(silk.inputs[0], pigment)
    g.put(silk.inputs["Scale"], through)
    back = g.node("BsdfTranslucent", Color=silk.outputs[0], Normal=(-.43, .47, -.82))
    both = g.node("AddShader")
    g.put(both.inputs[0], face.outputs[0])
    g.put(both.inputs[1], back.outputs[0])
    soft = both.outputs[0]
    g.put(target, blend(g, amount, diffuse.outputs[0], soft))
    g.finish(g.output.inputs[0].links[0].from_socket)


def lip_frame(scene, rig):
    """Use the closed smile as a local frame, independent of sprite sockets."""
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector
    from surface.binding import array

    mesh = scene.objects["body"].data
    closed = array(mesh.shape_keys.key_blocks["V39 closed mouth"].data, "co")
    lips = closed[array(mesh.attributes["look_lips"].data, "value", 1) > .5]
    mid = lips[np.abs(lips[:, 0]) < .008]
    front = mid[:, 1].min()
    height = np.median(mid[mid[:, 1] < front + .003, 2])
    anchor = bpy.data.objects.new("Lining coordinates", None)
    scene.collection.objects.link(anchor)
    anchor.empty_display_size = .003
    bone = rig.data.bones["skull"]
    anchor.parent, anchor.parent_type, anchor.parent_bone = rig, "BONE", bone.name
    rest = bone.matrix_local @ Matrix.Translation((0, bone.length, 0))
    anchor.location = rest.inverted() @ Vector((0, front - .006, height))
    return anchor


def local_ray(g, socket):
    # The lip frame moves with the skull. Rotate the incoming world
    # direction into its lateral, vertical and forward axes.
    rotation = g.node("CombineXYZ")
    for i, axis in enumerate("XYZ"):
        d = rotation.inputs[i].driver_add("default_value").driver
        d.type = "AVERAGE"
        var = d.variables.new()
        var.type = "TRANSFORMS"
        t = var.targets[0]
        t.id = socket
        t.transform_type = "ROT_" + axis
        t.rotation_mode = "XYZ"
        t.transform_space = "WORLD_SPACE"
    incoming = g.node("NewGeometry").outputs["Incoming"]
    rotate = g.node("VectorRotate")
    rotate.rotation_type = "EULER_XYZ"
    rotate.invert = True
    g.put(rotate.inputs["Rotation"], rotation.outputs[0])
    g.put(rotate.inputs["Vector"], incoming)
    return incoming, rotate.outputs[0]


def lining_mask(g, mouth, x, height, forward, up, side, zone, camera):
    drop = g.math("MINIMUM", .030, g.math("MULTIPLY", .026, g.math("SUBTRACT", 1, mouth)))
    # Looking up under the muzzle reveals the outer jowl in front of
    # the opening. Roll the boundary back around the far lip in that view.
    below = g.node("MapRange", Value=up, From_Min=-.05, From_Max=-.24).outputs[0]
    front = g.math("SUBTRACT", .011, g.math("MULTIPLY", below, .019))
    t = g.math("DIVIDE", height, g.math("MAXIMUM", drop, .001))
    curve = g.math("POWER", g.math("ABSOLUTE", g.math("ADD", t, .30)), 2)
    front = g.math("SUBTRACT", front, g.math("MULTIPLY", curve, .014))
    profile = g.node("MapRange", Value=up, From_Min=-.36, From_Max=-.29).outputs[0]
    upper = g.math("SUBTRACT", .002, g.math("MULTIPLY", forward, .15))
    upper = g.math("ADD", upper, g.math("MULTIPLY", below, .003))
    mask = camera
    for gate in (
        g.math("GREATER_THAN", side, PROFILE_X),
        g.math("LESS_THAN", mouth, 1),
        g.math("LESS_THAN", x, -.001),
        g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 12)), 1.5),
        g.math("GREATER_THAN", forward, -.040),
        g.math("LESS_THAN", forward, front),
        profile,
        g.math("LESS_THAN", height, upper),
        g.math("GREATER_THAN", g.math("ADD", height, drop), -.001),
    ):
        mask = g.math("MULTIPLY", mask, gate)
    return mask


def add_lining(g, rig, socket):
    # Project the far surface onto the median plane through the lip.
    # The jaw drops about 26 mm per unit of opening at this plane.
    incoming, ray = local_ray(g, socket)
    tex = g.node("TexCoord")
    tex.object = socket
    pos = tex.outputs["Object"]
    x = g.node("SeparateXYZ", Vector=pos).outputs["X"]
    dx = g.node("SeparateXYZ", Vector=ray).outputs["X"]
    project = g.node("VectorMath")
    project.operation = "SCALE"
    g.put(project.inputs[0], ray)
    g.put(project.inputs["Scale"], g.math("DIVIDE", x, dx))
    intercept = g.node("VectorMath")
    intercept.operation = "SUBTRACT"
    g.put(intercept.inputs[0], pos)
    g.put(intercept.inputs[1], project.outputs[0])
    _, height, forward = g.node("SeparateXYZ", Vector=intercept.outputs[0]).outputs
    mouth = g.control(rig, "mouth")
    mask = lining_mask(
        g, mouth, x, height, forward,
        g.node("SeparateXYZ", Vector=ray).outputs["Y"],
        g.node("SeparateXYZ", Vector=incoming).outputs["X"],
        g.attribute("zone", "Fac"),
        g.node("LightPath").outputs["Is Camera Ray"],
    )
    lining = g.node("BsdfDiffuse", Color=(.058, .010, .006, 1), Roughness=.85)
    original = g.output.inputs[0].links[0].from_socket
    g.finish(blend(g, mask, original, lining.outputs[0]))


def apply(scene, *, blink_velvet=False, profile_lining=False):
    if not (blink_velvet or profile_lining):
        return
    from surface.materials import Graph

    rig = scene.objects["rig"]
    if blink_velvet:
        for suffix in ("left", "right"):
            shadow_switch(scene.objects["eye-" + suffix], rig)
            for part in ("upper", "lower"):
                lid = scene.objects[f"lid-{part}-{suffix}"]
                shadow_switch(lid, rig)
                lid_nap(Graph.existing(lid.data.materials[0]), rig)
    if profile_lining:
        coat = scene.objects["Hypnopet coat"]
        profile_lining_graph = Graph.existing(coat.data.materials[0])
        add_lining(profile_lining_graph, rig, lip_frame(scene, rig))


if __name__ == "__main__":
    import bpy

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    opts = options(sys.argv[sys.argv.index("--") + 1:])
    target = opts.output / "furred.blend"
    if target.exists():
        raise FileExistsError(target)
    opts.output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(opts.source / "furred.blend"))
    apply(bpy.context.scene, blink_velvet=opts.blink_velvet, profile_lining=opts.profile_lining)
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
