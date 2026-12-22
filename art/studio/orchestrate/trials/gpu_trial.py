"""Draw run E sprite views on the GPU with run E's own drawing code. Runs inside Blender (see trial_blender.py).

    blender -b --factory-startup ... --python gpu_trial.py -- --scene COPY.blend --run-e DIR --sprites DIR
        --views views.json --percent 100 --out DIR --device OPTIX

Only the device changes. Poses, cameras, face modes, samples, seed, film and output settings come from run E's
render.py, imported read only. Views go to <out>/<clip>/<facing>/<index>/001.png, rows to <out>/times.jsonl and
the setup to <out>/setup.json. trial_blender.py adds the split that only the Cycles log reports.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True      # the imported folder belongs to another session

import bpy

SAMPLES, THREADS = 9, 22
MODULES = ("render", "scene", "plan", "emission", "journal")


def digest(path):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def check_paths(original):
    """A copied scene resolves // paths from its new folder. Stop if one worked beside the original only."""
    for path in bpy.utils.blend_paths(absolute=False):
        if path.startswith("//") and (original / path[2:]).exists() and not Path(bpy.path.abspath(path)).exists():
            raise ValueError(f"The scene copy lost {path}")


def use_gpu(scene, wanted):
    """Enable the GPU entries of one backend and nothing else. OptiX first, CUDA only when OptiX is not offered."""
    bpy.context.preferences.use_preferences_save = False
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.refresh_devices()
    offered = {}
    for backend in ("OPTIX", "CUDA"):
        try:
            offered[backend] = [d.name for d in prefs.get_devices_for_type(backend) if d.type == backend]
        except (TypeError, ValueError) as exc:
            print("Backend not offered", backend, exc, flush=True)
            offered[backend] = []
    backend = wanted if offered[wanted] else "CUDA"
    if not offered[backend]:
        raise RuntimeError(f"No GPU offered: {offered}")
    prefs.compute_device_type = backend
    for device in prefs.devices:
        device.use = device.type == backend
    active = [(d.type, d.name) for d in prefs.devices if d.use]
    if len(active) != 1 or not prefs.has_active_device():
        raise RuntimeError(f"Expected exactly one GPU, got {active}")
    scene.cycles.device = "GPU"
    return dict(backend=backend, name=active[0][1], offered=offered)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for name in ("--scene", "--run-e", "--sprites", "--views", "--out"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument("--percent", type=int, required=True)
    parser.add_argument("--device", choices=("OPTIX", "CUDA", "CPU"), default="OPTIX")
    parser.add_argument("--layer", type=int, default=1)      # 2 draws the same view with run E's second seed
    parser.add_argument("--cycles-print-stats", action="store_true")      # read by the Cycles add-on
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.scene.resolve().is_relative_to(args.run_e.resolve()):
        raise ValueError("Open a copy, never run E's scene in place")
    sys.path.insert(0, str(args.sprites))
    import render                     # run E's drawing code

    start = time.perf_counter()
    bpy.ops.wm.open_mainfile(filepath=str(args.scene))
    opened = time.perf_counter() - start
    check_paths(args.run_e)
    scene = bpy.context.scene
    render.render_settings(scene, THREADS)
    # CPU is the noise-floor step only: run E's own settings, untouched.
    device = dict(backend="CPU", name="CPU") if args.device == "CPU" else use_gpu(scene, args.device)
    scene.render.resolution_percentage = args.percent
    full = args.percent == 100

    measure = json.loads((args.run_e / "measure.json").read_text())
    views = json.loads(args.views.read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "times.jsonl").write_bytes(b"")
    curves = scene.cycles_curves
    setup = dict(device=device, layer=args.layer, percent=args.percent, samples=SAMPLES, threads=THREADS, openSeconds=round(opened, 2),
                 blender=bpy.app.version_string, persistentData=scene.render.use_persistent_data,
                 curves=dict(shape=curves.shape, subdivisions=curves.subdivisions), bounces=scene.cycles.max_bounces,
                 code={f"{m}.py": digest(args.sprites / f"{m}.py") for m in MODULES})
    (args.out / "setup.json").write_text(json.dumps(setup, indent=1))
    print("TRIAL", json.dumps(setup), flush=True)

    # From here on this is the body of render.queue() for one 9-sample pass, minus its queue and control files.
    switch = render.face_switch(scene)
    for number, view in enumerate(views):
        name, facing, index = view["clip"], view["facing"], view["index"]
        start = time.perf_counter()
        info, frame = measure["facings"][facing], measure["frames"][name][index]
        switch(view["faceMode"])
        dg = render.pose(scene, name, index)
        render.frame_camera(scene, facing, info, measure["scale"])
        render.check_projection(scene, dg, frame, info, measure["scale"])
        updated = time.perf_counter()
        target = render.layer_path(args.out, name, facing, index, args.layer)
        scene.cycles.seed = render.seed(args.layer)
        # run E's emission reader expects the full canvas, so the small step writes the PNG alone.
        render.draw(scene, target, SAMPLES, full, full, full)
        eyes = {}
        if full:
            # run E redraws when the lid state disagrees. Here a disagreement is a result, so it is only recorded.
            count = int(render.read_eye(target, info["canvas"]).sum())
            eyes = dict(eyePixels=count, lidState=render.lid_state(count, name, facing, frame["controls"]))
        render.publish(args.out, dict(clip=name, facing=facing, index=index, label=view["label"], number=number,
                                      percent=args.percent, samples=scene.cycles.samples, seed=scene.cycles.seed,
                                      backend=device["backend"], seconds=round(time.perf_counter() - start, 4),
                                      update=round(updated - start, 4), faceMode=view["faceMode"], **eyes,
                                      peakMiB=render.peak_mib()), target)
    print("TRIAL finished", len(views), "views", flush=True)


if __name__ == "__main__":
    main()
