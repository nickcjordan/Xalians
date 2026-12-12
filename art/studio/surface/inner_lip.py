"""Extend the pinned v4 lip paint in place in memory, then save a separate scene."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.binding import array, attr
from surface.coat import pigment
from surface.materials import Graph
from surface.smile import inner_lip, root_digest


def extend_material(material, rig, *, skin):
    g = Graph.existing(material)
    bands = [
        node.outputs["Fac"]
        for node in g.tree.nodes
        if node.type == "ATTRIBUTE" and node.attribute_name == "smile_band"
    ]
    assert len(bands) == (2 if skin else 1)
    # The corner peeks out even at mouth 0 in profile. Reveal its pigment
    # as the tongue comes into view. Keep v4 bounce light on the muzzle.
    opening = g.node(
        "MapRange", Value=g.control(rig, "mouth"), From_Min=0.62, From_Max=0.0
    )
    opening.interpolation_type = "SMOOTHSTEP"
    visible = g.math(
        "MULTIPLY", opening.outputs[0], g.node("LightPath").outputs["Is Camera Ray"]
    )
    amount = g.math("MULTIPLY", visible, g.attribute("inner_lip", "Fac"))
    for band in bands:
        (target,) = [link.to_socket for link in band.links]
        g.put(target, g.math("MAXIMUM", band, amount))
        if skin and target.node.type == "MIX_RGB":
            # Carry the exact existing lip color inward toward warm lining.
            color = target.node.inputs[2]
            depth = g.math("MULTIPLY", amount, g.attribute("lip_depth", "Fac"))
            lining = (*pigment("lining") * 5, 1)
            g.put(color, g.mix(depth, tuple(color.default_value), lining))
    g.finish(g.output.inputs[0].links[0].from_socket)


def paint(scene):
    body, hair, rig = (scene.objects[n] for n in ("body", "Hypnopet coat", "rig"))
    mesh, coat = body.data, hair.data
    assert "inner_lip" not in mesh.attributes and "inner_lip" not in coat.attributes
    v = array(mesh.vertices, "co") * 1000
    strength, depth = inner_lip(v)
    for key in ("look_tongue", "look_lining", "look_lips"):
        strength[array(mesh.attributes[key].data, "value", 1) >= 0.99] = 0
    attr(mesh, "inner_lip", strength)
    attr(mesh, "lip_depth", depth * (strength > 0))
    lengths = array(coat.attributes["point_count"].data, "value", 1, "i")
    points = array(coat.attributes["position"].data, "vector")
    root = points[np.cumsum(lengths) - lengths] * 1000
    weights, _ = inner_lip(root)
    old = array(coat.attributes["smile_band"].data, "value", 1)
    weights[weights <= old] = 0
    attr(coat, "inner_lip", weights, "FLOAT", "CURVE")
    extend_material(mesh.materials[0], rig, skin=True)
    extend_material(coat.materials[0], rig, skin=False)
    return {
        "count": len(lengths),
        "roots": root_digest(points, lengths),
        "painted_vertices": int(np.count_nonzero(strength)),
        "recolored_curves": int(np.count_nonzero(weights)),
    }


if __name__ == "__main__":
    src, out = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    assert src.resolve() != out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.open_mainfile(filepath=str(src / "furred.blend"))
    stats = paint(bpy.context.scene)
    print(stats, flush=True)
    (out / "inner-lip.json").write_text(json.dumps(stats, indent=2))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "furred.blend"), compress=True)
