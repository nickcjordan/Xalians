"""Rebuild the scheduled working PNGs only. Preserve the published depth baseline."""
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from export import combine, finish, frames_manifest
from halo import validate
from job import read, sample_records, save, signatures
from plan import layer_path, samples, seed
from journal import records
from repair_views import matte_modes, repair_schedule
from sources import audit_files
from stable_cache import cached
from transfer import digest, gate


def overrides(masters):
    """List zero-based source indices by clip and facing, after exact hold mapping."""
    result = {}
    for name, view, index in masters:
        result.setdefault(name, {}).setdefault(view, []).append(index)
    return result


def targets(rows, delivered, frame_sources):
    """Check the base frame routing before touching the working export."""
    slots = {row["name"]: {i: j for j, i in enumerate(samples(row, "B"))} for row in rows}
    by_master = defaultdict(list)
    for (name, view, i), master in delivered.items():
        j = slots[name][i]
        if frame_sources[name][j] != [".", master[2]]:
            raise ValueError(f"Changed hold mapping for {name}/{view}/{i}")
        by_master[master].append((i, j))
    return by_master


def render_cost(draws, selected):
    """Count actual draws separately from the views that reach this product."""
    durations = {(t["clip"], t["facing"], t["index"]): t["seconds"] for t in draws}
    if len(durations) != len(draws) or not selected or not set(selected) <= durations.keys():
        raise ValueError("Missing or duplicate repair timings")
    lines = ["", "## Render time", "",
             "|Scope|Draws|Seconds|Seconds per draw|Longest draw|", "|---|---:|---:|---:|---:|"]
    for label, keys in (("All repair draws", durations), ("Selected masters", selected),
                        ("Discarded trials", durations.keys() - set(selected))):
        if keys:
            times = [durations[k] for k in keys]
            lines.append(f"|{label}|{len(times)}|{sum(times):.3f}|"
                         f"{sum(times)/len(times):.4f}|{max(times):.4f}|")
    lines += ["", "Slowest draws at 22 CPU threads and nine samples, including discarded trials.", "",
              "|Clip|Facing|Source F|Seconds|Use|", "|---|---|---:|---:|---|"]
    for key in sorted(durations, key=durations.get, reverse=True)[:10]:
        k, v, i = key
        use = "selected" if key in selected else "discarded"
        lines.append(f"|{k}|{v}|{i+1}|{durations[key]:.4f}|{use}|")
    return lines


def report_schedule(out, modes, delivered, states):
    """Account for every delivered view and all 249 original candidates."""
    from repair_candidates import ranges
    from emission import read_eye
    from plan import FACINGS

    base, repair = out/"products/3", out/"repair"
    orig = read(base/"measure.json")
    sources = read(base/"export.json")["frameSources"]
    lines = ["# Run D product 4 face repair", "",
             "Source frame numbers here start at one at 24 fps. Both scales use the same masters. "
             "The original 265 candidates include ten idle views between display samples. "
             "The 255 sampled candidates have 249 distinct masters after the six faint holds. "
             "Each view was classified independently on its original 4x nine-sample visible eye pass.", "",
             "Closed means no master pixel had a positive eye sample. Lining only means the eye was "
             "visible and the profile mouth was open. Kept means the original v5 master. "
             "Between them, the first two groups use 165 v6 masters for 171 delivered views. "
             "The remaining 817 delivered views use product 3 imagery, including 84 original candidates.", "",
             "The assembled v6 copy was opened by the render worker. For each new view it set the "
             "four lid material blink values directly, leaving the animated rig blink unchanged. "
             "A value of 1 selects the full nap with shadow rays disabled on both eyes and all four "
             "lids. A value of 0 selects the original diffuse finish and restores those shadows, "
             "keeping the skull-relative profile lining. No source file, camera, pose, light or "
             "mouth key was changed. All cells use the same depth 0.25 finish as product 3.", "",
             "## Delivered source frames", "",
             "Idle and held use odd frames only. Faint F28, F30 and F32 use the preceding master. "
             "The next table lists the actual masters separately.", "",
             "|Clip|Facing|Closed|Lining only|Kept|",
             "|---|---|---|---|---|"]
    for row in read(base/"source.json")["rows"]:
        k = row["name"]
        for v in FACINGS:
            groups = {"closed": [], "lining": [], "keep": []}
            for j, i in enumerate(samples(row, "B")):
                master = k, v, sources[k][j][1]
                mode = modes.get(master, ("keep", None))[0]
                if (mode != "keep") != ((k, v, i) in delivered):
                    raise ValueError("Inconsistent repair routing")
                groups[mode].append(i+1)
            lines.append(f"|{k}|{v}|" + "|".join(ranges(seq) for seq in groups.values()) + "|")
    lines += ["", "## Distinct candidate masters", "",
              "The eye counts are from the original masters. A dash in the last column denotes no "
              "v6 draw. Early discarded trials are excluded from the delivered product. "
              "The full closure setting also applies below blink 1 when the count is zero.", "",
              "|Clip|Facing|Source F|Blink|Mouth|Eye pixels|Used|v6 draw|",
              "|---|---|---:|---:|---:|---:|---|---|"]
    for (k, v, i), (mode, count) in modes.items():
        controls = orig["frames"][k][i]["controls"]
        draw = "-"
        if mode != "keep":
            draw = states[k, v, i] or "original full closure"
            path = layer_path(repair/"cache", k, v, i, 1)
            if int(read_eye(path, orig["facings"][v]["canvas"]).sum()) != count:
                raise ValueError(f"Eye coverage changed at {k}/{v}/{i}")
        elif (k, v, i) in states:
            draw = "discarded trial"
        label = {"keep": "kept", "lining": "lining only", "closed": "closed"}[mode]
        lines.append(f"|{k}|{v}|{i+1}|{controls['blink']:.6f}|{controls['mouth']:.6f}|"
                     f"{count}|{label}|{draw}|")
    lines.extend(render_cost(list(records(repair/"cache/times.jsonl")), set(delivered.values())))
    (out/"repair-used.md").write_text("\n".join(lines)+"\n", encoding="utf-8")


def export_repair(out, partial=False):
    repair = out/"repair"
    base = out/"products/3"
    prior = read(base/"export.json")
    if prior.get("singleLook") != "v5" or prior["stage"] != "B":
        raise ValueError("Expected the v5 full-rate baseline")
    source, measure = read(repair/"source.json"), read(repair/"measure.json")
    _, delivered, masters = repair_schedule(repair)
    jobs = targets(source["rows"], delivered, prior["frameSources"])
    cache = repair/"cache"
    if signatures(repair, 0, 9) != read(cache/"settings.json"):
        raise ValueError("Repair scene, inputs or sample count changed")
    gate(repair, source, measure)
    config = validate(read(repair/"halo.json"))
    if config != prior["halo"] or config["glowDepth"]["strength"] != .25:
        raise ValueError("Finish differs from product 3")
    for item, expected in prior["finishInputs"].items():
        if digest(out/item) != expected:
            raise ValueError(f"Changed base input {item}")
    for filename in ("halo.json", "denoise.json", "denoise-library.json"):
        if digest(repair/filename) != digest(out/filename):
            raise ValueError(f"Different repair finish {filename}")
    identity = audit_files(out, {"repair": repair}, True)
    receipts = sample_records(cache)
    modes = matte_modes(repair)
    if set(receipts) - {(*key, 1) for key in modes}:
        raise ValueError("Unscheduled repair render")
    states = {(row["clip"], row["facing"], row["index"]): row.get("faceMode")
              for row in records(cache/"times.jsonl")}
    frames = out/"frames"
    if digest(frames/"frames.json") != read(base/"review/lossless-inputs.json")["frames/frames.json"]:
        raise ValueError("Working frame contract changed")
    log = repair/"finished.json"
    entries = read(log) if log.exists() else {}
    processed = 0
    for master in masters:
        name, view, i = master
        path = layer_path(cache, *master, 1)
        # A new frame can land after the timing snapshot was taken.
        if partial and ((*master, 1) not in receipts or
                        not (repair/"stable"/path.relative_to(cache)).with_suffix(".json").exists()):
            continue
        if receipts.get((*master, 1)) != (9, seed(1)):
            raise ValueError(f"Missing nine-sample repair {master}")
        key = f"{name}/{view}/{i}"
        mode = modes[master][0]
        # Before the matte revision, only naturally fully closed lids are reusable.
        if states[master] != mode and not (states[master] is None and mode == "closed"
                and measure["frames"][name][i]["controls"]["blink"] == 1):
            raise ValueError(f"Wrong repair state for {master}")
        inputs = [digest(path), digest(path.with_suffix(".emit.npz")), digest(cached(repair, path))]
        files = [frames/name/view/f"{j:04}.png" for _, j in jobs[master]]
        record = entries.get(key, {})
        if (record.get("inputs") != inputs or
                any(not p.is_file() or digest(p) != record["output"] for p in files)):
            raw = combine(cache, name, view, i, 1, measure["facings"][view]["canvas"])
            result, stats, proof = finish(raw, measure, name, view, i, cache, [9], config)
            for target in files:
                # The original 4x render, Stable cache and product 3 are read-only.
                tmp = target.with_suffix(".tmp")
                result.save(tmp, "PNG", compress_level=2)
                tmp.replace(target)
            entries[key] = dict(inputs=inputs, output=digest(files[0]), stats=stats, proof=proof)
            save(log, entries)
            print("Finished", key, flush=True)
        processed += 1
    print(f"Checked {processed}/{len(masters)} replacement masters", flush=True)
    if partial:
        return
    if len(entries) != len(masters) or read(repair/"job.json")["state"] != "complete":
        raise ValueError("Incomplete repair")
    for (name, view, i), master in delivered.items():
        key = f"{name}/{view}/{i}"
        record = entries["/".join(map(str, master))]
        prior["cleanup"][key] = record["stats"]
        if record["proof"]:
            prior["bloom"][key] = record["proof"]
        else:
            prior["bloom"].pop(key, None)
    prior["baseLook"] = prior.pop("singleLook")
    prior["repairMasters"] = overrides(masters)
    prior["closedMasters"] = overrides([key for key in masters if modes[key][0] == "closed"])
    prior["finishInputs"].update(identity)
    prior["finishInputs"]["repair/finished.json"] = digest(log)
    report_schedule(out, modes, delivered, states)
    prior["finishInputs"]["repair-used.md"] = digest(out/"repair-used.md")
    frames_manifest(frames)
    save(out/"export.json", prior)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--partial", action="store_true", help="Stage available frames during rendering")
    args = parser.parse_args()
    export_repair(args.out.resolve(), args.partial)

