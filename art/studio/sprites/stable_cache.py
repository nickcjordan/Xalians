"""Cache CPU-denoised images before any cleanup or glow. The originals stay immutable."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
import os
from pathlib import Path
import time

from PIL import Image

from denoise import denoise, stable
from transfer import digest


SETTINGS = dict(method="Stable", library="Open Image Denoise 2.5.0", device="CPU", threads=1,
                srgb=True, neutral=.5, originalSigma=2.5, detailSigma=1.5,
                implementation=digest(Path(__file__).with_name("denoise.py")))


@lru_cache(maxsize=1)
def library_identity():
    config = json.loads((Path(__file__).resolve().parents[1]/"runner.json").read_text())
    blender = Path(os.environ.get(config["blenderEnv"]) or config["blenderDefault"])
    folder = blender.parent/"blender.shared"
    return {name: digest(folder/name) for name in ("OpenImageDenoise.dll", "OpenImageDenoise_core.dll",
            "OpenImageDenoise_device_cpu.dll", "tbb12.dll", "tbbmalloc.dll")}


def verify(out):
    if (json.loads((out/"denoise.json").read_text()) != SETTINGS
            or json.loads((out/"denoise-library.json").read_text()) != library_identity()):
        raise ValueError("Stable settings or library changed")


def cached(out, path, build=False):
    dest = out/"stable"/path.relative_to(out/"cache")
    meta = dest.with_suffix(".json")
    raw = digest(path)
    if dest.exists() and meta.exists():
        record = json.loads(meta.read_text())
        if (record["raw"] == raw and record["implementation"] == SETTINGS["implementation"]
                and digest(dest) == record["output"]):
            return dest
    if not build:
        raise ValueError(f"Missing or outdated denoise cache for {path}")
    start = time.perf_counter()
    with Image.open(path) as src:
        before = src.convert("RGBA")
    result = stable(before, denoise(before))
    if before.getchannel("A").tobytes() != result.getchannel("A").tobytes():
        raise ValueError("Coverage changed")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(f".{os.getpid()}.tmp")
    result.save(tmp, "PNG", compress_level=2)
    tmp.replace(dest)
    record = dict(implementation=SETTINGS["implementation"], raw=raw,
                  output=digest(dest), seconds=round(time.perf_counter()-start, 3))
    tmp.write_text(json.dumps(record))
    tmp.replace(meta)
    print(path.relative_to(out/"cache"), record["seconds"], flush=True)
    return dest


def populate(out, watch, jobs=1):
    stop = out/"stop-denoise"
    if watch and stop.exists():
        raise ValueError("Clear stop-denoise before starting a new watcher")
    identity = out/"denoise-library.json"
    if not identity.exists():
        if (out/"stable").exists():
            raise ValueError("Missing library provenance for existing cache")
        identity.write_text(json.dumps(library_identity(),indent=2))
    settings = out/"denoise.json"
    if settings.exists() and json.loads(settings.read_text()) != SETTINGS:
        raise ValueError("Review changes to denoise settings")
    if not settings.exists():
        settings.write_text(json.dumps(SETTINGS, indent=2))
    verify(out)
    print("PID", os.getpid(), flush=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        sweep(out, watch, pool, jobs, stop)


def sweep(out, watch, pool, jobs, stop):
    seen = set()
    while True:
        files = sorted((out/"cache").glob("*/*/*/001.png"), key=lambda p: p.stat().st_mtime_ns)
        stamps = [(path, path.stat().st_mtime_ns) for path in files]
        pending = [item for item in stamps if item not in seen]
        def process(item):
            if not watch or not stop.exists():
                cached(out, item[0], True)
        for start in range(0,len(pending),jobs*4):
            if watch and stop.exists():
                return
            batch = pending[start:start+jobs*4]
            list(pool.map(process,batch))
            seen.update(batch)
        if not watch or stop.exists():
            return
        time.sleep(6)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--watch", action="store_true")
    p.add_argument("--jobs", type=int, default=1)
    a = p.parse_args()
    populate(a.out.resolve(), a.watch, a.jobs)

