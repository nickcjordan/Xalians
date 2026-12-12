"""Read debug Cycles timing from the runner logs alongside process high-water marks."""

import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import PAPER, label


def costs(out, run, logs, prefix, num):
    live = not (out / "cost4.json").exists()
    rows = []
    result = []
    board = Image.new("RGB", (2110, 980), PAPER)
    stats = json.loads((out / "groom.json").read_text())
    alpha = json.loads((out / "sprites/alpha.json").read_text())
    label(
        board,
        56,
        36,
        f"HYPNOPET   /   CPU COST     {num}      /      {stats['count']:,} strands     /     Cycles 12 threads",
        32,
    )
    columns = (56, 323, 665, 888, 1104, 1324, 1554, 1812)
    for x, name in zip(
        columns, ("MASTER", "FACING", "PREP", "TRACE", "OTHER", "FRAME", "PEAK", "SPP")
    ):
        label(board, x, 110, name, 24)
    for scale in [4, 2]:
        name = "cost" + str(scale)
        source = "masters" if live and scale == 4 else name
        raw = (logs / (prefix + "-" + source + ".log")).read_text(errors="replace")
        if live:
            frames = list(
                re.finditer(r"RENDER (side|three_quarter) (\d+) (\d+) ([\d.]+)", raw)
            )
            data = {}
            start = 0
            for match in frames[:2]:
                view, _px, samples, t = match.groups()
                mem = max(
                    map(
                        float, re.findall(r"Mem: ([\d.]+)M", raw[start : match.start()])
                    )
                )
                data[view] = {
                    "seconds": float(t),
                    "samples": int(samples),
                    "render_peak_MiB": mem,
                }
                start = match.end()
            raw = raw[:start]
        else:
            data = json.loads((out / (name + ".json")).read_text())
            end = re.search(r"RENDER three_quarter (\d+) (\d+) ([\d.]+)", raw)
            assert end and int(end.group(1)) == 320 * scale
            assert abs(float(end.group(3)) - data["three_quarter"]["seconds"]) < 0.01
            raw = raw[: end.end()]
        trace = re.findall(r"\|\s+Path Tracing\s+([\d.]+)\s+[\d.]+", raw)
        total = re.findall(r"Total render time: ([\d.]+)", raw)
        no_sync = re.findall(r"Render time \(without synchronization\): ([\d.]+)", raw)
        assert len(trace) == len(total) == len(no_sync) == len(data) == 2
        for i, (view, d) in enumerate(data.items()):
            prep = float(total[i]) - float(no_sync[i])
            wall = d["seconds"]
            render = float(trace[i])
            other = wall - prep - render
            peak = d["render_peak_MiB" if live else "process_peak_MiB"]
            samples = d["samples"]
            vals = [
                f"{scale}x {scale * 320}",
                view,
                f"{prep:.2f} s",
                f"{render:.2f} s",
                f"{other:.2f} s",
                f"{wall:.2f} s",
                f"{peak:.0f} MiB",
                str(samples),
            ]
            rows.append("|" + "|".join(vals) + "|")
            for x, v in zip(columns, vals):
                label(board, x, 169 + len(result) * 78, v, 29)
            result.append(
                dict(scale=scale, view=view, sync=prep, trace=render, other=other, **d)
            )
    label(
        board,
        56,
        522,
        "PREP covers scene sync and BVH updates. OTHER includes film conversion, writing and host overhead.",
        24,
    )
    label(
        board,
        56,
        569,
        "Peak is Blender render memory in the log. Host memory benchmark queued separately. CPU only, no denoiser."
        if live
        else "Peak is the process working-set high water mark. One fresh CPU process per scale, side first. No GPU or denoising.",
        23,
    )
    islands = []
    for j, (key, stat) in enumerate(alpha.items()):
        line = f"{key}     /     {stat['raw_islands']} raw     /     {stat['output_islands']} output"
        label(board, 56 + 970 * (j % 2), 674 + 74 * (j // 2), line, 30)
        islands.append(
            f"|{key}|{stat['raw_islands']}|{stat['pixels']}|{stat['output_islands']}|"
        )
    label(
        board,
        56,
        878,
        "8-connected alpha above zero. Linear sRGB area average with premultiplied alpha. Both sizes filtered directly from 4x.",
        23,
    )
    board.save(run / f"cost-{num}.jpg", quality=95, subsampling=0)
    (run / "cost.json").write_text(json.dumps(result, indent=2))
    poses = out / "pose-checks.json"
    pose_note = ""
    if (
        poses.exists()
        and poses.stat().st_mtime > (out / "furred.blend").stat().st_mtime
    ):
        t = [x["seconds"] for x in json.loads(poses.read_text()).values()]
        pose_note = f"Median dependency graph update on posed skin and curves {np.median(t):.3f} s. Range {min(t):.3f} to {max(t):.3f} s for {len(t)} settings."
    (run / "cost.md").write_text(
        f"""# CPU rendering and sprite filtering

{stats["count"]:,} curves, 12 threads, transparent film, no denoiser. Each resolution starts a fresh Blender process with persistent data for the second view. {"Peak is the largest Blender render memory sample reported for each frame. The separate, larger Windows process footprint is being measured." if live else "Peak is the Windows process working-set high water mark through that frame."} Prep is Cycles total time less its time without synchronization. Trace is the Cycles path tracing wall counter. Other is the residual including film conversion, writing and host overhead. Rates exclude loading the file. {pose_note}

|Master|Facing|Scene and BVH|Trace|Other|Frame|Peak|Samples|
|---|---|---:|---:|---:|---:|---:|---:|
"""
        + "\n".join(rows)
        + """

Both scales come directly from 4x by linear-light premultiplied area filtering. Components use eight neighbors and any alpha above zero. Discard isolated samples only after checking the largest island size. Retain raw 4x transparency.

|Product|Detached raw|Detached pixels|Detached output|
|---|---:|---:|---:|
"""
        + "\n".join(islands)
        + "\n"
    )


if __name__ == "__main__":
    costs(*map(Path, sys.argv[1:4]), *sys.argv[4:])
