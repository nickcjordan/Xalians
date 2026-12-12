"""Reopen one scene for each matched sampling, density and curve representation trial."""

import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.apply import render
from surface.binding import array, attr
from surface.contact import controls
from surface.coverage import diagnostic


def simplify(hair, quality, points):
    old = hair.data
    keep = np.random.default_rng(654).random(len(old.curves)) < quality
    data = bpy.data.hair_curves.new("Study")
    data.add_curves([points] * int(keep.sum()))
    for name, typ, domain, key, n, dtype in [
        ("position", "FLOAT_VECTOR", "POINT", "vector", 3, "f"),
        ("radius", "FLOAT", "POINT", "value", 1, "f"),
        ("zone", "INT", "CURVE", "value", 1, "i"),
        ("cream_fraction", "FLOAT", "CURVE", "value", 1, "f"),
        ("coat_color", "FLOAT_COLOR", "CURVE", "color", 4, "f"),
        *[("offset_" + k, "FLOAT", "POINT", "value", 1, "f") for k in "xyz"],
        *[("weight_" + k, "FLOAT", "CURVE", "value", 1, "f") for k in "abc"],
        *[("vertex_" + k, "INT", "CURVE", "value", 1, "i") for k in "abc"],
    ]:
        if name not in old.attributes:
            continue
        vals = array(old.attributes[name].data, key, n, dtype)
        if domain == "POINT":
            vals = vals.reshape(len(keep), -1, n)
            u = np.linspace(0, vals.shape[1] - 1, points)
            vals = np.stack(
                [
                    vals[keep, int(t)]
                    if int(t) == t
                    else vals[keep, int(t)] * (1 - t % 1)
                    + vals[keep, int(t) + 1] * (t % 1)
                    for t in u
                ],
                1,
            )
        else:
            vals = vals[keep]
        if name == "radius":
            vals /= np.sqrt(quality)
        attr(data, name, vals, typ, domain)
    data.materials.append(old.materials[0])
    data.surface = old.surface
    hair.data = data
    bpy.data.hair_curves.remove(old)


def settings(sc):
    record = {}
    for group in ("render", "cycles", "cycles_curves"):
        obj = getattr(sc, group, None)
        if obj is None:
            continue
        for k in dir(obj):
            if not (
                "hair" in k
                or "curve" in k
                or group == "cycles_curves"
                and k in ("shape", "subdivisions")
            ):
                continue
            value = getattr(obj, k)
            if not isinstance(value, (str, float, int)):
                continue
            prop = obj.bl_rna.properties[k]
            record[group + "." + k] = [
                value,
                [j.identifier for j in prop.enum_items] if prop.type == "ENUM" else [],
            ]
    return record


def set_mode(sc, thick):
    info = settings(sc)
    print("RNA", info, flush=True)
    for key, (_, choices) in info.items():
        group, k = key.split(".")
        obj = getattr(sc, group)
        if "RIBBONS" in choices and "THICK" in choices:
            setattr(obj, k, "THICK" if thick else "RIBBONS")
        elif "STRAND" in choices and "STRIP" in choices:
            setattr(obj, k, "STRAND" if thick else "STRIP")
        elif "subdiv" in k:
            setattr(obj, k, 1 if thick else 0)
    return settings(sc)


def trial(p):
    results = {}
    for label, quality, count, thick in [
        ("original", 1, 5, None),
        ("ribbon", 1, 5, False),
        ("short", 1, 3, False),
        ("mid", 0.75, 3, False),
        ("light", 0.5, 3, False),
        ("thick", 1, 5, True),
    ]:
        bpy.ops.wm.open_mainfile(filepath=str(p / "furred.blend"))
        sc = bpy.context.scene
        hair = sc.objects["Hypnopet coat"]
        controls(sc, fur_glow=0, horn_glow=0)
        config = settings(sc) if thick is None else set_mode(sc, thick)
        print("MODE", label, config, flush=True)
        if count != 5 or quality != 1:
            simplify(hair, quality, count)
        folder = p / label
        folder.mkdir(exist_ok=True)
        t = time.perf_counter()
        render(sc, folder, ["side"], 1280, 5)
        results[label] = {
            "seconds": time.perf_counter() - t,
            "count": len(hair.data.curves),
            "quality": quality,
            "points": count,
            "config": config,
        }
        (p / "efficiency.json").write_text(json.dumps(results, indent=2))
        if label in ("short", "mid", "light", "ribbon"):
            diagnostic(sc, folder, 1280, brief=True)


if __name__ == "__main__":
    p = Path(sys.argv[sys.argv.index("--") + 1])
    trial(p)
    from surface.layers import layers

    bpy.ops.wm.open_mainfile(filepath=str(p / "furred.blend"))
    sc = bpy.context.scene
    controls(sc, fur_glow=0, horn_glow=0)
    controls(sc, mouth=1)
    render(sc, p, ["side", "three_quarter"], 1280, 4, "pose-mouth-closed-")
    controls(sc, mouth=0, blink=1)
    render(sc, p, ["side", "three_quarter"], 1280, 4, "pose-blink-")
    controls(sc, blink=0)
    folder = p / "layers"
    folder.mkdir(exist_ok=True)
    report = {}
    for n in (1, 2, 3):
        report[n] = layers(sc, folder, "side", n, 3)
        (folder / "times.json").write_text(json.dumps(report, indent=2))
