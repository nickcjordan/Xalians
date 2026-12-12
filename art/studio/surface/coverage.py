"""One matched Cycles primary ray per pixel. Red identifies skin, green identifies fur."""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.apply import render
from surface.binding import array, attr
from surface.coat import ZONES
from surface.materials import Graph


def id_materials(sc):
    # Flat face IDs keep interpolated boundary values from aliasing unrelated regions.
    body = sc.objects["body"]
    mesh = body.data
    corner = array(mesh.loops, "vertex_index", 1, "i")
    start = array(mesh.polygons, "loop_start", 1, "i")
    z = array(mesh.attributes["coat_zone"].data, "value", 1, "i")
    attr(mesh, "shell_id", z[corner[start]], "INT", "FACE")
    sc.view_settings.view_transform = "Raw"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.use_white_balance = False
    sc.render.dither_intensity = 0.0
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.render.image_settings.color_depth = "8"
    for obj in sc.objects:
        if obj.type not in ("MESH", "CURVES"):
            continue
        hair = obj.type == "CURVES"
        g = Graph("Surface ID " + obj.name)
        index = (
            g.attribute("zone" if hair else "shell_id", "Fac")
            if hair or obj == body
            else float(len(ZONES) + int(not obj.get("lidRig")))
        )
        value = g.math("MULTIPLY", g.math("ADD", index, 1.0), 1 / 32)
        rgb = g.node("CombineXYZ")
        g.put(rgb.inputs[int(hair)], value)
        # Blue isolates the pale sample within a multicolor region. Keep the
        # primary IDs untouched for the visible-skin calculation.
        if obj.get("lidRig"):
            pale = g.math("LESS_THAN", g.attribute("lash", "Fac"), 0.25)
            g.put(rgb.inputs[2], pale)
        elif obj == body or hair:
            pigment = g.attribute("coat_color" if hair else "root_color")
            channels = g.node("SeparateXYZ", Vector=pigment)
            pale = g.math(
                "GREATER_THAN",
                channels.outputs["Z"],
                g.math("MULTIPLY", 0.62, channels.outputs["X"]),
            )
            g.put(rgb.inputs[2], pale)
        mat = g.finish(g.node("Emission", Color=rgb.outputs[0]).outputs[0])
        for j in range(len(obj.data.materials)):
            obj.data.materials[j] = mat


def diagnostic(sc, out, px, brief=False):
    id_materials(sc)
    views = ["side", "three_quarter"]
    if not brief:
        views.extend(["front", "back", "profile"])
    render(sc, out, views, px, 1, "id-")
    sc.objects["Hypnopet coat"].hide_render = True
    render(sc, out, ["side", "three_quarter"], px, 1, "skin-")


if __name__ == "__main__":
    path = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    bpy.ops.wm.open_mainfile(filepath=str(path / "furred.blend"))
    diagnostic(bpy.context.scene, path, 1280)
