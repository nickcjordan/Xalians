"""Pack a sprite frames folder into an atlas profile."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from PIL import Image

from contract import (EMPTY, FORMATS, check_manifest, frames_manifest, geometry, offsets,
                      open_frame, read, require, scaled, stride)


def write(path, data):
    path.write_bytes((json.dumps(data, indent=2, allow_nan=False) + "\n").encode())


def profile_options(source, settings):
    require(isinstance(settings, dict), "expected profile object")
    p = dict(clips="all", fps={}, sheetFormat="webp-lossless", maxSheetPx=4096)
    p.update(settings)
    require(not p.keys() - {"name", "scales", "facings", "sheetFormat", "quality",
                            "maxSheetPx", "clips", "fps"}, "unknown profile setting")
    require(isinstance(p.get("name"), str) and p["name"], "missing profile name")
    if p["clips"] == "all":
        p["clips"] = list(source["clips"])
    for key in ("scales", "clips", "facings"):
        values = p.get(key)
        require(isinstance(values, list) and values, f"missing {key}")
        if key == "scales":
            for scale in values:
                require(type(scale) is int and scale > 0 and source["masterScale"] % scale == 0,
                        "scales must be positive integer divisors of masterScale")
        else:
            require(all(isinstance(s, str) and s in source[key] for s in values), f"unknown {key}")
        require(len(values) == len(set(values)), f"duplicate {key}")
    prefixes = [f"{c}.{f}".casefold() for c in p["clips"] for f in p["facings"]]
    require(len(prefixes) == len(set(prefixes)), "ambiguous page names")
    require(isinstance(p["fps"], dict) and p["fps"].keys() <= source["clips"].keys(), "invalid fps map")
    for name, rate in p["fps"].items():
        stride(source["clips"][name], rate)
    require(p["sheetFormat"] in FORMATS, "unknown sheetFormat")
    require(type(p["maxSheetPx"]) is int and p["maxSheetPx"] >= 5, "invalid maxSheetPx")
    if p["sheetFormat"] == "webp":
        p.setdefault("quality", 90)
        require(type(p["quality"]) is int and 0 <= p["quality"] <= 100, "invalid quality")
    return p


def shelves(images, limit):
    """First fit in decreasing height. Page edges and adjacent rows share no texels."""
    pages = []
    for index in sorted(range(len(images)), key=lambda i: (-images[i].height, -images[i].width)):
        w, h = images[index].size
        require(max(w, h)+4 <= limit, f"{w}x{h} plus padding exceeds maxSheetPx {limit}")
        for page in pages:
            row = next((row for row in page["rows"] if row[2] >= h and row[0]+w+2 <= limit), None)
            if row:
                break
            if page["height"]+h+2 <= limit:
                row = [2, page["height"], h]
                page["rows"].append(row)
                page["height"] += h+2
                break
        else:
            row = [2, 2, h]
            page = dict(rows=[row], height=h+4, width=0, placements=[])
            pages.append(page)
        page["placements"].append((index, row[0], row[1]))
        row[0] += w+2
        page["width"] = max(page["width"], row[0])
    return pages


def pack_view(root, output, name, facing, info, count, step, factor, profile):
    images, by_pixels, frames = [], {}, []
    for i in range(count):
        path = root / name / facing / f"{i:04}.png"
        src = open_frame(path, info["canvas"])
        if i % step:
            continue
        cell = scaled(src, factor)
        bounds = cell.getbbox(alpha_only=True)
        if not bounds:
            frames.append(None)
            continue
        tile = cell.crop(bounds)
        key = tile.size, sha256(tile.tobytes()).digest()
        if key not in by_pixels:
            by_pixels[key] = len(images)
            images.append(tile)
        frames.append((by_pixels[key], *bounds[:2]))

    locations = {}
    pages = []
    fmt = profile["sheetFormat"]
    for j, layout in enumerate(shelves(images, profile["maxSheetPx"])):
        sheet = Image.new("RGBA", (layout["width"], layout["height"]))
        for index, x, y in layout["placements"]:
            sheet.paste(images[index], (x, y))
            locations[index] = [j, x, y, *images[index].size]
        path = output / f"{name}.{facing}.{j}.{'png' if fmt == 'png' else 'webp'}"
        if fmt == "png":
            sheet.save(path)
        else:
            sheet.save(path, lossless=fmt == "webp-lossless", quality=profile.get("quality", 75),
                       alpha_quality=100, method=4, exact=True)
        blob = path.read_bytes()
        pages.append(dict(file=path.name, size=list(sheet.size), bytes=len(blob),
                          sha256=sha256(blob).hexdigest()))
    rectangles = [EMPTY.copy() if f is None else locations[f[0]] + list(f[1:]) for f in frames]
    return pages, rectangles


def stats(manifest):
    pixels = sum(w*h for w, h in (p["size"] for p in manifest["pages"]))
    rectangles = [tuple(frame[:5]) for clip in manifest["clips"].values()
                  for view in clip["facings"].values() for frame in view["frames"] if frame[0] >= 0]
    unique = set(rectangles)
    area = sum(w*h for _, _, _, w, h in unique)
    return (len(manifest["pages"]), pixels / 1e6, sum(p["bytes"] for p in manifest["pages"]),
            len(rectangles)-len(unique), area / max(1, pixels))


def build_scale(pool, root, output, source, p, scale):
    factor = source["masterScale"] // scale
    views = {f: geometry(source["facings"][f], factor) for f in p["facings"]}
    manifest = {k: source[k] for k in ("species", "assetVersion", "look", "finish", "sockets")}
    manifest.update(format="xalians-frame-atlas-v2", profile=p["name"], scale=scale,
                    pixelsPerMeter=source["pixelsPerMeter"]/factor, facings=views, pages=[], clips={})
    output.mkdir()
    pending = {}
    for name in p["clips"]:
        clip = source["clips"][name]
        rate = p["fps"].get(name, clip["fps"])
        step = stride(clip, rate)
        count = clip["frameCount"]
        manifest["clips"][name] = dict(loop=clip["loop"], fps=rate, frameCount=ceil(count/step),
                                       durationMs=clip["durationMs"], markers=clip["events"],
                                       travel=clip.get("travel"), facings={})
        for facing in views:
            info = source["facings"][facing]
            tracks = offsets(clip["sockets"][facing], info["origin"], factor, step)
            task = pool.submit(pack_view, root, output, name, facing, info, count, step, factor, p)
            pending[name, facing] = task, tracks

    # Assign global indices in profile order regardless of worker completion order.
    for name, clip in manifest["clips"].items():
        for facing in views:
            task, tracks = pending[name, facing]
            pages, frames = task.result()
            for frame in frames:
                if frame[0] >= 0:
                    frame[0] += len(manifest["pages"])
            manifest["pages"].extend(pages)
            clip["facings"][facing] = dict(frames=frames, sockets=tracks)
        print(f"{scale}x {name}: {clip['frameCount']} frames x {len(views)} facings", flush=True)
    check_manifest(manifest)
    write(output / "atlas.json", manifest)
    return stats(manifest)


def pack(root, output, settings, jobs=None):
    start = perf_counter()
    source = frames_manifest(root)
    p = profile_options(source, settings)
    require(not output.exists() or (output.is_dir() and not any(output.iterdir())),
            "destination must be new or empty")
    output.parent.mkdir(exist_ok=True, parents=True)
    profile = {k: p[k] for k in ("name", "scales", "facings", "sheetFormat", "maxSheetPx")}
    if p["sheetFormat"] == "webp":
        profile["quality"] = p["quality"]
    profile.update(format="xalians-sprite-profile-v1", species=source["species"],
                   assetVersion=source["assetVersion"], totalBytes={})
    rows = []
    with TemporaryDirectory(dir=output.parent) as tmp:
        with ProcessPoolExecutor(jobs) as pool:
            for scale in p["scales"]:
                before = perf_counter()
                result = build_scale(pool, root, Path(tmp)/f"{scale}x", source, p, scale)
                profile["totalBytes"][str(scale)] = result[2]
                rows.append((scale, *result, perf_counter()-before))
        write(Path(tmp)/"profile.json", profile)
        if output.exists():
            output.rmdir()
        Path(tmp).rename(output)
    print("scale pages     MP      bytes shared   fill  seconds")
    for s, pages, mp, size, shared, fill, seconds in rows:
        print(f"{s:4}x {pages:5} {mp:6.2f} {size:10} {shared:6} {fill:6.1%} {seconds:8.2f}")
    print(f"Total {perf_counter()-start:.2f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path)
    parser.add_argument("atlas", type=Path)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--jobs", type=int)
    args = parser.parse_args()
    try:
        pack(args.frames, args.atlas, read(args.profile), args.jobs)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Pack failed: {exc}\n")
