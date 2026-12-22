"""Publish one immutable validated product beside the current frames and review."""
import argparse
import json
from pathlib import Path
from html import escape
from shutil import copy2, copytree
import subprocess
import sys
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor

from page import page, verify_preview

from job import mixed_look, read
from transfer import digest
from pack_product import verified
from export import passes
from sources import roots, routes
from plan import samples


def release_step(out, number, repeat=False):
    if number == 1:
        if repeat:
            raise ValueError("No product to repeat")
        plan = out/"single-scene.json"
        if plan.exists() and "matteReference" in read(plan):
            return 2  # Publish both passes together.
        return 1
    previous = out / "products" / str(number-1) / "product.json"
    if not previous.is_file():
        raise ValueError("Publish the preceding product first")
    return read(previous).get("renderStep", number-1) + (0 if repeat else 1)


def schedule(out, number, repeat=False):
    step = release_step(out, number, repeat)
    source = read(out / "source.json")
    settings = read(out / "cache/settings.json") if source.get("emit") else {}
    split = settings.get("splitSamples", False)
    if (out/"single-scene.json").exists():
        from single_scene import verify_plan
        plan = verify_plan(out, source, read(out/"measure.json"))
        if plan["rehearsal"] or step not in (1, 2) or settings.get("samples") != 9 or split:
            raise ValueError("Require the single-scene production schedule")
        if not (out/"sweep-1.md").exists() or read(out/"sweep.json")["key"][0] != plan["scene"]:
            raise ValueError("Complete the matching strand sweep before publication")
    if source.get("emit") and (split or settings.get("samples") != 9):
        stage = "A" if step <= 2 else "B"
        expected = 1 if step == 1 else (max(2, step-1) if split else max(3, step))
    else:
        stage = "A" if step == 1 else "B"
        expected = max(1, step-1)
    if mixed_look(out) and number >= 2 and (stage != "B" or expected != 1 or split
            or settings.get("samples") != 9 or step != 2):
        raise ValueError("Run C product 2 needs all in-betweens and nine samples")
    if number > 1:
        prev = out / "products" / str(number-1)
        if not (prev / "product.json").is_file():
            raise ValueError("Publish the preceding product first")
        prior = read(prev / "product.json")
        if (prior["number"] != number-1 or prior["files"]["source.json"] != digest(out/"source.json")
                or prior["files"]["measure.json"] != digest(out/"measure.json")):
            raise ValueError("Product sequence changed scene or measurement")
    paths = roots(out, source["rows"])
    rows = [row for row in source["rows"] if row["name"] in paths]
    first_only = source.get("emit", False) and step == 1
    by_frame = routes(out, rows, stage, paths, read(out/"measure.json") if stage == "B" else None)
    layers = {row["name"]: passes(paths[row["name"]] / "cache", row["name"], samples(row, stage), False, first_only, split,
                                 by_frame.get(row['name']))
              for row in rows}
    if not rows or len(layers) != len(rows) or set(layers.values()) != {expected}:
        raise ValueError(f"Product {number} requires {expected} complete layers of every unique source clip")
    if mixed_look(out) and stage == "B":
        if len(rows) != 15 or sum(2 * len(samples(r, stage)) for r in rows) != 988:
            raise ValueError("Run C requires 988 views")
    if mixed_look(out) and stage == "A":
        count = sum(2*len(samples(r,stage)) for r in rows)
        pending = read(out/"alternate.json").get("emote.yawn") is None
        if ((len(rows),count) != ((14,516) if pending else (15,576)) or settings["samples"] != 9
                or split or "emote.cheer" not in paths):
            raise ValueError("Incomplete Run C Pass A")
    return stage, layers


def verify_pages(folder):
    for scale in read(folder / "profile.json")["scales"]:
        directory = folder / f"{scale}x"
        manifest = read(directory / "atlas.json")
        for item in manifest["pages"]:
            if digest(directory / item["file"]) != item["sha256"]:
                raise ValueError(f"Failed {folder.name} page copy at {scale}x")


def identify(build, run, number, preview):
    source = read(build / "source.json")
    look = Path(source["look"]).parent.name
    clips = Path(source.get("clips", "fixture")).name
    label = f"{run} / product {number} / {look} / clips {clips}"
    if (build/"export.json").is_file():
        for name,look in read(build/"export.json").get("lookByClip",{}).items():
            label += f" / {name} {look}"
        report = read(build/"export.json")
        if "repairMasters" in report:
            label += " / v6 face repairs"
        elif report.get("frameSources") and "singleLook" not in report:
            label += " / v4b open emotes and in-betweens"
    index = build / "index.html"
    html = index.read_text(encoding="utf-8")
    html = html.replace("Studio HD</title>", f"Studio HD | {escape(label)}</title>")
    html = html.replace("MOTION REVIEW</small>", f"{escape(label)}</small>")
    index.write_text(html, encoding="utf-8")
    card = build / "sprites-card.md"
    info = f"**{label}**\n\n"
    if preview:
        db = preview["psnrDb"]
        quality = "meets" if preview["passed"] else "falls below"
        info += (f"Use `atlas/` for lossless playback. The lossy page preview in `page-atlas/` uses "
                 f"Q{preview['quality']} and {preview['bytes']:,} bytes including metadata. "
                 f"PSNR is {db['1']} dB at 1x and {db['2']} dB at 2x. "
                 f"The preview {quality} the 38 dB target. Alpha is exact.\n\n")
        if preview.get("splitRates"):
            info += (preview["reason"] + " Use `./page-atlas/cards` for the 1x source rates and "
                     "`./page-atlas/stage` for the 2x 12 fps stage. These have separate profile manifests.\n\n")
    if not card.exists():
        return
    title, body = card.read_text(encoding="utf-8").split("\n\n", 1)
    card.write_text(title+"\n\n"+info+body, encoding="utf-8")


def current_probe(path, layers, review_round):
    if path.name.startswith("glow-depth-"):
        return False
    if path.name.startswith("clamp-test-"):
        return path.name == f"clamp-test-{review_round}.json"
    if path.name.startswith("grain-") and path.suffix == ".json":
        probe = read(path)
        return "clip" in probe and layers.get(probe["clip"]) == probe["layers"]
    return True


def snapshot(out, number, review_round, page_budget=None, repeat=False):
    """Copy the whole delivery to a private directory before exposing the new name."""
    products = out / "products"
    products.mkdir(exist_ok=True)
    dest = products / str(number)
    if dest.exists():
        raise FileExistsError(f"Product {number} has already been published")
    stage, layers = schedule(out, number, repeat)
    export = read(out / "export.json")
    if export["stage"] != stage or export["passes"] != layers:
        raise ValueError("Unexpected exported pass or layer count")
    if "halo" in export and export["halo"] != read(out / "halo.json"):
        raise ValueError("Halo settings changed since export")
    verified(out)
    with TemporaryDirectory(dir=products) as temp:
        build = Path(temp) / "product"
        build.mkdir()
        files = ["index.html", "viewer-embed.js", "viewer-embed.css", "studio-hd.json", "export.json",
                 "source.json", "measure.json", "sprites-card.md"]
        for name in files:
            copy2(out / name, build / name)
        for item, fingerprint in export.get("finishInputs", {}).items():
            target = build/item
            target.parent.mkdir(parents=True, exist_ok=True)
            copy2(out/item, target)
            if digest(target) != fingerprint:
                raise ValueError("Settings changed during product copy")
        if export.get("halo", {}).get("coatLight"):
            copy2(out / "atlas-notes.md", build / "atlas-notes.md")
        for name in ("transfer.md", "consumer.json", "halo.json"):
            if (out / name).exists():
                copy2(out / name, build / name)
        copytree(out / "atlas", build / "atlas")
        preview = None
        if page_budget is not None:
            preview = read(out / "review/page-preview.json")
            if preview["losslessInputs"] != verified(out) or preview["budgetBytes"] != page_budget:
                raise ValueError("Page preview does not belong to this product")
            copytree(out / "page-atlas", build / "page-atlas")
            copy2(out / "page-preview.json", build / "page-preview.json")
            size = sum(p.stat().st_size for p in (build / "page-atlas").rglob("*") if p.is_file())
            if size != preview["bytes"] or size > page_budget:
                raise ValueError("Wrong preview byte count")
        review = build / "review"
        review.mkdir()
        for path in (out / "review").iterdir():
            if not path.is_file():
                continue
            if (path.stem == "glow-depth-2" and repeat and stage == "A"
                    and not export.get("halo", {}).get("coatLight")):
                copy2(path, review / path.name)
                continue
            if path.name.startswith(("halo-", "inner-bloom-")):
                proofs = {1: ("halo-2",), 2: ("halo-3", "inner-bloom-1")}
                if path.stem not in proofs.get(number, ()):
                    continue
            elif path.suffix == ".jpg" and not path.name.endswith(f"-{review_round}.jpg"):
                continue
            if page_budget is None and path.name.startswith("page-"):
                continue
            if path.name.startswith(("steps-", "motion-")) and not path.stem.endswith(f"-{review_round}"):
                continue
            if path.name.startswith("quality-") and path.name != f"quality-{review_round}.json":
                continue
            if not current_probe(path, layers, review_round):
                continue
            copy2(path, review / path.name)
        verify_pages(build / "atlas")
        if preview:
            verify_preview(build, preview)
            for base in set(preview["atlasBase"].values()):
                verify_pages(build / base)
        identify(build, out.name, number, preview)
        summary = dict(number=number, renderStep=release_step(out, number, repeat),
                       reviewRound=review_round, stage=read(build/"export.json")["stage"],
                       files={p.relative_to(build).as_posix(): digest(p) for p in sorted(build.rglob("*"))
                              if p.is_file()})
        (build / "product.json").write_text(json.dumps(summary, indent=2))
        build.rename(dest)
    copy2(dest / "sprites-card.md", out / "sprites-card.md")
    return dest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("sheet", type=Path)
    p.add_argument("number", type=int)
    p.add_argument("review_round", type=int)
    p.add_argument("--jobs", default="2")
    p.add_argument("--previous", type=Path, help="Previous lossless release for single-scene review")
    p.add_argument("--repeat", action="store_true", help="Re-export the previous render step into a new product")
    repeat = p.add_mutually_exclusive_group()
    repeat.add_argument("--face-repair", action="store_true", help="Apply the approved v6 material overrides")
    repeat.add_argument("--depth-only", action="store_true", help="Repeat a full rate export changing only glow depth")
    p.add_argument("--page-budget", type=int, help="Build and include a separate page preview under this byte limit")
    a = p.parse_args()
    out = a.out.resolve()
    if a.number < 1 or (out / "products" / str(a.number)).exists():
        raise ValueError("Use an unpublished positive product number")
    if a.face_repair and (a.number != 4 or not (out/"single-scene.json").exists()):
        p.error("Use product 4 for the v6 face repair")
    a.repeat = a.repeat or a.depth_only or a.face_repair
    stage, _ = schedule(out, a.number, a.repeat)
    if a.depth_only and (stage != "B" or not (out/"single-scene.json").exists()):
        p.error("Depth repeats require a full-rate single-scene product")
    if (out/"single-scene.json").exists() and not a.previous:
        p.error("Single-scene reviews need --previous")
    def build(name, *args):
        subprocess.run([sys.executable, str(Path(__file__).with_name(name + ".py")), str(out), *args],
                       check=True)

    progressive = read(out / "source.json").get("emit", False)
    if progressive and a.page_budget is None:
        a.page_budget = 44 * 1024**2
    first_only = progressive and release_step(out, a.number, a.repeat) == 1
    if a.face_repair:
        build("repair_export")
    else:
        options = ["--depth-from", str(a.number-1)] if a.depth_only else []
        build("export", stage, "--jobs", a.jobs, *options, *(["--first-only"] if first_only else []))
    build("pack_product", "--jobs", a.jobs)
    with ThreadPoolExecutor(1) as pool:
        if a.page_budget is not None:
            preview = pool.submit(page, out, a.page_budget, int(a.jobs))
        build("review", str(a.sheet), str(a.review_round), *(["--previous", str(a.previous)] if a.previous else []))
        if stage == "B" and (mixed_look(out) or (out/"single-scene.json").exists()):
            checks = ["--depth-only"] if a.depth_only else (["--face-repair"] if a.face_repair else [])
            previous = a.previous if a.number == 1 else out/"products"/str(a.number-1 if checks else 1)
            build("compare_rates", str(previous), str(a.review_round), *checks)
        if a.page_budget is not None:
            preview.result()
    print(snapshot(out, a.number, a.review_round, a.page_budget, a.repeat))


if __name__ == "__main__":
    main()
