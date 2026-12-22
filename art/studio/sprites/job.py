"""Start or resume a detached studio job, or stop it after its current frame."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import runner
from transfer import digest, gate
from emission import valid_emit
from journal import records
from plan import FACINGS, jobs, layer_path, layer_samples, seed, preflight


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def mixed_look(out):
    """Only the historical Run C folder uses the alternate and full-rate gates."""
    return out.name == "run-c" and not (out/"single-scene.json").exists()


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temp.replace(path)


def valid(path, size):
    try:
        with path.open("rb") as stream:
            stream.seek(-12, 2)
            if stream.read() != bytes.fromhex("0000000049454e44ae426082"):
                return False
        with Image.open(path) as im:
            if im.format != "PNG" or im.mode != "RGBA" or im.size != tuple(size):
                return False
            im.verify()
        with Image.open(path) as im:
            im.load()
            return im.getbbox() is not None
    except (OSError, ValueError, SyntaxError):
        return False


DEVICES = ("CPU", "OPTIX")


def render_device(out):
    """The device a run folder is declared for. CPU unless `job.py start --device OPTIX` declared otherwise."""
    path = out / "render-device.json"
    device = read(path)["device"] if path.exists() else "CPU"
    if device not in DEVICES:
        raise ValueError(f"Unknown render device {device}")
    return device


def same_device(parent, child):
    """Frames from two caches may be combined only when one device drew both."""
    if render_device(parent) != render_device(child):
        raise ValueError(f"One device per product: {parent.name} is {render_device(parent)}, "
                         f"{child.name} is {render_device(child)}")


def declare_device(out, device):
    """Record the device before the first frame. A cache that already has frames keeps its device."""
    if device is None or device == render_device(out):
        return
    cache = out / "cache"
    if (cache / "settings.json").exists() or (cache.exists() and any(cache.rglob("*.png"))):
        raise ValueError(f"This cache was drawn on the {render_device(out)}. One device per product: "
                         "use a fresh run folder for another device.")
    if device == "CPU":
        (out / "render-device.json").unlink()
    else:
        save(out / "render-device.json", dict(device=device))


def signatures(out, bounces, samples=16, split=False):
    source = read(out / "source.json")
    inputs = {key: source[key] for key in ("lookSha256", "motionSha256", "clipsSha256",
                                           "bridgeSha256", "referenceSha256") if key in source}
    if source.get("lookSha256"):
        inputs["masterScale"] = read(out / "measure.json")["scale"]
        inputs["run"] = out.name
        if (out/"single-scene.json").exists():
            inputs["singleScene"] = digest(out/"single-scene.json")
    return {"scene": (out / "scene.blend").stat().st_mtime_ns, "samples": samples, "bounces": bounces,
            "measure": digest(out / "measure.json"), "source": digest(out / "source.json"),
            "sceneSha256": digest(out / "scene.blend"),
            "seed": 654, "renderer": 1, **({"splitSamples": True} if split else {}),
            # A CPU cache keeps the signature it always had. Only a GPU cache names its device.
            **({"device": render_device(out)} if render_device(out) != "CPU" else {}),
             **({"inputs": inputs} if source.get("lookSha256") else {})}


def sample_records(cache):
    path = cache / "times.jsonl"
    if not path.exists():
        return {}
    return {(d["clip"], d["facing"], d["index"], d["layer"]): (d.get("samples"), d.get("seed"))
            for d in records(path)}


def prepare(out, stages, passes, bounces, clips=None, samples=None, split=None):
    measure = read(out / "measure.json")
    source = read(out / "source.json")
    gate(out, source, measure)
    rows = source["rows"]
    if (out/"alternate.json").exists():
        alternate = read(out/"alternate.json")
        if clips and set(clips) & set(alternate):
            raise ValueError("Use the alternate scene for reserved clips")
        rows = [r for r in rows if r["name"] not in alternate]
    cache = out / "cache"
    cache.mkdir(exist_ok=True)
    if source.get("emit") and not (out / "halo.json").exists():
        stable = mixed_look(out) or (out/"single-scene.json").exists()
        config = read(HERE / ("run-c.json" if stable else "halo.json"))
        if not source.get("hornMask"):
            config["hornBloom"]["enabled"] = False
            config["enabled"] = False
        save(out / "halo.json", config)
    meta = cache / "settings.json"
    if samples is None:
        samples = read(meta)["samples"] if meta.exists() else 16
    if samples < 1:
        raise ValueError("Samples per layer must be positive")
    if source.get("bridgeSha256") and bounces:
        raise ValueError("Use the delivered light path in production")
    if split is None:
        split = meta.exists() and read(meta).get("splitSamples", False)
    if (split or samples == 9 and source.get("emit")) and source.get("lookSha256") and not all(source.get(k) for k in
            ("bridgeSha256", "mouthException", "hornMask", "emit")):
        raise ValueError("Production requires a bridged scene, closed home, Emit and HornMask")
    if split and (samples != 3 or set(stages) - {"A", "B"} or ("B" in stages and passes < 2)):
        raise ValueError("Use 3+6 for Pass A and one 9 for odd frames with --stages B --passes 2")
    spec = signatures(out, bounces, samples, split)
    plan = None
    if (out/"single-scene.json").exists():
        from single_scene import verify_plan
        plan = verify_plan(out, source, measure)
        allowed = {"proof"} if plan["rehearsal"] else {"proof", "A", "B"}
        if (samples != 9 or split or passes != 1 or set(stages) - allowed
                or ("proof" in stages and clips)):
            raise ValueError("Use a single nine-sample layer and a permitted single-scene stage")
    if measure["stamp"] != spec["scene"]:
        raise ValueError("Remeasure after assembly")
    if meta.exists() and read(meta) != spec:
        raise ValueError("Cache belongs to another scene, camera or sample count. Use a fresh cache.")
    if not meta.exists():
        if any(cache.rglob("*.png")):
            raise ValueError("Cache images without settings. Restore the matching settings or start fresh.")
        save(meta, spec)
    if clips:
        if set(clips) - set(measure["frames"]):
            raise ValueError("Unknown clip")
        by_name = {r["name"]: r for r in rows}
        rows = [by_name[k] for k in clips]
    repair = None
    if "repair" in stages or out.name == "repair":
        from repair_views import repair_schedule, matte_modes
        if list(stages) != ["repair"] or clips or split or samples != 9 or passes != 1 or bounces or plan:
            raise ValueError("Use only the nine-sample v6 repair queue")
        repair = repair_schedule(out)[2]
        modes = matte_modes(out)

    def enumerate_stage(stage):
        if stage == "repair":
            return repair
        if stage == "proof":
            if not plan:
                raise ValueError("Run single_scene.py first")
            return ((name, view, i) for name, i in plan["trial"] + plan["poses"] for view in FACINGS)
        if stage == "B" and plan:
            from single_scene import routing
            table = routing(out, rows, measure, stage)
            return ((name, view, actual) for name, mapping in table.items()
                    for _, actual in mapping.values() for view in FACINGS)
        if stage == "preflight":
            return preflight(measure)
        if stage in ("lips", "between"):
            from inbetweens import check_scene, pending as additions
            from sources import APPROVED_LIP
            if source.get("lookSha256") != APPROVED_LIP or samples != 9 or split:
                raise ValueError("Use the approved v4b single layer of nine samples")
            check_scene(out, source, measure)
            return additions(out, rows, measure, stage)
        return jobs(rows, stage, measure["poses"])

    ordered = dict.fromkeys((*job, layer) for stage in stages
                            for job in enumerate_stage(stage)
                            for layer in range(1, len(layer_samples(spec, job[2], passes)) + 1))
    emit = source.get("emit", False)
    if "glow" in stages and not emit:
        raise ValueError("Use --emit for glow samples")
    require_receipt = split or (samples == 9 and emit)
    receipts = sample_records(cache) if require_receipt else {}

    def needs_render(key):
        path = layer_path(cache, *key)
        size = measure["facings"][key[1]]["canvas"]
        if require_receipt and receipts.get(key) != (layer_samples(spec, key[2], passes)[key[3]-1], seed(key[3])):
            return True
        return not valid(path, size) or (emit and not valid_emit(
            path, size, source.get("hornMask", False), source.get("eyeMask", False)))

    if plan:
        # Check the cache at the handoff between passes, with Blender stopped.
        with ThreadPoolExecutor(4) as pool:
            pending = [key for key, needed in zip(ordered, pool.map(needs_render, ordered)) if needed]
    else:
        pending = [key for key in ordered if needs_render(key)]
    batch = dict(stages=stages, samples=samples, bounces=bounces, passes=passes, clips=clips,
                 pending=pending, emit=emit, hornMask=source.get("hornMask", False), total=len(ordered), splitSamples=split,
                 cached=len(ordered) - len(pending))
    if repair:
        batch["faceModes"] = {f"{k}/{v}/{i}": modes[k, v, i][0] for k, v, i in repair}
    if plan and "predictClosed" in plan:
        from plan import lid_state
        batch["verifyEyes"] = True
        batch["faceModes"] = {}
        for k, v, i, _ in pending:
            visible = i not in plan["predictClosed"].get(k, {}).get(v, [])
            state = lid_state(visible, k, v, measure["frames"][k][i]["controls"])
            batch["faceModes"][f"{k}/{v}/{i}"] = state
    if source.get("eyeMask"):
        batch["eyeMask"] = True
    if render_device(out) != "CPU":
        batch["device"] = render_device(out)
    save(out / "queue.json", batch)
    return batch


def supervise(out, threads, timing):
    production = (out/"single-scene.json").exists() or out.name == "repair"
    prefix = "sprites2-" if production else "sprites1-"
    log = prefix + out.name
    if (out/"single-scene.json").exists() and not read(out/"single-scene.json")["rehearsal"]:
        log += "-" + "-".join(read(out/"queue.json")["stages"])
    command = [sys.executable, str(HERE / "run.py"), "--log", log]
    if timing:
        command.append("--timing")
    if production:
        command.extend(["--limit", str(threads)])
    command.extend(["render", str(out), "--threads", str(threads)])
    try:
        if not read(out / "control.json")["stop"]:
            if render_device(out) == "CPU":
                subprocess.run(command, check=True)
            else:
                import gpu_watch
                seen = gpu_watch.run_guarded(command, out / "gpu-memory.log")
                print("Peak graphics memory", seen["peakMiB"], "MiB of limit", gpu_watch.LIMIT_MIB,
                      "| hottest", seen["maxTempC"], "C, least thermal headroom", seen["minHeadroomC"], "C", flush=True)
        if read(out / "control.json")["stop"]:
            state = "stopped"
        else:
            batch = read(out / "queue.json")
            left = prepare(out, batch["stages"], batch["passes"], batch["bounces"], batch["clips"])["pending"]
            if left:
                raise RuntimeError(f"Missing or invalid frame: {left[0]}")
            state = "complete"
    except BaseException:
        state = "failed"
        raise
    finally:
        save(out / "job.json", dict(state=state, pid=os.getpid(), ended=time.time()))
        (out / "blender.pid").unlink(missing_ok=True)
        print(state, flush=True)


def allocation(out, threads):
    """Keep a live allocation change across the motion, A, B and quality jobs."""
    path = out / "control.json"
    if threads is None:
        threads = read(path)["threads"] if path.exists() else 12
    if type(threads) is not int or not 1 <= threads <= 24:
        raise ValueError("Set threads to an integer between 1 and 24")
    return threads


def start(out, args):
    state = out / "job.json"
    if state.exists():
        current = read(state)
        if current["state"] == "running" and runner.pid_alive(current["pid"]):
            raise SystemExit("Job already running")
    child = out / "blender.pid"
    if child.exists() and runner.pid_alive(int(child.read_text())):
        raise SystemExit("Blender is still active")
    if args.passes < 1:
        raise ValueError("Need a positive pass count")
    declare_device(out, args.device)
    batch = prepare(out, args.stages, args.passes, args.bounces, args.clips, args.samples, args.split_samples)
    print(batch["cached"], "cached of", batch["total"])
    if not batch["pending"]:
        save(state, dict(state="complete", pid=None, ended=time.time()))
        return
    threads = allocation(out, args.threads)
    save(out / "control.json", dict(threads=threads, pause=False, stop=False))
    with (out / "job.log").open("ab") as log:
        command = [sys.executable, str(Path(__file__).resolve()), "worker", str(out),
                   "--threads", str(threads)]
        if args.timing:
            command.append("--timing")
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, creationflags=subprocess.DETACHED_PROCESS |
                                subprocess.CREATE_NEW_PROCESS_GROUP)
    save(state, dict(state="running", pid=proc.pid, started=time.time()))
    print("Supervisor PID", proc.pid, "Blender PID will be in", child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop", "worker", "status"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--stages", nargs="+", choices=["repair", "proof", "lips", "between", "yawn", "emotes", "preflight", "motion", "R", "A", "B", "glow"], default=["motion"])
    parser.add_argument("--split-samples", action="store_true", default=None,
                        help="Use 3+6 on even indices and 9 on odd indices. Inherited by later jobs.")
    parser.add_argument("--samples", type=int, help="Fixed samples per layer. Defaults to the existing cache or 16.")
    parser.add_argument("--passes", type=int, default=1)
    parser.add_argument("--bounces", type=int, choices=[0, 4, 6, 8], default=0)
    parser.add_argument("--clips", nargs="+")
    parser.add_argument("--threads", type=int, help="Default to the last allocation, initially 12.")
    parser.add_argument("--timing", action="store_true")
    parser.add_argument("--device", choices=DEVICES,
                        help="Set once, before the first frame of a run folder. Defaults to the folder's device, initially CPU.")
    args = parser.parse_args()
    out = args.out.resolve()
    if args.action == "worker":
        supervise(out, allocation(out, args.threads), args.timing)
    elif args.action == "start":
        start(out, args)
    elif args.action == "stop":
        path = out / "control.json"
        save(path, dict(read(path), stop=True))
    else:
        print(read(out / "job.json"))
        log = out / "cache/times.jsonl"
        if log.exists():
            print(list(records(log))[-1:] or "No completed frames")


if __name__ == "__main__":
    main()
