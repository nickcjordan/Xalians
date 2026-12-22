"""Export a fixed-rate view of immutable 24 fps cache layers to the v1 frame contract."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from scipy.ndimage import label

from halo import check_horn, composite, validate
from depth import apply_depth, depth_mask
from spill import maps, paint
from sparkle import limit, eye_regions
from transfer import gate
from sources import roots, audit_files, check_replacement, routes, check_additions
from job import mixed_look, read, save, signatures, sample_records
from plan import FACINGS, SOCKETS, layer_path, layer_samples, samples, project, seed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "atlas"))
from contract import LINEAR, scaled, frames_manifest


def average(images, weights=None):
    """Coverage-weighted linear sRGB mean with straight-alpha output."""
    total = None
    count = 0
    items = ((im, 1) for im in images) if weights is None else zip(images, weights, strict=True)
    for image, weight in items:
        if type(weight) is not int or weight < 1:
            raise ValueError("Expected positive sample weights")
        if image.mode != "RGBA":
            raise ValueError("Expected RGBA")
        values = np.asarray(image)
        if total is None:
            total = np.zeros(values.shape, dtype=np.float32)
        if values.shape != total.shape:
            raise ValueError("Different layer sizes")
        alpha = values[:, :, 3].astype(np.float32) * weight
        total[:, :, 3] += alpha
        for channel in range(3):
            total[:, :, channel] += LINEAR[values[:, :, channel]] * alpha
        count += weight
    if not count:
        raise ValueError("No layers")
    output = np.zeros(total.shape, dtype=np.uint8)
    alpha = total[:, :, 3]
    output[:, :, 3] = np.floor(alpha / count + 0.5)
    for channel in range(3):
        linear = total[:, :, channel] / np.maximum(1, alpha)
        srgb = np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1/2.4) - 0.055)
        output[:, :, channel] = np.rint(srgb * 255)
    output[output[:, :, 3] == 0] = 0
    return Image.fromarray(output)


def islands(image):
    labels, count = label(np.asarray(image.getchannel("A")) > 0, structure=np.ones((3, 3)))
    if count == 0:
        raise ValueError("Empty silhouette")
    sizes = np.bincount(labels.ravel())
    main = np.argmax(sizes[1:]) + 1
    sizes[0] = sizes[main] = 0
    return (labels != main) & (labels != 0), int(count - 1), int(sizes.max())


def clean(image, scale):
    """Remove only small detached specks. Audit the exact output grids the packer will use."""
    stats = []
    for factor in dict.fromkeys((1, scale // 2, scale)):
        mask, count, largest = islands(scaled(image, factor) if factor > 1 else image)
        stats.append(dict(factor=factor, islands=count, largest=largest, pixels=int(mask.sum())))
        if largest > 32:
            raise ValueError(f"Inspect detached shape of {largest} pixels at factor {factor}")
        if count:
            mask = mask.repeat(factor, axis=0).repeat(factor, axis=1)
            image.paste((0, 0, 0, 0), (0, 0, *image.size), Image.fromarray(mask))
    left, top, right, bottom = image.getbbox()
    if min(left, top, image.width - right, image.height - bottom) < 1:
        raise ValueError("Canvas clips a sprite")
    return image, stats


def passes(cache, name, indices, common, first_only=False, split=False, route=None):
    sets = []
    for view in FACINGS:
        for index in indices:
            origin, actual = route[index] if route else (cache.parent, index)
            directory = layer_path(origin/'cache' if route else cache, name, view, actual, 1).parent
            ids = {int(p.stem) for p in directory.glob("*.png") if p.stem.isdecimal()}
            if split and index % 2:
                # The first odd layer supplies all nine samples in one render.
                ids = {i+1 for i in ids} | ({1} if 1 in ids else set())
            sets.append(ids)
    shared = set.intersection(*sets)
    if first_only and 1 in shared:
        return 1
    if not common and any(ids != shared for ids in sets):
        raise ValueError(f"{name} has unequal passes. Finish the job or use --common.")
    n = 0
    while n + 1 in shared:
        n += 1
    if not n or (not common and n != len(shared)):
        raise ValueError(f"{name} lacks complete contiguous passes")
    return n


def metadata(row, stage, indices, measure):
    duration = row["durationMs"]
    if stage == "R" and row["name"] == "idle":
        duration = len(indices) * 1000 // 12
    travel = None
    if row.get("travelMeters"):
        travel = dict(distanceM=row["travelMeters"], fromMs=0, toMs=duration)
    tracks = {}
    frames = measure["frames"][row["name"]]
    for view, info in measure["facings"].items():
        tracks[view] = {s: [project(frames[i]["sockets"][s], info, measure["scale"])
                            for i in indices] for s in SOCKETS}
    fps = 24 if stage == "B" and row["name"] not in ("idle", "held") else 12
    return dict(loop=row["loop"], durationMs=duration, frameCount=len(indices), fps=fps,
                events=[e for e in row["events"] if e["timeMs"] < duration], travel=travel, sockets=tracks)


def combine(cache, name, view, index, count, size, weights=None):
    def layers():
        for layer in range(1, count + 1):
            with Image.open(layer_path(cache, name, view, index, layer)) as im:
                if im.size != tuple(size):
                    raise ValueError(f"Unexpected canvas {name} {view} {index}")
                im.load()
                yield im
    return average(layers(), weights)


def finish(frame, measure, name, view, i, cache, weights, halo):
    """Share cleanup and effects between motion checks and the packer export."""
    scale = measure["scale"]
    if (halo or {}).get("denoise") == "Stable":
        from stable_cache import SETTINGS, cached
        if weights != [9] or read(cache.parent/"denoise.json") != SETTINGS:
            raise ValueError("Stable needs a matching nine-sample CPU cache")
        path = layer_path(cache,name,view,i,1)
        with Image.open(cached(cache.parent, path)) as im:
            if im.getchannel("A").tobytes() != frame.getchannel("A").tobytes():
                raise ValueError("Stable coverage mismatch")
            frame = im.convert("RGBA")
    legacy = ()
    if (halo or {}).get("sparkleClamp"):
        record = measure["frames"][name][i]
        legacy = eye_regions(record, measure["facings"][view], scale, halo["sparkleClamp"])
    args = measure, name, view, i, cache, weights, halo
    if not measure.get("eyeMask"):
        return effects(frame, *args, legacy)
    from emission import read_eye
    if weights != [9]:
        raise ValueError("Eye coverage requires one nine-sample layer")
    visible = read_eye(layer_path(cache, name, view, i, 1), frame.size)
    result, stats, proof = effects(frame.copy(), *args, visible)
    if visible.any():
        # Preserve the original eye values even at the edge of the old socket
        # disks. Local tone and spill filters depend on neighboring pixels.
        original, _, _ = effects(frame, *args, legacy)
        preserve_eyes(result, original, visible, scale)
    return result, stats, proof


def preserve_eyes(result, original, visible, scale):
    """Keep every BOX sample contributing to a visible 1x or 2x eye pixel."""
    if result.size != original.size or visible.shape != (result.height, result.width):
        raise ValueError("Misaligned eye matte")
    mask = visible.reshape(result.height//scale, scale, result.width//scale, scale).any(axis=(1, 3))
    result.paste(original, (0, 0), Image.fromarray(mask).resize(result.size, Image.Resampling.NEAREST))


def effects(frame, measure, name, view, i, cache, weights, halo, protected):
    scale = measure["scale"]
    if (halo or {}).get("restDepth"):
        from rest import shade_map, apply_rest
        record = measure["frames"][name][i]
        fields = shade_map(frame, layer_path(cache,name,view,i,1), scale, record["controls"]["fur_glow"], protected)
        frame = apply_rest(frame, fields, **halo["restDepth"])
        del fields
    light = (halo or {}).get("coatLight")
    coverage = None
    if light and measure["frames"][name][i]["controls"]["fur_glow"] > 1:
        coverage = frame.getchannel("A")
    frame, stats = clean(frame, scale)
    proof = None
    if halo:
        record = measure["frames"][name][i]
        if "sparkleClamp" in halo:
            cfg = halo["sparkleClamp"]
            frame = limit(frame, LINEAR, cfg, protected=protected)
        paths = [layer_path(cache, name, view, i, k) for k in range(1, len(weights)+1)]
        frame, proof = composite(frame, paths, record["controls"], scale, halo, LINEAR, weights, protected)
        check_horn(name, record["controls"], halo, proof)
        if proof:
            frame, proof["cleanup"] = clean(frame, scale)
            depth = halo.get("glowDepth", {})
            level = record["controls"]["fur_glow"]
            if level > 1 and depth.get("strength", 0):
                mask = depth_mask(frame, paths, weights, scale, level, protected)
                frame = apply_depth(frame, mask, depth["strength"], LINEAR, depth.get("amber", 0))
            if coverage is not None:
                masks = maps(frame, coverage, paths, weights, scale, level, protected)
                frame = paint(frame, masks, **light)
    return frame, stats, proof


def publish(directory, destination, marker):
    if destination.exists():
        if not (destination / marker).is_file() or destination.is_symlink() or destination.is_junction():
            raise ValueError(f"Unrecognized output {destination}")
        previous = directory.parent / "previous"
        destination.rename(previous)
        try:
            directory.rename(destination)
        except BaseException:
            previous.rename(destination)
            raise
    else:
        directory.rename(destination)


def check_depth_inputs(previous, halo, identity, working=None):
    """Allow only a change in depth strength, which applies above unit fur glow."""
    old = previous["halo"]
    expected = dict(old, glowDepth=dict(old["glowDepth"], strength=halo["glowDepth"]["strength"]))
    if halo != expected or previous["stage"] != "B" or "singleLook" not in previous:
        raise ValueError("Expected a depth-only change to a full single-scene product")
    if {**previous["finishInputs"], "halo.json": identity["halo.json"]} != identity:
        raise ValueError("Depth repeat inputs changed")
    # A pack failure can leave the new depth export in place. On a retry,
    # regenerate its glowing cells and recheck every held cell against the atlas.
    if working is not None and working not in (previous, dict(previous, halo=halo, finishInputs=identity)):
        raise ValueError("Working export differs from both the original and requested depth export")


def verify_lids(out, measure, routes):
    """Check every unique master against the camera's own nine-sample matte."""
    from emission import read_eye
    from journal import records
    from plan import lid_state
    from repair_views import overrides

    draws = {(r["clip"], r["facing"], r["index"]): r for r in records(out/"cache/times.jsonl")}
    groups = {"closed": [], "lining": [], "normal": []}
    for name, table in routes.items():
        for view in FACINGS:
            for root, i in dict.fromkeys(table.values()):
                path = layer_path(root/"cache", name, view, i, 1)
                count = int(read_eye(path, measure["facings"][view]["canvas"]).sum())
                state = lid_state(count, name, view, measure["frames"][name][i]["controls"])
                row = draws[name, view, i]
                if (row["faceMode"], row["eyePixels"]) != (state, count):
                    raise ValueError(f"Inconsistent eye matte for {name} {view} F{i+1}")
                groups[state].append((name, view, i))
    return {key+"Masters": overrides(groups[key]) for key in ("closed", "lining")}


def export(out, stage, common=False, workers=2, first_only=False, depth_from=None):
    source, measure = read(out / "source.json"), read(out / "measure.json")
    scale = measure["scale"]
    cache = out / "cache"
    settings = read(cache / "settings.json")
    split = settings.get("splitSamples", False)
    if split and stage == "B" and (common or first_only):
        raise ValueError("Pass B requires all nine samples at both rates")
    if settings != signatures(out, settings["bounces"], settings["samples"], split):
        raise ValueError("Cache mismatch")
    manifest = dict(format="xalians-sprite-frames-v1", species="hypnopet", assetVersion="v1",
                    look=Path(source["look"]).parent.name, finish="studio", masterScale=scale,
                    pixelsPerMeter=400 * scale, facings=measure["facings"], sockets=list(SOCKETS), clips={})
    halo = validate(read(out / "halo.json")) if source.get("emit") else None
    single = (out/"single-scene.json").exists()
    if single:
        from single_scene import verify_plan
        plan = verify_plan(out, source, measure)
        if (plan["rehearsal"] or settings["samples"] != 9 or split or common
                or stage not in ("A", "B") or (halo or {}).get("denoise") != "Stable"):
            raise ValueError("Expected the full single-scene production export")
    if (mixed_look(out) or (out/"denoise.json").exists()) and (halo or {}).get("denoise") != "Stable":
        raise ValueError("Expected Stable production settings")
    if mixed_look(out) and halo != read(Path(__file__).with_name("run-c.json")):
        raise ValueError("Run C requires the approved Stable and Full settings")
    if (halo or {}).get("denoise"):
        gate(out, source, measure)
    paths = roots(out, source["rows"])
    measures = {out:measure}
    overrides = {}
    for name, folder in paths.items():
        if folder != out:
            if split or settings["samples"] != 9 or settings["bounces"]:
                raise ValueError("Replacement needs a single nine-sample parent")
            measures[folder], overrides[name] = check_replacement(out, folder, source, measure)
    by_frame = routes(out, source["rows"], stage, paths, measure)
    lids = verify_lids(out, measure, by_frame) if single and "matteReference" in plan and stage == "B" else {}
    inputs = dict(paths)
    if by_frame and not single:
        extra, extra_measure = check_additions(out)
        measures[extra] = extra_measure
        inputs["additional"] = extra
    identity = audit_files(out, inputs, (halo or {}).get("denoise") == "Stable")
    previous = None
    if depth_from is not None:
        if not single or stage != "B" or first_only:
            raise ValueError("Depth reuse requires the full single-scene timeline")
        previous = read(out/"products"/str(depth_from)/"export.json")
        check_depth_inputs(previous, halo, identity, read(out/"export.json"))
    selected, tasks = {}, []
    require_receipt = split or (settings["samples"] == 9 and source.get("emit"))
    receipts = {p:sample_records(p/"cache") for p in measures} if require_receipt else {}
    with TemporaryDirectory(dir=out) as temp:
        folder = Path(temp) / "frames"
        for row in source["rows"]:
            name = row["name"]
            if name not in paths:
                continue
            cache = paths[name]/"cache"
            indices = samples(row, stage)
            if not indices:
                continue
            selected[name] = passes(cache, name, indices, common, first_only, split, by_frame.get(name))
            if split and stage == "B" and selected[name] < 2:
                raise ValueError(f"Cannot mix odd frames with a 3-sample clip {name}")
            manifest["clips"][name] = metadata(row, stage, indices, measures[paths[name]])
            for view in FACINGS:
                (folder / name / view).mkdir(parents=True)
                tasks.extend((name, view, i, j) for j, i in enumerate(indices))

        if previous and (manifest != read(out/"frames/frames.json") or selected != previous["passes"]):
            raise ValueError("Cannot reuse frames with a different timeline")

        def write_one(task):
            name, view, i, j = task
            requested = i
            target = folder / name / view / f"{j:04}.png"
            key = f"{name}/{view}/{requested}"
            if previous and measure["frames"][name][requested]["controls"]["fur_glow"] <= 1:
                target.hardlink_to(out/"frames"/target.relative_to(folder))
                return key, (previous["cleanup"][key], previous["bloom"].get(key))
            folder_root, i = by_frame[name][i] if by_frame else (paths[name], i)
            cache = folder_root/"cache"
            size = measures[folder_root]["facings"][view]["canvas"]
            weights = layer_samples(settings, i, selected[name])
            if require_receipt:
                for layer, spp in enumerate(weights, 1):
                    if receipts[folder_root].get((name, view, i, layer)) != (spp, seed(layer)):
                        raise ValueError(f"Unexpected sample count or seed at {name}/{view}/{i} layer {layer}")
            frame = combine(cache, name, view, i, len(weights), size, weights if split else None)
            frame, stats, proof = finish(frame, measures[folder_root], name, view, i, cache, weights, halo)
            frame.save(target, compress_level=2)
            return key, (stats, proof)

        with ThreadPoolExecutor(workers) as pool:
            results = dict(pool.map(write_one, tasks))
        save(folder / "frames.json", manifest)
        frames_manifest(folder)
        publish(folder, out / "frames", "frames.json")
    report = dict(stage=stage, passes=selected, cleanup={k: v[0] for k, v in results.items()}, **lids)
    if single:
        report["singleLook"] = manifest["look"]
    if overrides:
        report["lookByClip"] = overrides
    if by_frame:
        report["frameSources"] = {
            name: [[folder.relative_to(out).as_posix(), i] for folder, i in mapping.values()]
            for name, mapping in by_frame.items()}
    if identity:
        report["finishInputs"] = identity
    if require_receipt:
        report["samplesPerPixel"] = {k: sum(layer_samples(settings, 0, n)) for k, n in selected.items()}
    if halo:
        active = {k: v[1] for k, v in results.items() if v[1]}
        report.update(halo=halo, bloom=active)
        print("Halo active", len(active), "windowed", [k for k, v in active.items() if v["faded"]])
    save(out / "export.json", report)
    print(len(tasks), "frames", selected)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("stage", choices=["R", "A", "B"])
    p.add_argument("--first-only", action="store_true", help="Use layer one even on previously sampled poses")
    p.add_argument("--common", action="store_true")
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--depth-from", type=int, help="Reuse unaffected cells from this full-rate export")
    a = p.parse_args()
    export(a.out.resolve(), a.stage, a.common, a.jobs, a.first_only, a.depth_from)
