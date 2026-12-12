"""Native surface attachment. Adapted from creature-pipeline groom/build_groom.py."""

import bpy
import numpy as np


def array(items, key, width=3, dtype=np.float32):
    a = np.empty(len(items) * width, dtype)
    items.foreach_get(key, a)
    return a.reshape(-1, width) if width > 1 else a


def attr(data, name, values, typ="FLOAT", domain="POINT"):
    field = data.attributes.get(name) or data.attributes.new(name, typ, domain)
    key = {"FLOAT_VECTOR": "vector", "FLOAT_COLOR": "color"}.get(typ, "value")
    field.data.foreach_set(
        key, np.ascontiguousarray(values, "i" if typ == "INT" else "f").ravel()
    )


def frame_tree(body):
    tree = bpy.data.node_groups.new("Hypnopet | skin attachment", "GeometryNodeTree")
    for d in ("INPUT", "OUTPUT"):
        tree.interface.new_socket(
            name="Geometry", in_out=d, socket_type="NodeSocketGeometry"
        )
    link = tree.links.new

    def node(kind, x, y):
        n = tree.nodes.new(kind)
        n.location = (x, y)
        return n

    def field(name, x, y, kind="FLOAT"):
        f = node("GeometryNodeInputNamedAttribute", x, y)
        f.data_type = kind
        f.inputs["Name"].default_value = name
        return f.outputs["Attribute"]

    def vector(op, a, b, x, y):
        n = node("ShaderNodeVectorMath", x, y)
        n.operation = op
        link(a, n.inputs[0])
        if b is not None:
            link(b, n.inputs["Scale"] if op == "SCALE" else n.inputs[1])
        return n.outputs[0]

    info = node("GeometryNodeObjectInfo", -1650, 500)
    info.transform_space = "ORIGINAL"
    info.inputs["Object"].default_value = body
    pos = node("GeometryNodeInputPosition", -1650, 100)
    points = []
    root = None
    for j, s in enumerate("abc"):
        y = 400 - 390 * j
        sample = node("GeometryNodeSampleIndex", -1100, y)
        sample.data_type = "FLOAT_VECTOR"
        sample.domain = "POINT"
        link(info.outputs["Geometry"], sample.inputs["Geometry"])
        link(pos.outputs[0], sample.inputs["Value"])
        link(field("vertex_" + s, -1370, y - 90, "INT"), sample.inputs["Index"])
        p = sample.outputs["Value"]
        points.append(p)
        term = vector("SCALE", p, field("weight_" + s, -850, y + 120), -620, y + 130)
        root = term if root is None else vector("ADD", root, term, -570 + j * 210, 650)
    a, b, c = points
    u = vector("SUBTRACT", b, a, -480, -550)
    v = vector("SUBTRACT", c, a, -480, -760)
    tangent = vector("NORMALIZE", u, None, -210, -320)
    normal = vector(
        "NORMALIZE", vector("CROSS_PRODUCT", u, v, -220, -640), None, 10, -630
    )
    bitangent = vector("CROSS_PRODUCT", normal, tangent, 240, -450)
    for j, axis in enumerate((tangent, bitangent, normal)):
        x = 500 + 240 * j
        term = vector("SCALE", axis, field("offset_" + "xyz"[j], x, -510), x, -170)
        root = vector("ADD", root, term, x, 350)
    store = node("GeometryNodeStoreNamedAttribute", 1260, 780)
    store.domain = "CURVE"
    store.data_type = "FLOAT_VECTOR"
    store.inputs["Name"].default_value = "skin_normal"
    link(normal, store.inputs["Value"])
    link(node("NodeGroupInput", 1010, 930).outputs[0], store.inputs["Geometry"])
    set_pos = node("GeometryNodeSetPosition", 1520, 540)
    link(store.outputs[0], set_pos.inputs["Geometry"])
    link(root, set_pos.inputs["Position"])
    # Evaluate the final position in world space so animated parent transforms
    # cannot tilt the contact plane. Only points below the floor move.
    switch = tree.interface.new_socket(
        name="Floor clamp", in_out="INPUT", socket_type="NodeSocketBool"
    )
    switch.default_value = True
    height = tree.interface.new_socket(
        name="Floor height", in_out="INPUT", socket_type="NodeSocketFloat"
    )
    height.subtype = "DISTANCE"
    height.default_value = 0.0
    group = node("NodeGroupInput", 2070, -160)
    self_node = node("GeometryNodeSelfObject", 1650, 80)
    world = node("GeometryNodeObjectInfo", 1840, 140)
    world.transform_space = "ORIGINAL"
    link(self_node.outputs[0], world.inputs["Object"])
    inv = node("FunctionNodeInvertMatrix", 2090, 68)
    link(world.outputs["Transform"], inv.inputs[0])
    point = node("FunctionNodeTransformPoint", 2090, 390)
    link(
        node("GeometryNodeInputPosition", 1840, 400).outputs[0], point.inputs["Vector"]
    )
    link(world.outputs["Transform"], point.inputs["Transform"])
    separate = node("ShaderNodeSeparateXYZ", 2300, 375)
    link(point.outputs[0], separate.inputs[0])
    offset = node("ShaderNodeMath", 2290, -170)
    offset.operation = "ADD"
    link(group.outputs["Floor height"], offset.inputs[0])
    offset.inputs[1].default_value = 0.0003
    below = node("ShaderNodeMath", 2500, -65)
    below.operation = "LESS_THAN"
    link(separate.outputs["Z"], below.inputs[0])
    link(offset.outputs[0], below.inputs[1])
    active = node("FunctionNodeBooleanMath", 2700, -120)
    active.operation = "AND"
    link(group.outputs["Floor clamp"], active.inputs[0])
    link(below.outputs[0], active.inputs[1])
    clamp = node("ShaderNodeCombineXYZ", 2510, 360)
    for k in ("X", "Y"):
        link(separate.outputs[k], clamp.inputs[k])
    link(offset.outputs[0], clamp.inputs["Z"])
    local = node("FunctionNodeTransformPoint", 2740, 330)
    link(clamp.outputs[0], local.inputs["Vector"])
    link(inv.outputs[0], local.inputs["Transform"])
    floor = node("GeometryNodeSetPosition", 2960, 550)
    link(set_pos.outputs[0], floor.inputs["Geometry"])
    link(active.outputs[0], floor.inputs["Selection"])
    link(local.outputs[0], floor.inputs["Position"])
    # The ribbon has finite width. Keep its lower edge within the clearance
    # budget, without moving its center or affecting unaffected strands.
    radius = node("GeometryNodeInputRadius", 2960, -240)
    available = node("ShaderNodeMath", 2960, 30)
    available.operation = "SUBTRACT"
    link(separate.outputs["Z"], available.inputs[0])
    link(group.outputs["Floor height"], available.inputs[1])
    limit = node("ShaderNodeMath", 3180, 70)
    limit.operation = "MAXIMUM"
    link(available.outputs[0], limit.inputs[0])
    limit.inputs[1].default_value = 0.0003
    cap = node("ShaderNodeMath", 3390, 80)
    cap.operation = "MINIMUM"
    link(radius.outputs[0], cap.inputs[0])
    link(limit.outputs[0], cap.inputs[1])
    squeeze = node("GeometryNodeSetCurveRadius", 3620, 550)
    link(floor.outputs[0], squeeze.inputs["Curve"])
    link(group.outputs["Floor clamp"], squeeze.inputs["Selection"])
    link(cap.outputs[0], squeeze.inputs["Radius"])
    # Preserve the original curve order. Bypass deletion entirely in the
    # normal path and remove only the guard population in plush mode.
    option = tree.interface.new_socket(
        name="Guard coat", in_out="INPUT", socket_type="NodeSocketBool"
    )
    option.default_value = True
    trim = node("GeometryNodeDeleteGeometry", 3880, 180)
    trim.domain = "CURVE"
    link(squeeze.outputs[0], trim.inputs["Geometry"])
    link(field("guard_lock", 3640, 110), trim.inputs["Selection"])
    guards = node("GeometryNodeSwitch", 4140, 550)
    guards.input_type = "GEOMETRY"
    link(
        node("NodeGroupInput", 3850, 780).outputs["Guard coat"], guards.inputs["Switch"]
    )
    link(trim.outputs["Geometry"], guards.inputs["False"])
    link(squeeze.outputs[0], guards.inputs["True"])
    link(guards.outputs[0], node("NodeGroupOutput", 4360, 550).inputs[0])
    return tree


def attach(body, mat, v, ids, weights, points, color, radii, zones):
    from surface.coat import unit

    count, n, _ = points.shape
    data = bpy.data.hair_curves.new("Hypnopet coat")
    from surface.strands import point_counts

    lengths = point_counts(points)
    data.add_curves(lengths.tolist())
    mask = (np.arange(n) % 2 == 0) | (lengths[:, None] == 5)
    attr(data, "position", points[mask] * 0.001, "FLOAT_VECTOR")
    attr(data, "point_count", lengths, "INT", "CURVE")
    ob = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = body
    data.surface = body
    ob.visible_shadow = False
    data.materials.append(mat)
    a, b, c = v[ids].transpose(1, 0, 2)
    t = unit(b - a)
    normal = unit(np.cross(t, c - a))
    delta = (points - points[:, :1]) * 0.001
    for j, axis in enumerate((t, np.cross(normal, t), normal)):
        attr(data, "vertex_" + "abc"[j], ids[:, j], "INT", "CURVE")
        attr(data, "weight_" + "abc"[j], weights[:, j], "FLOAT", "CURVE")
        attr(data, "offset_" + "xyz"[j], np.einsum("ijk,ik->ij", delta, axis)[mask])
    attr(data, "coat_color", np.c_[color, np.ones(count, "f")], "FLOAT_COLOR", "CURVE")
    attr(data, "zone", zones, "INT", "CURVE")
    attr(data, "radius", radii[mask] * 0.001)
    ob.modifiers.new("Follow posed skin", "NODES").node_group = frame_tree(body)
    return ob


def tuft_shadows(hair, selected):
    """Cast through a thin sample of the already posed lock fibers.

    Using a separate shadow-only view of the geometry leaves the million
    close ear fibers and face out of shadow traversal. The source modifier
    handles guard visibility, binding and floor response before selection.
    """
    from surface.materials import Graph

    attr(hair.data, "tuft_cast", selected, "FLOAT", "CURVE")
    data = bpy.data.hair_curves.new("Tuft shadows")
    shadow = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(shadow)
    shadow.parent = hair.parent
    shadow.visible_camera = shadow.visible_diffuse = shadow.visible_glossy = False
    shadow.visible_transmission = shadow.visible_volume_scatter = False
    shadow.hide_select = True
    shadow.display_type = "WIRE"
    g = Graph("Amber | fiber transmission")
    mat = g.finish(g.node("BsdfTransparent", Color=(0.78, 0.72, 0.66, 1)).outputs[0])
    data.materials.append(mat)
    tree = bpy.data.node_groups.new("Hypnopet | tuft shadows", "GeometryNodeTree")
    for direction in ("INPUT", "OUTPUT"):
        tree.interface.new_socket(
            name="Geometry", in_out=direction, socket_type="NodeSocketGeometry"
        )
    source = tree.nodes.new("GeometryNodeObjectInfo")
    source.inputs["Object"].default_value = hair
    select = tree.nodes.new("GeometryNodeInputNamedAttribute")
    select.data_type = "FLOAT"
    select.inputs["Name"].default_value = "tuft_cast"
    subset = tree.nodes.new("GeometryNodeSeparateGeometry")
    subset.domain = "CURVE"
    assign = tree.nodes.new("GeometryNodeSetMaterial")
    assign.inputs["Material"].default_value = mat
    output = tree.nodes.new("NodeGroupOutput")
    for node, loc in zip(
        (source, select, subset, assign, output),
        ((-600, 0), (-600, -280), (-360, 0), (-120, 0), (120, 0)),
    ):
        node.location = loc
    link = tree.links.new
    link(source.outputs["Geometry"], subset.inputs["Geometry"])
    link(select.outputs["Attribute"], subset.inputs["Selection"])
    link(subset.outputs["Selection"], assign.inputs["Geometry"])
    link(assign.outputs["Geometry"], output.inputs["Geometry"])
    shadow.modifiers.new("Cast from posed coat", "NODES").node_group = tree
