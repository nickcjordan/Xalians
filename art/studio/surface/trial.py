"""Measure the bounce plateau and strand width at the actual master pitch."""

import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.apply import render
from surface.binding import array
from surface.review import controls, peak_mb

out = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.open_mainfile(filepath=str(out / "furred.blend"))
sc = bpy.context.scene
controls(sc, fur_glow=0, horn_glow=0)
print(
    "CURVES",
    [(k, getattr(sc.cycles, k)) for k in dir(sc.cycles) if "curve" in k],
    flush=True,
)
sc.cycles.use_denoising = False
c = sc.cycles
r = sc.render
r.use_border = True
r.use_crop_to_border = False
r.border_min_x = 0.38
r.border_max_x = 0.62
r.border_min_y = 0.29
r.border_max_y = 0.76
for n in (2, 8, 16, 32):
    c.max_bounces = c.transmission_bounces = c.glossy_bounces = n
    render(sc, out, ["front"], 1280, 4, f"limit-{n}-")
    print("PEAK", peak_mb(), flush=True)
r.use_border = False
c.max_bounces = c.transmission_bounces = c.glossy_bounces = 8
coat = sc.objects["Hypnopet coat"]
a = coat.data.attributes["radius"]
old = array(a.data, "value", 1)
for mm in (0.3, 0.5, 0.8):
    thickness = np.linspace(mm, 0.10, 5, dtype="f") * 0.0005
    a.data.foreach_set("value", np.tile(thickness, len(old) // 5))
    coat.data.update_tag()
    bpy.context.view_layer.update()
    render(sc, out, ["side"], 1280, 3, f"width-{mm}-")
for n in [1, 6]:
    render(sc, out, ["side"], 1280, n, f"spp-{n}-")
