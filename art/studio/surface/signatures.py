"""Render V3 coat intensities, full-density horn windows and real Emit channels."""

import argparse
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.apply import render
from surface.contact import controls


def ladder(scene, out, samples):
    for level in (1.0, 1.39, 2.0, 2.44, 2.7, 3.0):
        controls(scene, fur_glow=level, horn_glow=0, horn_phase=0)
        render(scene, out, ["side", "three_quarter"], 1280, samples, f"glow-{level}-")


def phases(scene, out, samples):
    # The master is 1280 px square. Crop on a multiple of four so both
    # reconstructions retain exactly the original origin and film density.
    r = scene.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = 320 / 1280, 640 / 1280
    r.border_min_y, r.border_max_y = 840 / 1280, 1160 / 1280
    for value in (0.0, 0.5, 1.0):
        for phase in (0.0, 0.115, 0.25, 0.5, 0.75):
            controls(scene, fur_glow=1, horn_glow=value, horn_phase=phase)
            render(
                scene, out, ["three_quarter"], 1280, samples, f"phase-{value}-{phase}-"
            )
    r.use_border = r.use_crop_to_border = False


def emit(scene, out, samples):
    r = scene.render
    assert scene.view_layers[0].use_pass_emit
    r.image_settings.media_type = "MULTI_LAYER_IMAGE"
    r.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    r.image_settings.color_depth = "32"
    r.image_settings.exr_codec = "NONE"
    r.resolution_x = r.resolution_y = 640
    scene.camera = scene.objects["three_quarter"]
    scene.cycles.samples = samples
    for level, horn in [(0, 0), (1, 0), (3, 1)]:
        controls(scene, fur_glow=level, horn_glow=horn, horn_phase=0.115)
        r.filepath = str(out / f"emit-{level}.exr")
        bpy.ops.render.render(write_still=True)
    r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format = "PNG"
    r.image_settings.color_depth = "8"
    r.image_settings.color_mode = "RGBA"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--samples", type=int, default=9)
    parser.add_argument("--tasks", default="emit,phases,ladder")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    bpy.ops.wm.open_mainfile(filepath=str(args.work / "furred.blend"))
    for task in args.tasks.split(","):
        {"phases": phases, "emit": emit, "ladder": ladder}[task](
            bpy.context.scene, args.work, args.samples
        )
