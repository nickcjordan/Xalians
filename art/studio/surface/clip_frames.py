"""Attach the official action library in memory and check the selected 24 fps frames."""

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.apply import render
from surface.binding import array
from surface.coat import ZONES
from surface.contact import crossing_ids, oral_triangles
from surface.coverage import id_materials
from surface.strands import unpack

VIEWS = ["side", "three_quarter"]


def attach(sc, path, output, verify):
    spec = importlib.util.spec_from_file_location(
        "clip_transfer", path / "rig_bridge.py"
    )
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    rig = sc.objects["rig"]
    clips = json.loads((path / "clips.json").read_text())
    names = [x["name"] for x in clips]
    with bpy.data.libraries.load(str(path / "animated.blend"), link=False) as (_, dest):
        dest.actions = names.copy()
    actions = dict(zip(names, dest.actions, strict=True))
    bridge.install(rig)
    sc.render.fps = 24
    sc.render.fps_base = 1
    if verify:
        # The consumer check is for the matching skin, channels and matrices.
        # Suspend the coat during the transfer sweep, then check it separately.
        hair = sc.objects["Hypnopet coat"]
        hair.hide_viewport = True
        try:
            results = bridge.check(rig, sc.objects["body"], path, actions)
            (output / "bridge.json").write_text(json.dumps(results, indent=2))
        finally:
            hair.hide_viewport = False
    return actions


def selected(path):
    with np.load(path / "reference.npz", allow_pickle=False) as d:
        idx = d["bones"].tolist().index("head")
        rot = d["held"][:, idx, :3, :3] @ d["idle"][0, idx, :3, :3].T
        glance = int(np.argmax(-rot[:, 0, 1]))
        return {
            "idle": 0,
            "guard": 6,
            "act.heavy": 12,
            "hurt": 4,
            "sig.empathic-steadying": 20,
            "sig.chromatic-horn-trance": 26,
            "held": glance,
            "faint": len(d["faint"]) - 1,
        }


def world(ob, xyz):
    mat = np.asarray(ob.matrix_world, dtype="f")
    return xyz @ mat[:3, :3].T + mat[:3, 3]


def showcase():
    # Zero-based samples. The heavy action emits at 620 ms.
    return {
        "sig.empathic-steadying": 20,
        "act.heavy": round(0.620 * 24),
        "sig.chromatic-horn-trance": 26,
        "sig.chromatic-horn-trance@20": 20,
        "guard": 6,
        "faint": None,
        "idle": 0,
        "hurt": 4,
    }


def close_idle(action):
    """Mute the locally appended legacy idle mouth after transfer checks."""
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    if curve.data_path == '["mouth"]':
                        curve.mute = True
    action.update_tag()


def proof(sc, path, out, spp, verify, only=None, *, signature=False):
    rig, body, hair = (sc.objects[n] for n in ("rig", "body", "Hypnopet coat"))
    actions = attach(sc, path, out, verify)
    frames = selected(path)
    if signature:
        frames = {**showcase(), "faint": frames["faint"]}
        close_idle(actions["idle"])
    if only:
        # The V4 greeting reaches its widest opening 375 ms into the clip.
        if "emote.happy" in only.split(","):
            frames["emote.happy"] = 9
        frames = {k: frames[k] for k in only.split(",")}
    bind = hair.data.attributes
    idx = np.stack(
        [array(bind["vertex_" + s].data, "value", 1, "i") for s in "abc"], axis=1
    )
    bary = np.stack(
        [array(bind["weight_" + s].data, "value", 1) for s in "abc"], axis=1
    )
    lengths = array(bind["point_count"].data, "value", 1, "i")
    starts = np.cumsum(lengths, dtype=np.int64) - lengths
    zone = array(bind["zone"].data, "value", 1, "i")
    near = np.isin(zone, [ZONES.index(k) for k in ("muzzle", "cheek", "mask")])
    near |= array(bind["guard_lock"].data, "value", 1) > 0.5
    oral = oral_triangles(body.data)
    base = {view: sc.objects[view].matrix_world.copy() for view in VIEWS}

    def set_frame(name):
        rig.animation_data.action = actions[name.split("@", 1)[0]]
        sc.frame_set(frames[name] + 1)
        # The original V3 idle opens the mouth. Show the closed idle
        # requested for production only after the untouched transfer sweep.
        if name == "idle" and signature:
            rig["mouth"] = 1.0
            rig.update_tag()
        bpy.context.view_layer.update()

    def draw(row, prefix, n):
        for view in VIEWS:
            cam = sc.objects[view]
            field = row[view]
            cam.location = base[view].translation + base[view].to_3x3() @ Vector(
                (*field["offset_m"], 0)
            )
            cam.data.ortho_scale = field["pixels"] / 1600
            render(sc, out, [view], field["pixels"], n, prefix)
            current = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
            for key, value in row["controls"].items():
                if abs(current[key] - value) > 1e-5:
                    raise RuntimeError(f"{prefix}{view} changed {key} during render")

    rows = {}
    for name, i in frames.items():
        start = time.perf_counter()
        set_frame(name)
        dg = bpy.context.evaluated_depsgraph_get()
        fibers = hair.evaluated_get(dg)
        seconds = time.perf_counter() - start
        skin = body.evaluated_get(dg)
        v = world(skin, array(skin.data.vertices, "co"))
        expected = np.einsum("ij,ijk->ik", bary, v[idx])
        expected[:, 2] = np.maximum(expected[:, 2], 0.0003)
        xyz = array(fibers.data.attributes["position"].data, "vector")
        xyz = world(fibers, xyz)
        assert np.isfinite(xyz).all()
        err = float(np.linalg.norm(expected - xyz[starts], axis=1).max() * 1000)
        radius = array(fibers.data.attributes["radius"].data, "value", 1)
        face = unpack(xyz, lengths)[near]
        eye_gap = (
            min(
                float(
                    np.linalg.norm(
                        face
                        - np.array(
                            sc.objects["eye-" + side]
                            .evaluated_get(dg)
                            .matrix_world.translation
                        ),
                        axis=2,
                    ).min()
                )
                for side in ("left", "right")
            )
            * 1000
            - 38.25
        )
        control = {
            k: float(rig.evaluated_get(dg)[k])
            for k in ("mouth", "blink", "breath", "fur_glow", "horn_glow", "horn_phase")
        }
        hit = {"oral": len(crossing_ids(face, v, oral))}
        for obj in sc.objects:
            if obj.get("lidRig"):
                lid = obj.evaluated_get(dg)
                verts = world(lid, array(lid.data.vertices, "co"))
                hit[obj.name] = len(
                    crossing_ids(
                        face, verts, array(lid.data.loop_triangles, "vertices", 3, "i")
                    )
                )
        row = {
            "index": i,
            "frame": i + 1,
            "seconds": seconds,
            "controls": control,
            "root_max_mm": err,
            "eye_gap_mm": eye_gap,
            "crossings": hit,
            "floor_mm": float(xyz[:, 2].min() * 1000),
            "radius_floor_mm": float((xyz[:, 2] - radius).min() * 1000),
        }
        for view in VIEWS:
            projection = base[view].inverted()
            mat = np.asarray(projection, dtype="f")
            layout = np.vstack([xyz, v]) @ mat[:2, :3].T + mat[:2, 3]
            lo, hi = layout.min(axis=0), layout.max(axis=0)
            offset = np.where(
                np.maximum(abs(lo), abs(hi)) > 0.388,
                np.round((lo + hi) * 800) / 1600,
                0.0,
            )
            needed = 2 * np.maximum(abs(lo - offset), abs(hi - offset)).max() + 0.015
            row[view] = {
                "offset_m": offset.tolist(),
                "pixels": max(1280, 32 * int(np.ceil(needed * 50))),
            }
            del layout
        rows[name] = row
        print("POSE", name, row, flush=True)
        (out / "clips.json").write_text(json.dumps(rows, indent=2))
        del xyz, v, face, radius, expected
        if spp:
            draw(row, name + "-", spp)
    if spp:
        id_materials(sc)
        for name, row in rows.items():
            set_frame(name)
            draw(row, "id-" + name + "-", 1)
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("library", type=Path)
    p.add_argument("--samples", type=int, default=6)
    p.add_argument("--skip-bridge-check", action="store_true")
    p.add_argument("--only")
    p.add_argument("--showcase", action="store_true")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    out = args.work / "clips"
    out.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(args.work / "furred.blend"))
    proof(
        bpy.context.scene,
        args.library,
        out,
        args.samples,
        not args.skip_bridge_check,
        args.only,
        signature=args.showcase,
    )
