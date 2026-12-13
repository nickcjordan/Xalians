"""Probe all packed strand lengths on each posed mesh. Never save the input scene."""
import argparse
import ctypes
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene import array, pose
from single_scene import FOLDS
from transfer import digest

GROUPS = (*FOLDS, "mouth", "lid")


def coords(obj, points):
    mat = np.array(obj.matrix_world, "f")
    if not np.array_equal(mat, np.eye(4)):
        points = points @ mat[:3, :3].T + mat[:3, 3]
    return points * 1000


def vertices(obj):
    return coords(obj, array(obj.data.vertices, "co", 3))


def triangles(mesh):
    return array(mesh.loop_triangles, "vertices", 3, "i")


class Probe:
    def __init__(self, scene, lib, threads):
        self.scene = scene
        self.threads = threads
        self.test = ctypes.CDLL(str(lib)).probe
        ptr = ctypes.c_void_p
        self.test.argtypes = [ctypes.c_int, ptr, ptr, ptr, ctypes.c_int, ptr, ptr, ptr, ptr, ptr, ctypes.c_int]
        self.test.restype = None
        body = scene.objects["body"].data
        attrs = scene.objects["Hypnopet coat"].data.attributes
        zone = array(attrs["zone"].data, dtype="i")
        count = array(attrs["point_count"].data, dtype="i")
        self.offset = np.cumsum(np.r_[0, count], dtype="i")
        root = array(attrs["position"].data, "vector", 3)[self.offset[:-1]] * 1000
        skin = array(body.attributes["coat_zone"].data, dtype="i")
        rest = array(body.vertices, "co", 3) * 1000
        # Match the look builder's seven fold pairs, then include the reverse
        # chest and tail paths. Test all zones against mouth and eyelids.
        y, z = root[:, 1], root[:, 2]
        pairs = [
            (zone <= 11, np.isin(skin, [14, 15, 16])),
            ((zone <= 2) & (y < 0) & (z < 245), skin == 5),
            ((zone <= 3) & (y > 0) & (z < 205), skin == 4),
            ((zone == 4) & (z > 130), skin == 6),
            ((zone == 5) & (z > 81), skin == 7),
            ((zone == 9) & (z > 255), np.isin(skin, [12, 13])),
            (zone >= 17, np.isin(skin, [0, 1, 3, 4]) & (rest[:, 1] > 165)),
            (np.isin(zone, [5, 7, 11, 12, 13]), skin == 9),
            (zone < 17, np.isin(skin, [17, 18])),
            (np.isin(zone, [14, 15]), ~np.isin(skin, [14, 15, 16])),
            ((zone == 5) & (z > 116), np.isin(skin, [0, 2, 9])),
            (zone >= 0, np.isin(skin, [21, 22, 23])),
        ]
        self.mask = np.full(len(zone), 1 << len(pairs), dtype="i")
        self.parts = []
        tri = triangles(body)
        for j, (sel, target) in enumerate(pairs):
            self.mask[sel] |= 1 << j
            self.parts.append(tri[target[tri].all(axis=1)])
        self.paw = np.repeat((zone >= 6) & (zone <= 8), count)
        self.hits = np.empty((len(GROUPS), len(zone)), dtype="u1")
        self.eye = np.empty(len(zone), dtype="f")
        self.lids = [obj for obj in scene.objects if obj.get("lidRig")]
        if len(self.parts)+1 != len(GROUPS) or len(self.lids) != 4 or not all(map(len, self.parts)):
            raise ValueError("Missing target surface")

    def check(self, dg):
        skin = self.scene.objects["body"].evaluated_get(dg)
        coat = self.scene.objects["Hypnopet coat"].evaluated_get(dg)
        v = vertices(skin)
        lids = [obj.evaluated_get(dg) for obj in self.lids]
        parts = [v[t] for t in self.parts] + [np.concatenate([vertices(o)[triangles(o.data)] for o in lids])]
        tri = np.ascontiguousarray(np.concatenate(parts), dtype="f")
        starts = np.cumsum([0] + list(map(len, parts)), dtype="i")
        eyes = np.array([self.scene.objects["eye-"+k].evaluated_get(dg).matrix_world.translation
                         for k in ("left", "right")], "f") * 1000
        attrs = coat.data.attributes
        pts = np.ascontiguousarray(coords(coat, array(attrs["position"].data, "vector", 3)), "f")
        edge = pts[:, 2] - array(attrs["radius"].data) * 1000
        if len(pts) != self.offset[-1] or not np.isfinite(pts).all():
            raise ValueError("Broken evaluated coat")
        self.hits.fill(0)
        self.test(len(self.mask), self.offset.ctypes.data, pts.ctypes.data, self.mask.ctypes.data,
                  len(parts), starts.ctypes.data, tri.ctypes.data, eyes.ctypes.data,
                  self.hits.ctypes.data, self.eye.ctypes.data, self.threads)
        row = dict(floor=float(edge.min()), paw=float(edge[self.paw].min()),
                   below=int(np.count_nonzero(edge < -.0001)), skinBelow=int(np.count_nonzero(v[:, 2] < -.0001)),
                   eyeGap=float(np.sqrt(self.eye.min()) - 38.25),
                   eye=int(np.count_nonzero(self.eye <= 38.25**2)))
        for name, hits in zip(GROUPS, self.hits):
            row[name] = [int(np.count_nonzero(hits)), int(np.count_nonzero(hits > 1))]
        return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--threads", type=int, required=True, choices=range(1, 23))
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    out = args.out.resolve()
    source = json.loads((out/"source.json").read_text())
    if digest(out/"scene.blend") != source["sceneSha256"]:
        raise ValueError("Changed scene")
    bpy.ops.wm.open_mainfile(filepath=str(out/"scene.blend"))
    scene = bpy.context.scene
    probe = Probe(scene, out/"strand_probe.dll", args.threads)
    report = out/"sweep.json"
    key = [source["sceneSha256"], digest(Path(__file__)), digest(out/"strand_probe.dll")]
    state = json.loads(report.read_text()) if report.exists() else {}
    if state.get("key") != key:
        state = dict(key=key, frames={})
    frames = state["frames"]
    start = time.perf_counter()
    for row in sorted(source["rows"], key=lambda r: r["name"] not in ("evade", "faint", "emote.yawn", "emote.cheer")):
        name = row["name"]
        seq = frames.setdefault(name, [])
        for i in range(len(seq), row["frames24"]):
            check = probe.check(pose(scene, name, i))
            seq.append(check)
            errors = sum(check[k][1] for k in GROUPS[:-2]) + check["below"] + check["eye"]
            errors += check["mouth"][0] + check["lid"][0]
            if errors or i % 10 == 0 or i+1 == row["frames24"]:
                print("HIT" if errors else "CHECK", name, i+1, round(time.perf_counter()-start, 2), check, flush=True)
                tmp = report.with_suffix(".tmp")
                tmp.write_text(json.dumps(state))
                tmp.replace(report)


if __name__ == "__main__":
    main()
