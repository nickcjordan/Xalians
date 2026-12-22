"""Promote a checked action extension and its four previews after the parent job exits."""
import argparse
from pathlib import Path
import json

from journal import records
from shutil import copy2, rmtree
from tempfile import TemporaryDirectory, mkdtemp

from job import read, same_device, save, signatures, sample_records, valid
from emission import valid_emit
from plan import emote_keys, layer_path, jobs, seed
from transfer import gate


def lineage(old, new, a, b, settings):
    parent = new["parent"]
    if (parent["scene"] != old["sceneSha256"] or parent["source"] != settings["source"]
            or parent["measure"] != settings["measure"] or parent["clips"] != old["clips"]):
        raise ValueError("Parent fingerprint mismatch")
    if any(old[k] != new[k] for k in ("lookSha256", "floorClampHeight", "bridgeSha256",
                                     "bones", "emit", "hornMask")):
        raise ValueError("Look, materials, geometry or bridge changed")
    if (new["rows"][:len(old["rows"])] != old["rows"] or
            [r["name"] for r in new["rows"][len(old["rows"]):]] != parent["added"]):
        raise ValueError("Clip metadata changed")
    if any(a[k] != b[k] for k in ("facings", "angles", "scale")):
        raise ValueError("Field changed")
    for row in old["rows"]:
        k = row["name"]
        if any(a[t][k] != b[t][k] for t in ("frames", "poses")):
            raise ValueError(f"Existing measurement changed for {k}")


def inspect(folder):
    if read(folder/"job.json")["state"] != "complete" or (folder/"blender.pid").exists():
        raise ValueError("Wait for the job to finish")
    settings = read(folder/"cache/settings.json")
    if signatures(folder, 0, 9) != settings:
        raise ValueError("Expected the current nine-sample cache")
    source, measure = read(folder/"source.json"), read(folder/"measure.json")
    gate(folder, source, measure)
    return source, measure, settings


def adopt(base, hold_yawn=False):
    extra = base/"emotes"
    old, a, settings = inspect(base)
    new, b, preview = inspect(extra)
    lineage(old, new, a, b, settings)
    same_device(base, extra)
    if read(base/"halo.json") != read(extra/"halo.json"):
        raise ValueError("Different production settings")
    if set(new["parent"]["added"]) != {"emote.yawn", "emote.cheer"}:
        raise ValueError("Unreviewed additions")
    parent = base/"cache"
    child = extra/"cache"
    received = sample_records(parent)
    for key in jobs(old["rows"], "A", a["poses"]):
        if received.get((*key, 1)) != (9, seed(1)) or not layer_path(parent, *key, 1).exists():
            raise ValueError(f"Finish the original Pass A first, missing {key}")
    keys = list(emote_keys(new["rows"]))
    if sample_records(child) != {(*key, 1): (9, seed(1)) for key in keys}:
        raise ValueError("Expected just the preview samples")
    for key in keys:
        path = layer_path(child, *key, 1)
        size = b["facings"][key[1]]["canvas"]
        if not valid(path, size) or not valid_emit(path, size, True):
            raise ValueError(f"Bad preview {key}")
    for name in new["parent"]["added"]:
        if (parent/name).exists():
            raise ValueError("Already have new data")
    admitted = [k for k in new["parent"]["added"] if k != "emote.yawn" or not hold_yawn]
    destination = base/"parent-v4"
    if destination.exists() or (base/"alternate.json").exists():
        raise ValueError("Already promoted or awaiting recovery")
    prior = list(base.glob(".promoting-*"))
    if prior:
        raise ValueError(f"Inspect interrupted promotion at {prior[0]}")
    files = ["scene.blend", "source.json", "measure.json", "consumer.json", "motion.npz", "transfer.md"]
    with TemporaryDirectory(dir=base) as work:
        stage = Path(work)
        for name in files:
            copy2(extra/name, stage/name)
        selected = [row for row in records(child/"times.jsonl") if row["clip"] in admitted]
        combined = (parent/"times.jsonl").read_bytes() + b"".join(
            (json.dumps(row)+"\n").encode() for row in selected)
        (stage/"times.jsonl").write_bytes(combined)
        extra_samples = {k:v for k,v in sample_records(child).items() if k[0] in admitted}
        if sample_records(stage) != {**received, **extra_samples}:
            raise ValueError("Timing log join failed")
        # An interrupted rollback leaves this directory intact for recovery.
        archive = Path(mkdtemp(dir=base, prefix=".promoting-"))
        try:
            save(archive/"settings.json", settings)
            save(archive/"preview-settings.json", preview)
            copy2(parent/"times.jsonl", archive/"times.jsonl")
            copy2(base/"queue.json", archive/"queue.json")
        except BaseException:
            rmtree(archive)
            raise
        try:
            for name in files:
                (base/name).rename(archive/name)
                (stage/name).rename(base/name)
            for name in admitted:
                (child/name).rename(parent/name)
            (stage/"times.jsonl").replace(parent/"times.jsonl")
            if hold_yawn:
                save(base/"alternate.json", {"emote.yawn": None})
            current = signatures(base, 0, 9)
            if "inputs" in current:
                current["inputs"]["run"] = extra.name
            if current != preview:
                raise ValueError("Promoted scene differs from preview")
            save(parent/"settings.json", signatures(base, 0, 9))
            inspect(base)
            archive.rename(destination)
        except BaseException:
            if hold_yawn:
                (base/"alternate.json").unlink(missing_ok=True)
            for name in files:
                if (archive/name).exists():
                    (archive/name).replace(base/name)
            for name in admitted:
                if (parent/name).exists():
                    (parent/name).rename(child/name)
            for name in ("times.jsonl", "settings.json"):
                copy2(archive/name, parent/name)
            rmtree(archive)
            raise
    (destination/"scene.blend").unlink()
    (extra/"scene.blend").unlink()
    print("New scene ready. Original images preserved.", new["parent"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--hold-yawn", action="store_true")
    args = p.parse_args()
    adopt(args.base.resolve(), args.hold_yawn)

