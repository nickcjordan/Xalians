"""Combine Cycles path counters and measured wall time with the actual frame schedule."""
import argparse
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "atlas"))
from contract import scaled
from journal import records
from plan import FACINGS, jobs


def costs(folder, log, current_job=False, first=None):
    data = list(records(folder / "times.jsonl"))
    if current_job:
        pid = int(re.search(r"Blender PID (\d+)", log).group(1))
        data = [d for d in data if d["pid"] == pid]
    traces = re.findall(r"\|\s+Path Tracing\s+([\d.]+)\s+[\d.]+", log)
    total = re.findall(r"Total render time: ([\d.]+)", log)
    render = re.findall(r"Render time \(without synchronization\): ([\d.]+)", log)
    if first is not None:
        if first < 1 or len(data) < first:
            raise ValueError("Too few completed samples")
        data, traces, total, render = [seq[:first] for seq in (data, traces, total, render)]
    if not len(data) == len(traces) == len(total) == len(render):
        raise ValueError("Incomplete Cycles counters. Run with --timing.")
    for d, trace, elapsed, work in zip(data, traces, total, render):
        d["trace"] = float(trace)
        d["sync"] = float(elapsed) - float(work)
        d["prep"] = d["sync"] + d["update"]
        d["other"] = d["seconds"] - d["prep"] - d["trace"]
    return data


def compare(folder, trials):
    for output in (1, 2):
        size = 320 * output
        board = Image.new("RGB", (size * len(trials), (size + 28) * 2), "#192233")
        for i, facing in enumerate(FACINGS):
            for j, (scale, samples) in enumerate(trials):
                x, y = j * size, i * (size + 28)
                with Image.open(folder / f"{facing}-{scale}x-{samples}.png") as raw:
                    im = scaled(raw, scale // output)
                board.paste(im, (x, y + 28), im)
                ImageDraw.Draw(board).text((x + 14, y + 6),
                    f"{facing}    {scale}x   {samples} spp    /    output {output}x", font_size=15)
        board.save(folder / f"compare-{output}x.png")


def split_estimate(group, first, extra):
    """Extrapolate trace cost per sample and charge fixed overhead once per render."""
    fixed = sum(d["seconds"] - d["trace"] for d in group)/len(group)
    sample = sum(d["trace"] for d in group)/sum(d["samples"] for d in group)
    return {name: count * (fixed + spp * sample)
            for name, count, spp in (("A1", first, 3), ("A2", first, 6), ("B", extra, 9))}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("log", type=Path)
    p.add_argument("--cost-dir", default="cost")
    p.add_argument("--job", action="store_true", help="Use counters from a timed cache job")
    p.add_argument("--first", type=int, help="Measure only this many completed frames of the active job")
    a = p.parse_args()
    folder = a.out / ("cache" if a.job else a.cost_dir)
    data = costs(folder, a.log.read_text(errors="replace"), a.job, a.first)
    if a.job:
        for d in data:
            d["scale"] = json.loads((a.out / "measure.json").read_text())["scale"]
    rows = json.loads((a.out / "source.json").read_text())["rows"]
    first, both = [len(list(jobs(rows, stage, {}))) for stage in "AB"]
    split = a.job and json.loads((folder / "settings.json").read_text()).get("splitSamples")
    rates = {}
    for d in data:
        rates.setdefault((d["scale"], d["samples"]), []).append(d)
    print(f"A {first}, B +{both-first}")
    for (scale, samples), group in rates.items():
        if set(d["facing"] for d in group) != set(FACINGS):
            continue
        prep, trace, other, wall = [np.mean([d[k] for d in group]) for k in ("prep", "trace", "other", "seconds")]
        peak = max(d["peakMiB"] for d in group)
        if split:
            hours = split_estimate(group, first, both-first)
            projection = "incremental estimates " + " ".join(f"{k} {v/3600:.2f} h" for k,v in hours.items())
        else:
            projection = f"A {wall*first/3600:.2f} h B +{wall*(both-first)/3600:.2f} h"
        print(f"{scale}x {samples} spp prep {prep:.2f} trace {trace:.2f} other {other:.2f} wall {wall:.2f} s "
              f"peak {peak:.0f} MiB {projection}")
    output = a.out / "cost" if a.job else folder
    output.mkdir(exist_ok=True)
    filename = f"first-{a.first}.json" if a.first else ("job-results.json" if a.job else "results.json")
    (output / filename).write_text(json.dumps(data, indent=2))
    if not a.job:
        compare(folder, [k for k, v in rates.items() if len(v) == len(FACINGS)])


if __name__ == "__main__":
    main()
