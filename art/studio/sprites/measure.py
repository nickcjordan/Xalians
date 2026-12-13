"""Sweep all source samples. Include evaluated fur tips and radii in the projected union."""
import argparse
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import FACINGS, SOCKETS, axes, canvas, extremes, include_floor
from transfer import digest, gate
from scene import array, pose, CONTROLS


def root_error(coat, points, body):
    """Measure each evaluated root against its barycentric anchor on the posed triangle."""
    attrs = coat.attributes
    n = len(coat.curves)
    predicted = np.zeros((n, 3), dtype="d")
    total = np.zeros(n, dtype="d")
    for key in "abc":
        weights = array(attrs["weight_" + key].data)
        ids = array(attrs["vertex_" + key].data, dtype="i")
        if weights.min() < -1e-6 or ids.min() < 0 or ids.max() >= len(body):
            raise ValueError("Invalid surface anchor")
        predicted += weights[:, None].astype("d") * body[ids]
        total += weights
    if np.max(np.abs(total - 1)) > 1e-6:
        raise ValueError("Barycentric weights do not sum to one")
    indices = array(coat.curve_offset_data, dtype="i")[:-1]
    err = np.linalg.norm(predicted - points[indices], axis=1)
    return dict(count=n, maxMm=float(err.max() * 1000), meanMm=float(err.mean() * 1000))


def geometry(scene, dg, bases, check):
    body = scene.objects["body"].evaluated_get(dg)
    skin = array(body.data.vertices, "co", 3)
    lows, highs = [], []
    roots = {}
    floor = {}
    for obj in scene.objects:
        if obj.hide_render or not obj.visible_camera or obj.type not in ("MESH", "CURVES"):
            continue
        ev = obj.evaluated_get(dg)
        data = ev.data
        transform = np.array(ev.matrix_world, "f")
        radius = 0
        if obj.type == "CURVES":
            points = array(data.attributes["position"].data, "vector", 3)
            radius = float(array(data.attributes["radius"].data).max())
            if check:
                if not np.allclose(transform, body.matrix_world):
                    raise ValueError("Root check requires common skin and strand coordinates")
                roots[obj.name] = root_error(data, points, skin)
        else:
            points = skin if obj.name == "body" else array(data.vertices, "co", 3)
        # Project directly from object space to avoid retaining world copies of the groom.
        projected = bases @ transform[:3, :3]
        shift = bases @ transform[:3, 3]
        lo, hi = [], []
        for direction in projected:
            channel = np.einsum("ij,j->i", points, direction)
            lo.append(channel.min())
            hi.append(channel.max())
        lows.append(np.array(lo) + shift - radius)
        highs.append(np.array(hi) + shift + radius)
        if obj.name == "body" or obj.type == "CURVES":
            floor[obj.name] = float((np.einsum("ij,j->i", points, transform[2, :3]).min()
                                     + transform[2, 3]) * 1000)
    bounds = np.stack([np.min(lows, 0), np.max(highs, 0)])
    if not np.isfinite(bounds).all() or (check and not roots):
        raise ValueError("Invalid geometry")
    return bounds, roots, floor


def measure(scene, row, bases, proof, bones, reference, probe=None):
    name = row["name"]
    frames, features = [], []
    start = time.perf_counter()
    for i in range(row["frames24"]):
        dg = pose(scene, name, i)
        rig = scene.objects["rig"].evaluated_get(dg)
        matrices = np.array([np.array(rig.pose.bones[b].matrix, "f") for b in bones])
        delta = np.abs(matrices - reference[i])
        if not delta.max() <= 1e-6:
            raise ValueError(f"{name} frame {i+1} motion mismatch {bones[delta.max((1, 2)).argmax()]} {delta.max()}")
        bounds, roots, floor = geometry(scene, dg, bases, (name, i) in proof)
        sockets = {s: list(scene.objects[s].evaluated_get(dg).matrix_world.translation) for s in SOCKETS}
        controls = {k: rig[k] for k in CONTROLS}
        landmarks = ["head", "pelvis", "ear2_L", "ear2_R", "ear4_L", "ear4_R",
                     "toes_L", "toes_R", "paw_L", "paw_R", "tail2"]
        feature = [x for b in landmarks for x in rig.pose.bones[b].tail]
        feature.extend(0.07 * controls[k] for k in CONTROLS)
        features.append(feature + sockets["emitter"])
        frames.append(dict(bounds=bounds.tolist(), sockets=sockets, controls=controls, roots=roots,
                           floorMm=floor, poseError=float(delta.max())))
        if probe is not None:
            frames[-1]["probe"] = probe.check(dg)
        if i % 10 == 0 or roots:
            print(name, i, round(time.perf_counter() - start, 2), controls, roots, flush=True)
    return frames, include_floor(frames, extremes(features))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--field", type=Path, help="Keep a previously measured canvas and ground")
    parser.add_argument("--side", nargs=2, type=float, default=[0, 5])
    parser.add_argument("--three-quarter", nargs=2, type=float, default=[40, 15])
    parser.add_argument("--scale", type=int, choices=[2, 4], default=2)
    parser.add_argument("--sweep", type=int, choices=range(1, 23), metavar="THREADS",
                        help="Test the same evaluated poses for strand crossings")
    a = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    out = a.out.resolve()
    source = json.loads((out / "source.json").read_text())
    rows = source["rows"]
    reference = np.load(out / "motion.npz")
    angles = dict(side=a.side, three_quarter=a.three_quarter)
    bases = np.vstack([axes(*angles[f])[:2] for f in FACINGS]).astype("f")
    counts = {row["name"]: row["frames24"] for row in rows}
    if set(counts) == {"emote.yawn"}:
        proof = {("emote.yawn", i) for i in (0, 12, 27, 43, counts["emote.yawn"]-1)}
    else:
        proof = {("idle", 0), ("idle", counts["idle"] // 2), ("move", counts["move"] // 2),
                 ("act.heavy", counts["act.heavy"] // 3), ("act.heavy", 2 * counts["act.heavy"] // 3)}
    for name in source.get("parent", {}).get("added", []):
        proof.add((name, counts[name] // 2))
    bpy.ops.wm.open_mainfile(filepath=str(out / "scene.blend"))
    scene = bpy.context.scene
    record = dict(scale=a.scale, angles=angles, frames={}, poses={})
    probe = None
    if a.sweep:
        from sweep import Probe
        library = out/"strand_probe.dll"
        record["probeKey"] = [source["sceneSha256"], digest(Path(__file__).with_name("sweep.py")), digest(library)]
        probe = Probe(scene, library, a.sweep)
    # Only the production eye pass runs a second measurement beside the strand sweep.
    parallel_bounds = source.get("eyeMask") and probe is None
    cache = out / ("bounds.partial.json" if parallel_bounds else "measure.partial.json")
    stamp = (out / "scene.blend").stat().st_mtime_ns
    if cache.exists():
        old = json.loads(cache.read_text())
        if (old["stamp"] == stamp and old["angles"] == angles
                and old.get("probeKey") == record.get("probeKey")):
            record = old
    record.update(stamp=stamp, scale=a.scale)
    if source.get("eyeMask"):
        record["eyeMask"] = True
    for row in rows:
        name = row["name"]
        if name not in record["frames"]:
            frames, selected = measure(scene, row, bases, proof, source["bones"], reference[name], probe)
            record["frames"][name] = frames
            record["poses"][name] = selected
            tmp = cache.with_suffix(".tmp")
            tmp.write_text(json.dumps(record))
            tmp.replace(cache)
    all_frames = [f for seq in record["frames"].values() for f in seq]
    floor = min(f["floorMm"]["body"] for f in all_frames)
    if floor < -1:
        raise ValueError(f"Full-skin floor failure: {floor} mm")
    roots = [v["maxMm"] for f in all_frames for v in f["roots"].values()]
    if len(roots) < 5 or max(roots) > 0.001:
        raise ValueError(f"Root checks failed: {roots}")
    bounds = np.array([f["bounds"] for f in all_frames])
    record["facings"] = {f: canvas(bounds[:, :, 2*j:2*j+2], *angles[f], a.scale)
                         for j, f in enumerate(FACINGS)}
    if a.field:
        from plan import fixed_field
        template = json.loads(a.field.read_text())
        record["facings"] = fixed_field(template, angles, a.scale, bounds)
    gate(out, source, record)
    if probe is not None:
        checks = {k: [f.pop("probe") for f in seq] for k, seq in record["frames"].items()}
        result = dict(key=record.pop("probeKey"), frames=checks)
        temp = out/"sweep.tmp"
        temp.write_text(json.dumps(result))
        temp.replace(out/"sweep.json")
    print("MEASURE", len(all_frames), roots, record["facings"], record["poses"], flush=True)
    (out / "measure.json").write_text(json.dumps(record, indent=1))
    cache.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
