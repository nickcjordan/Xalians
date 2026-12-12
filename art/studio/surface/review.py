"""Reopen the actual saved scene for pose, lighting, timing and coverage probes."""

import argparse
import ctypes
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.apply import camera, render
from surface.binding import array
from surface.coat import ZONES
from surface.contact import controls, crossing_ids, oral_triangles

# center in mm, horizontal bearing, elevation and field width in mm
CROPS = {
    "face": ((0, -192, 424), 0, 0, 284),
    "portrait": ((0, -182, 415), 41, 8, 276),
    "eye": ((44, -226, 437), 20, 2, 119),
    "ear": ((169, -35, 316), 28, 0, 529),
    "ruff": ((0, -131, 222), 8, 0, 227),
    "forepaws": ((0, -140, 78), 16, 7, 245),
    "pads": ((106, 115, 31), 18, -83, 239),
    "tail": ((0, 236, 254), 147, 9, 179),
    "crest": ((0, -166, 566), 37, 5, 245),
    "stripe": ((0, 75, 276), 131, 54, 386),
    "smile": ((0, -245, 372), 90, 5, 139),
    "mouth": ((0, -252, 373), 9, -2, 122),
    "hind": ((94, 113, 72), 81, 4, 282),
}


def poses(sc, path, card, samples, probe=False):
    from readiness import rig_test

    card = json.loads(card.read_text())
    rig = sc.objects["rig"]
    if rig.animation_data:
        rig.animation_data.action = None
    hair = sc.objects["Hypnopet coat"]
    bones = [{"name": name} for name in card["poseOrder"]]
    checks = {}
    pose_settings = {
        **card["poseControls"],
        "rest": {"mouth": 1, "blink": 0, "breath": 0},
        "inhale": {"mouth": 1, "blink": 0, "breath": 0.5},
        "blink": {"mouth": 1, "blink": 1, "breath": 0},
    }
    controls(sc, fur_glow=0, horn_glow=0, horn_phase=0)
    bind = hair.data.attributes
    idx = np.array([array(bind["vertex_" + k].data, "value", 1, "i") for k in "abc"]).T
    weights = np.array([array(bind["weight_" + k].data, "value", 1) for k in "abc"]).T
    zone = array(bind["zone"].data, "value", 1, "i")
    near = np.isin(zone, [ZONES.index(k) for k in ["muzzle", "mask", "cheek"]])
    near |= array(bind["guard_lock"].data, "value", 1) > 0.5
    triangles = oral_triangles(sc.objects["body"].data)
    for name, settings in pose_settings.items():
        hair.hide_viewport = True
        controls(sc, mouth=0, breath=0, blink=0)
        rig_test.pose(
            rig,
            bones,
            [
                s
                for s in card["poses"].get(name, [])
                if s[0] not in ("jaw", "chest", "spine", "tongue1", "tongue2")
            ],
        )
        for b in ["jaw", "chest", "spine"]:
            bone = rig.pose.bones[b]
            axis = bone.bone.matrix_local.to_3x3().inverted() @ Vector((1.0, 0.0, 0.0))
            bone.rotation_axis_angle[1:] = axis
        hair.hide_viewport = False
        start = time.perf_counter()
        controls(sc, **settings)
        dg = bpy.context.evaluated_depsgraph_get()
        active = hair.evaluated_get(dg).data
        seconds = time.perf_counter() - start
        from surface.strands import unpack

        lengths = array(bind["point_count"].data, "value", 1, "i")
        points = unpack(array(active.attributes["position"].data, "vector"), lengths)
        skin = array(sc.objects["body"].evaluated_get(dg).data.vertices, "co")
        roots = np.einsum("ij,ijk->ik", weights, skin[idx])
        roots[:, 2] = np.maximum(roots[:, 2], 0.0003)
        err = np.linalg.norm(roots - points[:, 0], axis=1)
        assert np.isfinite(points).all() and err.max() < 1e-6, name
        face = points[near]
        eye_gap = (
            min(
                np.linalg.norm(
                    face
                    - np.array(
                        sc.objects["eye-" + side]
                        .evaluated_get(dg)
                        .matrix_world.translation
                    ),
                    axis=2,
                ).min()
                for side in ("left", "right")
            )
            - 0.03825
        )
        if eye_gap <= 0:
            raise AssertionError(f"{name} intersects the eye sphere")
        collisions = {}
        surfaces = {"oral": (skin, triangles)}
        for obj in sc.objects:
            if obj.get("lidRig"):
                lid = obj.evaluated_get(dg)
                verts = array(lid.data.vertices, "co")
                mat = np.asarray(lid.matrix_world)
                world = verts @ mat[:3, :3].T + mat[:3, 3]
                surfaces[obj.name] = (
                    world,
                    array(lid.data.loop_triangles, "vertices", 3, "i"),
                )
        for label, (verts, tri) in surfaces.items():
            hit = crossing_ids(face, verts, tri)
            collisions[label] = len(hit)
            if len(hit):
                print("Crossings", name, label, len(hit), face[hit[:3], 0], flush=True)
                np.save(path / f"hits-{name}-{label}.npy", np.flatnonzero(near)[hit])
        checks[name] = dict(
            settings,
            crossings=collisions,
            seconds=seconds,
            root_max_mm=float(err.max() * 1000),
            eye_gap_mm=float(eye_gap * 1000),
        )
        (path / ("probe.json" if probe else "pose-checks.json")).write_text(
            json.dumps(checks, indent=2)
        )
        del skin, roots, points
        if probe:
            if name in ["blink", "mouth-closed", "rest"]:
                render(
                    sc,
                    path,
                    ["smile", "face"] if name == "rest" else ["face"],
                    600,
                    samples,
                    "probe-" + name + "-",
                )
            continue
        render(sc, path, ["side", "three_quarter"], 1280, samples, "pose-" + name + "-")
        if name in ["blink", "mouth-open", "mouth-closed", "inhale", "rest"]:
            render(sc, path, ["face"], 600, samples, "pose-" + name + "-")


def glow(sc, out, samples, reuse_off=False):
    levels = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0]
    if reuse_off:
        import shutil

        cost = json.loads((out / "cost4.json").read_text())
        for view in ("side", "three_quarter"):
            film = out / f"cost4-{view}.png"
            if (
                film.stat().st_mtime < (out / "furred.blend").stat().st_mtime
                or cost[view]["samples"] != samples
            ):
                raise ValueError(
                    "Run cost4 first on the current scene at the same sample count"
                )
            shutil.copy2(film, out / f"glow-0.0-{view}.png")
        levels = levels[1:]
    for glow in levels:
        controls(sc, fur_glow=glow, horn_glow=0.0)
        render(sc, out, ["side", "three_quarter"], 1280, samples, f"glow-{glow}-")
    for level in [0.0, 0.5, 1.0, 2.0, 3.0]:
        for phase in [0.0, 0.25, 0.5, 0.75]:
            controls(sc, fur_glow=1.0, horn_glow=level, horn_phase=phase)
            render(sc, out, ["crest"], 384, samples, f"phase-{level}-{phase}-")


def peak_mb():
    class Counters(ctypes.Structure):
        _fields_ = [
            ("size", ctypes.c_ulong),
            ("faults", ctypes.c_ulong),
            ("peak", ctypes.c_size_t),
            ("other", ctypes.c_size_t * 7),
        ]

    mem = Counters()
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(Counters),
        ctypes.c_ulong,
    ]
    if not ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.windll.kernel32.GetCurrentProcess(),
        ctypes.byref(mem),
        ctypes.sizeof(mem),
    ):
        raise OSError("GetProcessMemoryInfo")
    return round(mem.peak / 2**20, 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("tasks")
    p.add_argument("--card", type=Path)
    p.add_argument("--cycles-print-stats", action="store_true")
    p.add_argument("--samples", type=int, default=9)
    p.add_argument("--px", type=int, default=640)
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    path = args.out.resolve()
    bpy.ops.wm.open_mainfile(filepath=str(path / "furred.blend"))
    sc = bpy.context.scene
    saved = {
        "rig": {
            k: float(sc.objects["rig"][k])
            for k in ("fur_glow", "horn_glow", "horn_phase")
        },
        "mouth": float(sc.objects["rig"]["mouth"]),
        "emit_pass": sc.view_layers[0].use_pass_emit,
        "threads": sc.render.threads,
        "device": sc.cycles.device,
        "samples": sc.cycles.samples,
        "frame": sc.frame_current,
        "camera": sc.camera.name,
        "width": sc.render.resolution_x,
        "height": sc.render.resolution_y,
        "transparent": sc.render.film_transparent,
    }
    (path / "saved-settings.json").write_text(json.dumps(saved, indent=2))
    controls(sc, fur_glow=0, horn_glow=0, horn_phase=0)
    n = args.samples
    for key, (pos, az, el, size) in CROPS.items():
        camera(sc, key, az, el, 0.001 * size, Vector(pos) * 0.001)
    for task in args.tasks.split(","):
        if task == "contact":
            rig = sc.objects["rig"]
            if rig.animation_data:
                rig.animation_data.action = None
            for name, blink, mouth in [("blink", 1, 1), ("mouth-closed", 0, 1)]:
                controls(sc, blink=blink, mouth=mouth, breath=0)
                render(
                    sc, path, ["side", "three_quarter"], 1280, n, "pose-" + name + "-"
                )
            controls(sc, blink=0, mouth=1)
        elif task == "open":
            controls(sc, mouth=0)
            render(sc, path, ["side", "three_quarter", "front"], 1280, n, "open-")
            controls(sc, mouth=1)
        elif task == "detail":
            render(sc, path, CROPS, args.px, n)
        elif task == "bare":
            sc.objects["Hypnopet coat"].hide_render = True
            render(
                sc,
                path,
                ["front", "profile", "back", "face", "portrait"],
                args.px,
                n,
                "bare-",
            )
            sc.objects["Hypnopet coat"].hide_render = False
        elif task in ("posed", "probe"):
            poses(sc, path, args.card, n, task == "probe")
        elif task in ("glow", "glow-after-cost4"):
            glow(sc, path, n, task == "glow-after-cost4")
        elif task in ("cost2", "cost4"):
            cost = {}
            for view in ["side", "three_quarter"]:
                start = time.perf_counter()
                render(sc, path, [view], int(task[-1]) * 320, n, task + "-")
                cost[view] = {
                    "seconds": time.perf_counter() - start,
                    "process_peak_MiB": peak_mb(),
                    "samples": n,
                }
            (path / (task + ".json")).write_text(json.dumps(cost, indent=2))
        elif task == "coverage":
            from surface.coverage import diagnostic

            diagnostic(sc, path, 1280)
        else:
            render(sc, path, [task], args.px, n)


if __name__ == "__main__":
    main()
