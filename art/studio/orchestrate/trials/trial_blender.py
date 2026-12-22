"""Run gpu_trial.py through the slot-locked runner, then add the Cycles log's timings to its times.jsonl.

    python -B trial_blender.py views --run-e DIR --out DIR       # write views-one.json and views-all.json
    python -B trial_blender.py run --log step.log --out DIR -- <gpu_trial.py arguments>
    python -B trial_blender.py parse <any Cycles debug log>      # print the split per view

`runner.py blender` cannot pass --python-exit-code or the Cycles debug flags, so this calls runner.run_blender, the
function behind that command, with the flags run E used. The log goes beside the output, not in the shared log folder.
"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
STAMP = re.compile(r"^(?:(\d+):)?(\d+):(\d+\.\d+)\s+(\w+)\s+\| (.*)")
NUMBER = r"([\d.]+)"
# Clip, display label and cache index. The label is the index plus one, except faint F32: run E drew it as index 30,
# because pose 31 is identical and was never drawn (single-scene.json).
POSES = (("idle", "F1", 0), ("idle", "F25", 24), ("idle", "F93", 92), ("emote.happy", "F10", 9), ("hurt", "F3", 2),
         ("emote.yawn", "F17", 16), ("emote.cheer", "F13", 12), ("sig.empathic-steadying", "F22", 21),
         ("act.heavy", "F16", 15), ("faint", "F20", 19), ("faint", "F32", 30), ("move", "F6", 5), ("evade", "F7", 6))


def write_views(run_e, out):
    """The brief's 26 views with the face mode and seconds that run E's receipt holds for each master."""
    receipts = {}
    for line in (run_e / "cache" / "times.jsonl").read_text().splitlines():
        row = json.loads(line)
        receipts[row["clip"], row["facing"], row["index"]] = row
    views = []
    for clip, label, index in POSES:
        for facing in ("side", "three_quarter"):
            row = receipts[clip, facing, index]
            master = run_e / "cache" / clip / facing / f"{index:04}" / "001.png"
            if (row["samples"], row["seed"], row["redraws"], row["device"]) != (9, 654, 0, "CPU") or not master.exists():
                raise ValueError(f"Unexpected CPU master for {clip} {label} {facing}: {row}")
            views.append(dict(clip=clip, label=f"{clip} {label}", facing=facing, index=index,
                              faceMode=row["faceMode"], cpuSeconds=row["seconds"], cpuUpdate=row["update"],
                              cpuEyePixels=row["eyePixels"]))
    out.mkdir(parents=True, exist_ok=True)
    (out / "views-one.json").write_text(json.dumps(views[:1], indent=1))
    (out / "views-all.json").write_text(json.dumps(views, indent=1))
    print(f"{len(views)} views, CPU mean {sum(v['cpuSeconds'] for v in views) / len(views):.2f} s")


def parse(path):
    """One dict per rendered view, in drawing order. A value Cycles did not log is None."""
    views, block, waiting = [], None, {}
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        stamp = STAMP.match(line)
        now, text = None, line
        if stamp:
            now = int(stamp[1] or 0) * 3600 + int(stamp[2]) * 60 + float(stamp[3])
            text = stamp[5]
            if text.startswith("Start rendering"):
                block = dict(kernelLoad=None, bvh=None, pathTracing=None, render=None, renderNoSync=None,
                             samples=None, device=None, hardwareRt=None, kernels=[], warnings=[])
                views.append(block)
                waiting = {}
        if block is None:
            continue
        if now is not None and stamp[4] == "render" and "|" in text:
            # A phase lasts from its first status line to the next status line that names something else.
            for key, label in (("kernelLoad", "Loading render kernels"), ("bvh", "Updating Scene BVH")):
                if label in text:
                    waiting.setdefault(key, now)
                elif key in waiting:
                    block[key] = round((block[key] or 0) + now - waiting.pop(key), 3)
        for key, pattern in (("render", r"Total render time: " + NUMBER),
                             ("renderNoSync", r"Render time \(without synchronization\): " + NUMBER),
                             ("pathTracing", r"^\s*\|?\s*Path Tracing\s+" + NUMBER)):
            found = re.search(pattern, text)
            if found:
                block[key] = float(found[1])
        found = re.search(r"Rendered (\d+) samples in", text)
        if found and stamp:             # the closing report repeats the total without a timestamp
            block["samples"] = (block["samples"] or 0) + int(found[1])
        found = re.search(r"Path tracing on: (.*)", text)
        if found:
            block["device"] = found[1].strip()
        found = re.search(r"Hardware Ray-Tracing: (.*)", text, re.I)
        if found:
            block["hardwareRt"] = found[1].strip()
        if re.search(r"kernel", text, re.I) and re.search(r"cubin|ptx|\.zst|CPU kernels|OptiX|CUDA", text):
            if text.strip() not in block["kernels"]:
                block["kernels"].append(text.strip()[:200])
        if re.search(r"out of memory|shared memory|host memory|fall(ing)? back|\bfailed\b", text, re.I):
            block["warnings"].append(text.strip()[:200])
    return views


def merge(out, log):
    path = out / "times.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    views = parse(log)
    if len(rows) != len(views):
        sys.exit(f"{len(rows)} rows but {len(views)} renders in {log}")
    for row, view in zip(rows, views):
        row["log"] = view
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    # Cycles names the device "NAME (OptiX) [CUDA_..._OptiX]" under OptiX and "NAME [CUDA_...]" under CUDA.
    def reported(row):
        text = (row["log"]["device"] or "").lower()
        if row["backend"] == "CPU":
            return "cuda" not in text and "optix" not in text
        return text.endswith("_optix]") if row["backend"] == "OPTIX" else "[cuda_" in text and "optix" not in text
    wrong = [r["number"] for r in rows if not reported(r)]
    if wrong:
        sys.exit(f"Cycles did not report {rows[0]['backend']} for views {wrong}: {views[wrong[0]]['device']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--log", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("rest", nargs=argparse.REMAINDER)
    sub.add_parser("parse").add_argument("log", type=Path)
    views = sub.add_parser("views")
    views.add_argument("--run-e", type=Path, required=True)
    views.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "views":
        write_views(args.run_e, args.out)
        return
    if args.command == "parse":
        for view in parse(args.log):
            print(json.dumps(view))
        return
    sys.path.insert(0, str(HERE.parents[1]))
    import runner
    rest = args.rest[1:] if args.rest[:1] == ["--"] else args.rest
    runner.run_blender(["--factory-startup", "--threads", "22", "--debug-cycles", "--log", "render,cycles*",
                        "--log-level", "debug", "--python-exit-code", "1", "--python", str(HERE / "gpu_trial.py"),
                        "--", *rest, "--out", str(args.out), "--cycles-print-stats"], args.log)
    merge(args.out, args.log)
    print("Finished", args.log)


if __name__ == "__main__":
    main()
