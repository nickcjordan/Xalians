"""Append new actions to an already assembled look without rebinding existing clips."""
import argparse
import json
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assemble import read_motion
from transfer import digest, verify


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def extend(base, clips, out):
    if (out/"cache").exists() or (out/"scene.blend").exists():
        raise ValueError("Use an empty extension folder")
    out.mkdir(parents=True, exist_ok=True)
    source = read(base/"source.json")
    prior = read(base/"measure.json")
    rows = read(clips/"clips.json")
    new = rows[len(source["rows"]):]
    names = [r["name"] for r in new]
    if (rows[:len(source["rows"])] != source["rows"] or not names or
            len({r["name"] for r in rows}) != len(rows)):
        raise ValueError("Expected a strict extension of the existing clip list")
    bridge = clips/"rig_bridge.py"
    if (digest(bridge) != source["bridgeSha256"] or
            digest(base/"scene.blend") != source["sceneSha256"]):
        raise ValueError("Bridge or assembled scene changed")
    library = clips/"animated.blend"
    modes, _, extra, _ = read_motion(library, new, False)
    if list(modes) != source["bones"]:
        raise ValueError("Changed skeleton")
    with np.load(base/"motion.npz") as existing:
        reference = {k: existing[k] for k in existing.files}
    reference.update(extra)
    bpy.ops.wm.open_mainfile(filepath=str(base/"scene.blend"))
    scene = bpy.context.scene
    with bpy.data.libraries.load(str(library)) as (src, dst):
        if set(names) - set(src.actions) or set(names) & set(bpy.data.actions.keys()):
            raise ValueError("Missing or conflicting actions")
        dst.actions = names.copy()
    for action in dst.actions:
        action.use_fake_user = True
    scene.frame_end = max(r["frames24"] for r in rows)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"scene.blend"), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(out/"scene.blend"))
    scene = bpy.context.scene
    for obj in scene.objects:
        if obj.type == "CURVES":
            obj.hide_viewport = True
    results = runpy.run_path(str(bridge))["check"](scene.objects["rig"], scene.objects["body"], clips)
    verify(rows, results)
    old = read(base/"consumer.json")
    if any(old[name] != results[name] for name in old):
        raise ValueError("Consumer changed for an existing action")
    report = out/"consumer.json"
    report.write_text(json.dumps(results, indent=1))
    parent = dict(scene=source["sceneSha256"], source=digest(base/"source.json"),
                  measure=digest(base/"measure.json"), clips=source["clips"], added=names)
    meta = dict(source, parent=parent, clips=str(clips), rows=rows,
                motionSha256=digest(library), clipsSha256=digest(clips/"clips.json"),
                sceneSha256=digest(out/"scene.blend"), consumerSha256=digest(report),
                referenceSha256=digest(clips/"reference.npz"),
                mouthException=[source["mouthException"], *names])
    np.savez_compressed(out/"motion.npz", **reference)
    (out/"source.json").write_text(json.dumps(meta, indent=2), "utf-8")
    prior["stamp"] = (out/"scene.blend").stat().st_mtime_ns
    (out/"measure.partial.json").write_text(json.dumps(prior), "utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("base", "clips", "out"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    extend(args.base.resolve(), args.clips.resolve(), args.out.resolve())

