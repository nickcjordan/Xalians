"""Render Cycles frames or measure a posed frame at each master resolution."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from emission import extract, store_emit, valid_emit
from journal import control_state, publish, recover
from scene import pose, render_settings
from plan import axes, project, SOCKETS, layer_path, layer_samples, seed


def peak_mib():
    class Counters(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("faults", ctypes.c_ulong),
                    ("peak", ctypes.c_size_t), ("rest", ctypes.c_size_t * 7)]

    info = Counters()
    get = ctypes.windll.psapi.GetProcessMemoryInfo
    get.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    if not get(ctypes.c_void_p(-1), ctypes.byref(info), ctypes.sizeof(info)):
        raise ctypes.WinError()
    return round(info.peak / 2**20, 1)


def draw(scene, target, samples, emit=False, horn=False):
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".part.png")
    scene.cycles.samples = samples
    scene.render.filepath = str(temp)
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise RuntimeError("Render canceled")
    if emit:
        # Reuse this render result. The temporary multilayer file never enters the cache key.
        result = bpy.data.images["Render Result"]
        exr = target.with_suffix(".part.exr")
        fmt = scene.render.image_settings
        try:
            fmt.media_type = "MULTI_LAYER_IMAGE"
            fmt.file_format = "OPEN_EXR_MULTILAYER"
            fmt.use_exr_interleave = True
            fmt.color_depth = "16"
            fmt.exr_codec = "NONE"
            result.save_render(str(exr), scene=scene)
            values = extract(exr, (scene.render.resolution_x, scene.render.resolution_y), horn)
            store_emit(target, values)
        finally:
            fmt.media_type = "IMAGE"
            fmt.file_format = "PNG"
            fmt.color_mode = "RGBA"
            fmt.color_depth = "8"
            fmt.compression = 15
            exr.unlink(missing_ok=True)
    return target


def frame_camera(scene, facing, info, scale):
    cam = scene.objects[facing]
    w, h = info["canvas"]
    ox, oy = info["origin"]
    ppm = scale * 400
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = w, h
    cam.data.type = "ORTHO"
    cam.data.shift_x = cam.data.shift_y = 0
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.ortho_scale = w / ppm
    rotation = Matrix(axes(info["azimuthDeg"], info["elevationDeg"]).T.tolist())
    transform = rotation.to_4x4()
    transform.translation = rotation @ Vector(((w/2 - ox)/ppm, (oy - h/2)/ppm, 2.5))
    cam.matrix_world = transform
    bpy.context.view_layer.update()


def check_projection(scene, dg, frame, info, scale):
    w, h = info["canvas"]
    for key in SOCKETS:
        point = scene.objects[key].evaluated_get(dg).matrix_world.translation
        x, y, _ = world_to_camera_view(scene, scene.camera, point)
        expected = project(frame["sockets"][key], info, scale)
        if max(abs(x*w - expected[0]), abs((1-y)*h - expected[1])) > 0.01:
            raise ValueError(f"Projection mismatch {key}: {x*w}, {(1-y)*h} versus {expected}")


def live_control(scene, out):
    while True:
        try:
            threads = control_state(out / "control.json")
        except (OSError, KeyError, ValueError) as exc:
            print("Waiting for valid control.json", exc, flush=True)
            time.sleep(2)
            continue
        if threads == 0:
            return False
        if threads is not None:
            if threads != scene.render.threads:
                scene.render.threads = threads
                print("Threads", threads, flush=True)
            return True
        time.sleep(2)


def queue(scene, out):
    batch = json.loads((out / "queue.json").read_text())
    measure = json.loads((out / "measure.json").read_text())
    cache = out / "cache"
    recover(cache / "times.jsonl")
    (out / "blender.pid").write_text(str(os.getpid()))
    if batch["bounces"]:
        scene.cycles.max_bounces = scene.cycles.transmission_bounces = batch["bounces"]
    for done, (name, facing, index, layer) in enumerate(batch["pending"], batch["cached"] + 1):
        if not live_control(scene, out):
            print("Stopped before", name, facing, index, flush=True)
            return
        start = time.perf_counter()
        info = measure["facings"][facing]
        frame = measure["frames"][name][index]
        dg = pose(scene, name, index)
        frame_camera(scene, facing, info, measure["scale"])
        check_projection(scene, dg, frame, info, measure["scale"])
        updated = time.perf_counter()
        target = layer_path(cache, name, facing, index, layer)
        scene.cycles.seed = seed(layer)
        spp = layer_samples(batch, index, batch["passes"])[layer-1]
        draw(scene, target, spp, batch.get("emit", False), batch.get("hornMask", False))
        publish(cache, dict(clip=name, facing=facing, index=index, samples=spp,
                           layer=layer, seed=scene.cycles.seed, threads=scene.render.threads,
                           device=scene.cycles.device, seconds=round(time.perf_counter() - start, 4),
                           update=round(updated - start, 4), peakMiB=peak_mib(),
                           done=done, total=batch["total"], pid=os.getpid()), target)


def bounce_trial(scene, out):
    folder = out / "bounce"
    folder.mkdir(exist_ok=True)
    (folder / "times.jsonl").write_bytes(b"")
    scene.camera = scene.objects["three_quarter"]
    scene.camera.data.sensor_fit = "HORIZONTAL"
    scene.camera.data.ortho_scale = 0.8
    scene.render.resolution_x = scene.render.resolution_y = 1280
    for count in (scene.cycles.max_bounces, 6, 4):
        scene.cycles.max_bounces = scene.cycles.transmission_bounces = count
        pose(scene, "idle", 0)
        start = time.perf_counter()
        pose(scene, "idle", 12)
        update = time.perf_counter() - start
        target = draw(scene, folder / f"bounces-{count}.png", 16)
        publish(folder, dict(bounces=count, update=update, seconds=time.perf_counter() - start), target)


def benchmark(scene, folder, counts):
    # Force a motion update between views. Each facing repeats the same pose across trials.
    folder.mkdir(exist_ok=True)
    (folder / "times.jsonl").write_bytes(b"")
    for samples in counts:
        for scale in (2, 4):
            for facing, index in [("side", 0), ("three_quarter", 12)]:
                start = time.perf_counter()
                scene.camera = scene.objects[facing]
                scene.camera.data.sensor_fit = "HORIZONTAL"
                scene.camera.data.ortho_scale = 0.8
                scene.render.resolution_x = scene.render.resolution_y = scale * 320
                pose(scene, "idle", index)
                update = time.perf_counter() - start
                target = draw(scene, folder / f"{facing}-{scale}x-{samples}.png", samples)
                publish(folder, dict(facing=facing, index=index, scale=scale, samples=samples,
                                    update=update, seconds=time.perf_counter() - start, peakMiB=peak_mib()), target)


def glow_proof(scene, out, samples):
    """Override only the two glow controls in memory, outside the production cache."""
    from transfer import gate
    source = json.loads((out / "source.json").read_text())
    measure = json.loads((out / "measure.json").read_text())
    gate(out, source, measure)
    if not source.get("emit") or not bpy.context.view_layer.use_pass_emit:
        raise ValueError("Assemble with --emit before running the proof")
    folder = out / "proof"
    folder.mkdir(exist_ok=True)
    rig = scene.objects["rig"]
    poses = [("sig.empathic-steadying", 20), ("sig.chromatic-horn-trance", 18),
             ("sig.chromatic-horn-trance", 24), ("act.heavy", 15), ("idle", 0)]
    for name, index in poses:
        action = bpy.data.actions[name]
        bag = action.layers[0].strips[0].channelbag(action.slots[0])
        for f in bag.fcurves:
            if f.data_path in ('["fur_glow"]', '["horn_glow"]'):
                f.mute = True
        dg = pose(scene, name, index)
        rig["fur_glow"], rig["horn_glow"] = (1.0, 0.0) if name == "idle" else (3.0, 1.0)
        rig.update_tag()
        bpy.context.view_layer.update()
        for facing, info in measure["facings"].items():
            target = layer_path(folder, name, facing, index, 1)
            if target.exists() and valid_emit(target, info["canvas"]):
                continue
            frame_camera(scene, facing, info, measure["scale"])
            check_projection(scene, dg, measure["frames"][name][index], info, measure["scale"])
            ev = rig.evaluated_get(dg)
            controls = {k: ev[k] for k in ("fur_glow", "horn_glow", "horn_phase")}
            if any(controls[k] != rig[k] for k in controls):
                raise ValueError(controls)
            print("PROOF", name, index, facing, controls, flush=True)
            start = time.perf_counter()
            draw(scene, target, samples, True)
            publish(folder, dict(clip=name, index=index, facing=facing, samples=samples,
                                 controls=controls, seconds=time.perf_counter()-start), target)


def horn_proof(scene, out, gain_check=False):
    """Test the AOV on real actions beside an existing approved glow cache."""
    from scene import add_horn_pass
    from transfer import gate
    source = json.loads((out/"source.json").read_text())
    measure = json.loads((out/"measure.json").read_text())
    gate(out, source, measure)
    if not source.get("hornMask"):
        add_horn_pass(scene)
    folder = out / ("gain-proof" if gain_check else "horn-proof")
    poses = ([("act.heavy", (15,)), ("sig.chromatic-horn-trance", (23,))] if gain_check else
             [("sig.chromatic-horn-trance", (19, 23, 27)), ("sig.empathic-steadying", (20,))])
    for name, indices in poses:
        for index in indices:
            dg = pose(scene, name, index)
            for view, info in measure["facings"].items():
                path = layer_path(folder, name, view, index, 1)
                if path.exists() and valid_emit(path, info["canvas"], True):
                    continue
                frame_camera(scene, view, info, measure["scale"])
                check_projection(scene, dg, measure["frames"][name][index], info, measure["scale"])
                start = time.perf_counter()
                draw(scene, path, 3, True, True)
                if not valid_emit(path, info["canvas"], True):
                    raise ValueError("Invalid proof render")
                publish(folder, dict(clip=name, facing=view, index=index, samples=3,
                                     seconds=time.perf_counter()-start), path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--threads", type=int, default=12)
    parser.add_argument("--horn-proof", action="store_true")
    parser.add_argument("--gain-proof", action="store_true", help="Two additional 3-sample comparisons outside Pass A")
    parser.add_argument("--glow-proof", type=int, metavar="SPP")
    parser.add_argument("--benchmark", nargs="+", type=int)
    parser.add_argument("--bounce-trial", action="store_true")
    parser.add_argument("--cost-dir", default="cost")
    parser.add_argument("--cycles-print-stats", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    out = args.out.resolve()
    print("Blender PID", os.getpid(), flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(out / "scene.blend"))
    scene = bpy.context.scene
    render_settings(scene, args.threads)
    if args.horn_proof or args.gain_proof:
        horn_proof(scene, out, args.gain_proof)
    elif args.glow_proof:
        glow_proof(scene, out, args.glow_proof)
    elif args.bounce_trial:
        bounce_trial(scene, out)
    elif args.benchmark:
        benchmark(scene, out / args.cost_dir, args.benchmark)
    else:
        queue(scene, out)


if __name__ == "__main__":
    main()
