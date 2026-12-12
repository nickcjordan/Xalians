"""Check a sprite profile, optionally rebuilding every cell from its source render."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from io import BytesIO
import math
import os
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image

from contract import (EMPTY, FORMATS, REQUIRED, check_manifest, frames_manifest, geometry,
                      offsets, open_frame, read, require, scaled, stride)
from pack import stats


def profile_at(folder):
    p = read(folder / "profile.json")
    require(isinstance(p, dict) and p.get("format") == "xalians-sprite-profile-v1", "bad profile")
    for key in ("name", "species", "assetVersion"):
        require(isinstance(p.get(key), str) and p[key], f"profile: missing {key}")
    for key, kind in (("scales", int), ("facings", str)):
        values = p.get(key)
        require(isinstance(values, list) and values and all(type(v) is kind and v for v in values)
                and len(values) == len(set(values)), f"profile: invalid {key}")
    require(min(p["scales"]) > 0, "invalid scale")
    require(p.get("sheetFormat") in FORMATS, "invalid sheetFormat")
    if p["sheetFormat"] == "webp":
        require(type(p.get("quality")) is int and 0 <= p["quality"] <= 100, "invalid quality")
    p.setdefault("maxSheetPx", 4096)
    require(type(p["maxSheetPx"]) is int and p["maxSheetPx"] >= 5, "invalid maxSheetPx")
    totals = p.get("totalBytes")
    require(isinstance(totals, dict) and set(totals) == set(map(str, p["scales"]))
            and all(type(n) is int and n >= 0 for n in totals.values()), "invalid totalBytes")
    return p


def layout(manifest, profile):
    pages = manifest["pages"]
    owners, rectangles = {}, {}
    ext = "png" if profile["sheetFormat"] == "png" else "webp"
    require(len(set(p["file"] for p in pages)) == len(pages), "duplicate file")
    for name, clip in manifest["clips"].items():
        for facing, view in clip["facings"].items():
            cw, ch = manifest["facings"][facing]["cell"]
            for frame in view["frames"]:
                if frame == EMPTY:
                    continue
                index, x, y, w, h, dx, dy = frame
                where = f"{name}/{facing} {frame}"
                require(0 <= index < len(pages), f"{where}: invalid page")
                page = pages[index]
                pw, ph = page["size"]
                require(max(pw, ph) <= profile["maxSheetPx"], f"{where}: over maxSheetPx")
                require(min(w, h) > 0 and min(x, y, pw-x-w, ph-y-h) >= 2, f"{where}: page bounds")
                require(min(dx, dy, cw-dx-w, ch-dy-h) >= 0, f"{where}: cell bounds")
                require(owners.setdefault(index, (name, facing)) == (name, facing),
                        f"{where}: page shared across views")
                rects = rectangles.setdefault(index, set())
                rect = (x, y, x+w, y+h)
                if rect not in rects:
                    for left, top, right, bottom in rects:
                        require(max(left-x-w, top-y-h, x-right, y-bottom) >= 2, f"{where}: gap < 2 px")
                    rects.add(rect)
    require(len(owners) == len(pages), "unreferenced page")
    groups = {}
    for i, page in enumerate(pages):
        name, facing = owners[i]
        group = groups.setdefault((name, facing), {})
        require(page["file"] == f"{name}.{facing}.{len(group)}.{ext}", "incorrect page name")
        group[i] = page, rectangles[i]
    return groups


def decode(path, page, rects, fmt):
    raw = path.read_bytes()
    require(len(raw) == page["bytes"], f"{path}: wrong bytes")
    require(sha256(raw).hexdigest() == page["sha256"], f"{path}: wrong sha256")
    with Image.open(BytesIO(raw)) as im:
        require(list(im.size) == page["size"] and not im.is_animated, f"{path}: wrong size or animation")
        require(im.format == ("PNG" if fmt == "png" else "WEBP"), f"{path}: wrong format")
        if im.format == "WEBP":
            offset, chunks = 12, []
            while offset+8 <= len(raw):
                chunks.append(raw[offset:offset+4])
                size = int.from_bytes(raw[offset+4:offset+8], "little")
                offset += 8 + size + size % 2
            require((b"VP8L" if fmt == "webp-lossless" else b"VP8 ") in chunks,
                    f"{path}: wrong WebP mode")
        sheet = im.convert("RGBA")
    padding = sheet.getchannel("A")
    for rect in rects:
        tile = padding.crop(rect)
        require(tile.getbbox() == (0, 0, *tile.size), f"{path}: loose trim {rect}")
        padding.paste(0, rect)
    require(padding.getbbox() is None, f"{path}: nontransparent padding")
    return sheet


def compare_view(folder, group, fmt, cell, frames, source):
    sheets = {i: decode(folder/page["file"], page, rects, fmt)
              for i, (page, rects) in group.items()}
    error, samples, worst = 0, 0, 0
    if source:
        path, canvas, factor, step = source
        for i, (index, x, y, w, h, dx, dy) in enumerate(frames):
            filename = path / f"{i*step:04}.png"
            target = scaled(open_frame(filename, canvas), factor)
            rebuilt = Image.new("RGBA", tuple(cell))
            if index != -1:
                rebuilt.paste(sheets[index].crop((x, y, x+w, y+h)), (dx, dy))
            if fmt != "webp":
                require(rebuilt.tobytes() == target.tobytes(), f"{filename}: lossless pixel mismatch")
            else:
                a, b = np.asarray(target), np.asarray(rebuilt)
                worst = max(worst, int(np.abs(a[:, :, 3].astype(np.int16) - b[:, :, 3]).max()))
                mask = a[:, :, 3] == 255
                diff = a[mask, :3].astype(np.int32) - b[mask, :3]
                error += int((diff*diff).sum(dtype=np.int64))
                samples += diff.size
    return error, samples, worst


def source_view(source, root, m, name, facing):
    original = source["clips"].get(name)
    require(original and facing in source["facings"], f"unknown source {name}/{facing}")
    info = source["facings"][facing]
    factor, remainder = divmod(source["masterScale"], m["scale"])
    require(not remainder and source["pixelsPerMeter"]/factor == m["pixelsPerMeter"], "source scale mismatch")
    require(geometry(info, factor) == m["facings"][facing], f"{facing}: geometry mismatch")
    clip = m["clips"][name]
    step = stride(original, clip["fps"])
    require(clip["frameCount"] == math.ceil(original["frameCount"]/step)
            and clip["markers"] == original["events"] and clip["travel"] == original.get("travel")
            and all(clip[k] == original[k] for k in ("loop", "durationMs")), f"{name}: timing mismatch")
    expected = offsets(original["sockets"][facing], info["origin"], factor, step)
    require(expected == clip["facings"][facing]["sockets"], f"{name}/{facing}: socket mismatch")
    return root/name/facing, info["canvas"], factor, step


def validate(root, frames=None, allow_missing=False, jobs=None):
    start = perf_counter()
    profile = profile_at(root)
    source = frames_manifest(frames) if frames else None
    fmt = profile["sheetFormat"]
    print("scale pages     MP      bytes shared   fill    PSNR  alpha  seconds")
    failures = []
    baseline = None
    # Decode and compare can hold several full sheets per worker.
    with ProcessPoolExecutor(jobs or min(os.process_cpu_count() or 1, 8)) as pool:
        for scale in profile["scales"]:
            before = perf_counter()
            folder = root / f"{scale}x"
            try:
                m = read(folder / "atlas.json")
                check_manifest(m)
                require(m["scale"] == scale and m["profile"] == profile["name"]
                        and profile["facings"] == list(m["facings"])
                        and all(m[k] == profile[k] for k in ("species", "assetVersion")), "profile mismatch")
                if source:
                    require(all(m[k] == source[k] for k in ("species", "assetVersion", "look", "finish", "sockets")),
                            "source metadata mismatch")
                common = [m["look"], m["finish"], m["sockets"], m["pixelsPerMeter"]/scale,
                          {n: {k: v for k, v in c.items() if k != "facings"} for n, c in m["clips"].items()}]
                if baseline is None:
                    baseline = common
                require(common == baseline, "scales disagree on clips or metadata")
                if not allow_missing:
                    missing = REQUIRED - m["clips"].keys()
                    require(not missing, f"missing required clips {sorted(missing)}")
                groups = layout(m, profile)
                pages, mp, size, shared, fill = stats(m)
                require(size == profile["totalBytes"][str(scale)], "totalBytes mismatch")
                pending = []
                for name, clip in m["clips"].items():
                    for facing, view in clip["facings"].items():
                        ref = source_view(source, frames, m, name, facing) if source else None
                        pending.append(pool.submit(compare_view, folder, groups.get((name, facing), {}),
                                                   fmt, m["facings"][facing]["cell"], view["frames"], ref))
                results = [task.result() for task in pending]
                error, samples, _ = map(sum, zip(*results))
                worst = max(row[2] for row in results)
                psnr = 10*math.log10(255**2*samples/error) if error else math.inf
                score = f"{psnr:.2f}" if fmt == "webp" else "exact"
                print(f"{scale:4}x {pages:5} {mp:6.2f} {size:10} {shared:6} {fill:6.1%} "
                      f"{score if source else '-':>7} {worst if source else '-':>6} {perf_counter()-before:8.2f}")
                require(worst == 0 and psnr >= 38, f"PSNR {psnr:.2f} dB, worst alpha difference {worst}")
            except (ValueError, OSError, Image.DecompressionBombError) as exc:
                failures.append(f"{scale}x: {exc}")
    print(f"Total {perf_counter()-start:.2f} s")
    if failures:
        raise ValueError("\n".join(failures))
    print("PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("atlas", type=Path)
    parser.add_argument("--frames", type=Path)
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument("--jobs", type=int)
    args = parser.parse_args()
    try:
        validate(args.atlas, args.frames, args.allow_missing, args.jobs)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"FAIL\n{exc}\n")
