"""Rehearsal only. Locate the final exit of each crossing on the posed skin."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene import array, pose, render_settings
from single_scene import FOLDS, read, verify_plan
from sweep import Probe, coords, vertices
from transfer import digest, gate


def exits(probe, dg):
    """Cast from the tip back to the root for an independent last-hit position."""
    skin = probe.scene.objects["body"].evaluated_get(dg)
    coat = probe.scene.objects["Hypnopet coat"].evaluated_get(dg)
    v = vertices(skin)
    pts = coords(coat, array(coat.data.attributes["position"].data, "vector", 3))
    output = {}
    for group, tri, hits in zip((*FOLDS, "mouth"), probe.parts, probe.hits):
        ids = np.flatnonzero(hits > (0 if group == "mouth" else 1))
        if not len(ids):
            continue
        ind, local = np.unique(tri, return_inverse=True)
        tree = BVHTree.FromPolygons(v[ind].tolist(), local.reshape(-1, 3).tolist(), all_triangles=True)
        points = []
        for i in ids:
            strand = pts[probe.offset[i]:probe.offset[i+1]][::-1]
            for p, q in zip(strand, strand[1:]):
                delta = q-p
                length = float(np.linalg.norm(delta))
                if length:
                    end = tree.ray_cast(p, delta, length)[0]
                    if end is not None:
                        points.append(list(end))
                        break
        output[group] = np.array(points, dtype="f").reshape(-1, 3)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--threads", type=int, required=True, choices=range(1, 11))
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    out = args.out.resolve()
    source, measure = read(out/"source.json"), read(out/"measure.json")
    gate(out, source, measure)
    plan = verify_plan(out, source, measure)
    if not plan["rehearsal"]:
        raise ValueError("Use a rehearsal copy")
    checks = read(out/"sweep.json")["frames"]
    folder = out/"trial"
    folder.mkdir(exist_ok=True)
    identity = folder/"identity.json"
    inputs = {p.name: digest(p) for p in (out/"single-scene.json", out/"strand_probe.dll",
                                          out/"sweep.json", Path(__file__), Path(__file__).with_name("sweep.py"))}
    if identity.exists() and read(identity) != inputs:
        raise ValueError("Use a fresh trial folder after changing inputs")
    if not identity.exists():
        if any(folder.glob("*.npz")):
            raise ValueError("Trial inputs missing")
        identity.write_text(json.dumps(inputs, indent=2))
    bpy.ops.wm.open_mainfile(filepath=str(out/"scene.blend"))
    scene = bpy.context.scene
    render_settings(scene, args.threads)
    probe = Probe(scene, out/"strand_probe.dll", args.threads)
    for name, i in dict.fromkeys(map(tuple, plan["trial"] + plan["poses"][10:])):
        path = folder/f"{name}-{i+1}.npz"
        if path.exists() and path.with_suffix(".sha256").exists() and digest(path) == path.with_suffix(".sha256").read_text():
            continue
        dg = pose(scene, name, i)
        start = perf_counter()
        check = probe.check(dg)
        ids = np.flatnonzero((probe.hits[:len(FOLDS)] > 1).any(axis=0))
        elapsed = perf_counter()-start
        if any(check[k] != checks[name][i][k] for k in FOLDS):
            raise ValueError(f"Probe disagrees with sweep at {name} F{i+1}")
        marks = exits(probe, dg)
        for key, positions in marks.items():
            expected = check[key][int(key != "mouth")]
            if expected != len(positions):
                print("Missing exit projections", name, i+1, key, expected-len(positions), flush=True)
        np.savez_compressed(path, ids=ids, seconds=elapsed, **marks)
        path.with_suffix(".sha256").write_text(digest(path))
        print("EXITS", name, i+1, len(ids), elapsed, {k:len(v) for k,v in marks.items()}, flush=True)
if __name__ == "__main__":
    main()
