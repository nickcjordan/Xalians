"""Pick the highest WebP quality that fits both preview scales and their manifests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from export import publish
from job import read, save
from pack_product import PROFILE, run, scores, verified

PAGE = dict(PROFILE, name="page-preview", sheetFormat="webp")


class PreviewTooLarge(ValueError):
    pass


def highest(budget, attempt):
    # File sizes need not be monotonic. Stop at the first fit, even for a local dip.
    if budget < 1:
        raise ValueError("Set a positive byte budget")
    for quality in range(100, -1, -1):
        size = attempt(quality)
        if size is not None and size <= budget:
            return quality, size
    raise PreviewTooLarge(f"No lossy profile fits {budget} bytes with all frames and exact alpha")


def compact(path, data):
    blob = json.dumps(data, separators=(",", ":"), allow_nan=False).encode()
    path.write_bytes(blob)
    return len(blob)


FILE_CAP = 32 * 1024**2


def needs_split(stage, db):
    return stage == "B" and min(map(float, db.values())) < 36.0


def preview_sources(original, packed, sources, decimated):
    """Require an exact integer sampling of each timeline, including source provenance."""
    if set(original) != set(packed) or (sources and set(sources) != set(original)):
        raise ValueError("Incomplete preview timeline")
    selected = {}
    for name, clip in original.items():
        dest = packed[name]
        fps = 12 if decimated else clip["fps"]
        stride, remainder = divmod(clip["fps"], fps)
        ids = range(0, clip["frameCount"], stride) if stride else ()
        if (remainder or not stride or dest["fps"] != fps or dest["frameCount"] != len(ids)
                or any(clip.get(k) != dest.get(k) for k in ("loop", "durationMs", "markers", "travel"))):
            raise ValueError(f"Preview timeline changed for {name}")
        if sources:
            if len(sources[name]) != clip["frameCount"]:
                raise ValueError(f"Incomplete source mapping for {name}")
            selected[name] = sources[name][::stride]
    return selected


def verify_preview(build, preview):
    original = build/"atlas"
    profile = read(original/"profile.json")
    for s in profile["scales"]:
        root = build/preview["atlasBase"][str(s)]
        trial = read(root/"profile.json")
        clips = read(root/f"{s}x/atlas.json")["clips"]
        expected = preview_sources(read(original/f"{s}x/atlas.json")["clips"], clips,
                                   profile.get("frameSources"), preview["splitRates"] and s == 2)
        if (expected != trial.get("frameSources", {}) or s not in trial["scales"] or
                trial.get("lookBySource") != profile.get("lookBySource") or
                trial.get("repairMasters") != profile.get("repairMasters") or
                trial.get("closedMasters") != profile.get("closedMasters") or
                trial.get("liningMasters") != profile.get("liningMasters") or
                preview["fps"][str(s)] != {k:v["fps"] for k,v in clips.items()}):
            raise ValueError(f"Preview sources or frame rates changed at {s}x")


def page(out, budget=48*1024**2, workers=4, *, split=False, trial=None):
    hashes = verified(out)
    original = out / "atlas"
    profile = read(original / "profile.json")
    if profile["sheetFormat"] != "webp-lossless" or profile["scales"] != PAGE["scales"]:
        raise ValueError("Build and validate the two-scale lossless atlas first")
    # Reuse the packer's exact lossless pixel layouts. No scaling or shelf packing
    # is repeated inside the quality search. Still validate against every source PNG.
    with TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        sources = {1: original, 2: original}
        if split:
            # Atlas v2 scales in one profile must share a timeline. Build the
            # two 12 fps tracks from the exact even samples, then validate each
            # independent profile against the full frame source.
            sources[2] = work / "decimated"
            spec = work / "profile.json"
            clips = read(out / "frames/frames.json")["clips"]
            save(spec, dict(PROFILE, scales=[2], fps={name: 12 for name in clips}))
            run("pack.py", out / "frames", sources[2], "--profile", spec, "--jobs", workers)
        return encode_preview(out, budget, workers, hashes, profile, sources, split, trial)


def encode_preview(out, budget, workers, hashes, profile, sources, split, trial):
    views = {s: read(sources[s] / f"{s}x/atlas.json") for s in PAGE["scales"]}
    metadata = {}
    for s, view in views.items():
        selected = preview_sources(read(out/f"atlas/{s}x/atlas.json")["clips"], view["clips"],
                                   profile.get("frameSources"), split and s == 2)
        metadata[s] = dict(profile, frameSources=selected) if selected else profile
    tasks = [(s, p) for s, view in views.items() for p in view["pages"]]
    tasks.sort(key=lambda pair: -pair[1]["bytes"])
    for v in views.values():
        v["profile"] = PAGE["name"]
    with TemporaryDirectory(dir=out) as tmp, ThreadPoolExecutor(workers) as pool:
        target = Path(tmp) / "atlas"
        roots = {1: target / "cards", 2: target / "stage"} if split else {s: target for s in views}
        for s in views:
            (roots[s] / f"{s}x").mkdir(parents=True)

        def encode(task, quality):
            scale, info = task
            name = Path(f"{scale}x") / info["file"]
            path = roots[scale] / name
            with Image.open(sources[scale] / name) as image:
                image.save(path, quality=quality, method=4, alpha_quality=100, exact=True)
            blob = path.read_bytes()
            info.update(bytes=len(blob), sha256=sha256(blob).hexdigest())
            return len(blob)

        def attempt(q):
            size = 0
            for start in range(0, len(tasks), workers):
                sizes = list(pool.map(lambda t: encode(t, q), tasks[start:start+workers]))
                size += sum(sizes)
                if size > budget or max(sizes) > FILE_CAP:
                    print(f"Q{q} over budget on pages alone", flush=True)
                    return None
            totals = {str(s): sum(p["bytes"] for p in v["pages"]) for s, v in views.items()}
            for scale, view in views.items():
                size += compact(roots[scale] / f"{scale}x/atlas.json", view)
            for root in dict.fromkeys(roots.values()):
                scales = [s for s in views if roots[s] == root]
                subset = {str(s): totals[str(s)] for s in scales}
                size += compact(root / "profile.json", dict(metadata[scales[0]], name=PAGE["name"], sheetFormat="webp",
                                                            scales=scales, quality=q, totalBytes=subset))
            print(f"Q{q} {size} bytes including metadata", flush=True)
            return size

        try:
            quality, size = highest(budget, attempt)
        except PreviewTooLarge:
            if split or read(out / "export.json")["stage"] != "B":
                raise
            return page(out, budget, workers, split=True, trial=dict(overBudget=True))
        options = ["--frames", out / "frames", "--jobs", workers]
        if read(out / "export.json")["stage"] == "R":
            options.append("--allow-missing")
        log = "\n".join(run("validate.py", root, *options, allow_quality_failure=True)
                        for root in dict.fromkeys(roots.values()))
        db = scores(log)
        stage = read(out / "export.json")["stage"]
        if not split and needs_split(stage, db):
            prior = dict(quality=quality, bytes=size, psnrDb=db)
            print("Both-scale 24 fps preview below 36 dB", prior, flush=True)
            (out / "review/page-full-rate-validation.txt").write_text(log, encoding="utf-8")
            return page(out, budget, workers, split=True, trial=prior)
        largest = max(f.stat().st_size for f in target.rglob("*") if f.is_file())
        if largest > FILE_CAP:
            raise ValueError("Page file over 32 MiB")
        if verified(out) != hashes:
            raise ValueError("Lossless product changed during preview encoding")
        report = dict(losslessInputs=hashes, label="Lossy page preview", quality=quality, budgetBytes=budget, bytes=size,
                      pageBytes={str(s): sum(p["bytes"] for p in v["pages"]) for s,v in views.items()},
                      psnrDb=db, passed=min(map(float, db.values())) >= 38, largestFile=largest,
                      splitRates=split, fullRateTrial=trial,
                      atlasBase={str(s): (Path("page-atlas")/root.relative_to(target)).as_posix()
                                 for s, root in roots.items()},
                      fps={str(s): {n: c["fps"] for n, c in v["clips"].items()} for s,v in views.items()})
        if split:
            reason = "exceeded the budget" if trial.get("overBudget") else "fell below 36 dB"
            report["reason"] = f"Full-rate preview {reason}. Cards retain source rates. Stage uses 12 fps."
        marker = "cards/profile.json" if (out/"page-atlas/cards/profile.json").exists() else "profile.json"
        publish(target, out / "page-atlas", marker)
    save(out / "page-preview.json", report if split else dict(PAGE, quality=quality))
    save(out / "review/page-preview.json", report)
    (out / "review/page-validation.txt").write_text(log, encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--budget", type=int, default=48*1024**2, help="Byte cap for both scales together")
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()
    page(args.out.resolve(), args.budget, args.jobs)

