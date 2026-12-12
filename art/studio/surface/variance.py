"""Compare direct-light sampling choices without denoising the result."""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.apply import render
from surface.review import controls, peak_mb

p = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.open_mainfile(filepath=str(p / "furred.blend"))
sc = bpy.context.scene
controls(sc, fur_glow=0, horn_glow=0)
print(
    "Cycles parameters",
    [k for k in dir(sc.cycles) if "sample" in k or "bounce" in k],
    flush=True,
)
for mat in bpy.data.materials:
    if mat.use_nodes:
        mat.cycles.emission_sampling = "NONE"
sc.cycles.use_light_tree = True
render(sc, p, ["side"], 1280, 10, "mis-")
print("PEAK", peak_mb(), flush=True)
h = bpy.data.materials["Honey | brushed fibers"]
next(node for node in h.node_tree.nodes if node.type == "MIX_SHADER").inputs[
    0
].default_value = 0.11
sc.cycles.sample_clamp_indirect = 1.25
sc.cycles.sample_clamp_direct = 6.0
render(sc, p, ["side"], 1280, 10, "soft-")
print("PEAK", peak_mb(), flush=True)
render(sc, p, ["side"], 1280, 22, "long-")
print("PEAK", peak_mb(), flush=True)
