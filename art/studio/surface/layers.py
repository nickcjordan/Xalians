"""Progressive CPU study using disjoint seeds and linear premultiplied film layers."""

import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.contact import controls


def layers(sc, p, view, spp, passes):
    sc.camera = sc.objects[view]
    sc.render.resolution_x = sc.render.resolution_y = 1280
    settings = sc.render.image_settings
    settings.color_mode = "RGBA"
    sc.cycles.samples = spp
    base = sc.cycles.seed
    accumulator = np.zeros(1280 * 1280 * 4, "f")
    buf = np.empty_like(accumulator)
    raw = p / f"{view}-layer.exr"
    result = []
    for j in range(passes):
        sc.cycles.seed = base + j
        settings.file_format = "OPEN_EXR"
        settings.color_depth = "32"
        sc.render.filepath = str(raw)
        start = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        seconds = time.perf_counter() - start
        img = bpy.data.images.load(str(raw), check_existing=False)
        assert img.alpha_mode == "PREMUL"
        img.pixels.foreach_get(buf)
        accumulator += buf
        img.pixels.foreach_set(accumulator / (j + 1))
        img.update()
        settings.file_format = "PNG"
        settings.color_depth = "8"
        img.save_render(str(p / f"{view}-{spp}-{j + 1}.png"), scene=sc)
        bpy.data.images.remove(img)
        raw.unlink()
        result.append(seconds)
        print("LAYER", view, spp, j + 1, seconds, flush=True)
    sc.cycles.seed = base
    return result


if __name__ == "__main__":
    p = Path(sys.argv[sys.argv.index("--") + 1])
    bpy.ops.wm.open_mainfile(filepath=str(p / "furred.blend"))
    sc = bpy.context.scene
    controls(sc, fur_glow=0, horn_glow=0)
    folder = p / "layers"
    folder.mkdir(exist_ok=True)
    report = {}
    for n in [1, 2, 3]:
        report[n] = layers(sc, folder, "side", n, 3)
        (folder / "times.json").write_text(json.dumps(report, indent=2))
