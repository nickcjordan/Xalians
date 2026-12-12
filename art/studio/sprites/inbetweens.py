"""Resolve the actual source of each Run C frame without rewriting either Pass A cache."""

import numpy as np

from plan import FACINGS, samples

OPEN = ("emote.happy", "emote.cheer")
YAWN = "emote.yawn"
PRIORITY = ("move", "sig.empathic-steadying", "sig.chromatic-horn-trance")


def same_pose(frames, matrices, i, j):
    return (np.array_equal(matrices[i], matrices[j]) and
            all(frames[i][k] == frames[j][k] for k in
                ("controls", "sockets", "bounds", "floorMm")))


def route(name, frames, matrices, index):
    """Return the relative cache root and the original source index."""
    i = index
    if i % 2:
        if same_pose(frames, matrices, i, i-1):
            i -= 1
        elif i+1 < len(frames) and same_pose(frames, matrices, i, i+1):
            i += 1
    if name == YAWN and (i % 2 == 0 or i == 27):
        return "yawn", i
    if i % 2 or (name in OPEN and frames[i]["controls"]["mouth"] < .62):
        return "full-rate", i
    return ".", i


def selection(folder, rows, measure):
    with np.load(folder/"motion.npz") as reference:
        for row in rows:
            name = row["name"]
            frames = measure["frames"][name]
            matrices = reference[name]
            if not len(frames) == len(matrices) == row["frames24"]:
                raise ValueError(f"Incomplete source for {name}")
            for index in samples(row, "B"):
                yield name, index, *route(name, frames, matrices, index)


def check_scene(folder, source, measure):
    from job import read
    from sources import APPROVED_LIP
    from transfer import gate
    base = folder.parent
    old, previous = read(base/"source.json"), read(base/"measure.json")
    if (source["lookSha256"] != APPROVED_LIP or
            any(source[k] != old[k] for k in ("rows", "motionSha256", "clipsSha256", "bridgeSha256",
                "referenceSha256", "bones", "floorClampHeight", "emit", "hornMask", "mouthException"))):
        raise ValueError("Replacement changed the Run C motion contract")
    if (read(base/"halo.json") != read(folder/"halo.json") or
            any(measure[k] != previous[k] for k in ("angles", "facings", "scale"))):
        raise ValueError("Replacement changed field or finish")
    gate(base, old, previous)
    with np.load(base/"motion.npz") as a, np.load(folder/"motion.npz") as b:
        for name, frames in previous["frames"].items():
            if not np.array_equal(a[name], b[name]):
                raise ValueError(f"Source matrices changed for {name}")
            for i, (left, right) in enumerate(zip(frames, measure["frames"][name], strict=True)):
                if any(left[k] != right[k] for k in ("sockets", "controls", "bounds", "floorMm")):
                    raise ValueError(f"Replacement changed geometry or channels at {name} F{i+1}")


def pending(folder, rows, measure, stage):
    if folder.name != "full-rate" or stage not in ("lips", "between"):
        raise ValueError("Use the v4b full-rate scene for Run C additions")
    priority = {k:i for i,k in enumerate(PRIORITY)}
    order = sorted(rows, key=lambda r:priority.get(r["name"], len(priority)))
    keys = [(name, index) for name, index, src, actual in selection(folder, order, measure)
            if src == "full-rate" and index == actual and index % 2 == (stage == "between")]
    if stage == "lips":
        # Review the most open examples first.
        def openness(key):
            return measure["frames"][key[0]][key[1]]["controls"]["mouth"]
        first = [min((k for k in keys if k[0] == name), key=openness)
                 for name in OPEN if any(k[0] == name for k in keys)]
        keys = first + [k for k in keys if k not in first]
    for name, index in keys:
        for view in FACINGS:
            yield name, view, index

