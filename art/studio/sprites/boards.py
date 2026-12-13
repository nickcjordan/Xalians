"""Full-resolution motion contacts, references and common board typography."""
import argparse
import hashlib
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from export import combine, finish, scaled
from job import read
from transfer import digest
from plan import FACINGS, layer_path, layer_samples

DARK, GRAY, LIGHT = "#192333", "#86888b", "#f5f3ee"
PAGE_DARK, PAGE_GRAY, PAGE_LIGHT = (20, 18, 14), (128, 128, 128), (238, 236, 230)
INK, PAPER, GOLD, MUTED = "#101824", "#faf8f4", "#ffcc70", "#afc0d1"


@lru_cache(maxsize=32)
def font(size, bold):
    try:
        return ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def text(board, x, y, content, size=17, color=PAPER, bold=False, anchor="lt"):
    ImageDraw.Draw(board).text((x, y), content, font=font(size, bold), fill=color, anchor=anchor)


def jpg(board, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    board.save(path, quality=96, subsampling=0)


def on(image, bg=DARK):
    result = Image.new("RGB", image.size, bg)
    result.paste(image, (0, 0), image)
    return result


def extent(images, pad):
    boxes = [image.getbbox() for image in images]
    return (min(b[0] for b in boxes) - pad, min(b[1] for b in boxes) - pad,
            max(b[2] for b in boxes) + pad, max(b[3] for b in boxes) + pad)


def contact(out, number, name, measure, passes, folder=None):
    indices = measure["poses"][name]
    cache = (folder or out) / "cache"
    settings = read(cache / "settings.json")
    spp = sum(layer_samples(settings, 0, passes))
    halo = read(out / "halo.json") if (out/"halo.json").exists() else None
    masters = {}
    for view in FACINGS:
        for index in indices:
            size = measure["facings"][view]["canvas"]
            weights = layer_samples(settings, index, passes)
            if sum(weights) != spp:
                raise ValueError("Use --pass-a for the first 3-sample layer")
            frame = combine(cache, name, view, index, len(weights), size, weights)
            masters[view, index] = finish(frame, measure, name, view, index, cache, weights, halo)[0]
    dest = out / "review" / f"motion-{number}"
    for scale in (1, 2):
        frames = {key: scaled(im, measure["scale"] // scale) for key, im in masters.items()}
        crops = {v: extent([frames[v, j] for j in indices], 8 * scale) for v in FACINGS}
        w = max(c[2] - c[0] for c in crops.values())
        h = max(c[3] - c[1] for c in crops.values())
        for theme, bg in [("dark", DARK), ("light", LIGHT)]:
            board = Image.new("RGB", ((w+4)*len(indices)+28, 2*(h+48)+78), INK)
            text(board, 16, 18, f"HYPNOPET   /   {name}", 23, bold=True)
            text(board, board.width-16, 21, f"S{number}    /    {scale}x    /    {theme}    /    {spp} spp",
                 16, GOLD, True, "rt")
            for row, view in enumerate(FACINGS):
                for col, index in enumerate(indices):
                    x, y = 16 + col*(w+4), 61 + row*(h+48)
                    frame = frames[view, index].crop(crops[view])
                    tile = Image.new("RGB", (w, h), bg)
                    tile.paste(on(frame, bg), ((w-frame.width)//2, h-frame.height))
                    board.paste(tile, (x, y))
                    y += h + 10
                    floor = measure["frames"][name][index]["floorMm"]
                    text(board, x+3, y, f"{view.replace('_', ' ')}   F{index+1}   {index/24:.3f}s", 15, MUTED)
                    coat = min(v for k, v in floor.items() if k != "body")
                    if min(coat, floor["body"]) < 0:
                        text(board, x+3, y+18, f"Skin {floor['body']:+.2f}   Coat {coat:+.2f} mm", 13, GOLD, True)
            jpg(board, dest / f"{name}-{scale}x-{theme}.jpg")


def nearest_poses(indices, count):
    """Use only Pass A cache hits, keeping the nearest distinct sampled poses."""
    candidates = set(range(0, count, 2))
    result = set(indices) & candidates
    for i in sorted(set(indices) - result):
        if candidates == result:
            break
        result.add(min(candidates - result, key=lambda j: (abs(i-j), j)))
    return sorted(result)


def motion(out, number, passes, available, pass_a=False):
    measure = read(out / "measure.json")
    if pass_a:
        for name, frames in measure["frames"].items():
            measure["poses"][name] = nearest_poses(measure["poses"][name], len(frames))
    settings = read(out / "cache/settings.json")
    from sources import roots
    folders = roots(out, [{"name":k} for k in measure["poses"]])
    stable = (out/"halo.json").exists() and read(out/"halo.json").get("denoise") == "Stable"
    for name, ids in measure["poses"].items():
        if name not in folders:
            continue
        folder = folders[name]
        if folder != out:
            measure["frames"][name] = read(folder/"measure.json")["frames"][name]
        dest = out / "review" / f"motion-{number}"
        stamp = dest / f"{name}.stamp"
        inputs = [layer_path(folder / "cache", name, view, i, layer)
                  for i in ids for view in FACINGS for layer, _ in enumerate(layer_samples(settings, i, passes), 1)]
        if stable:
            inputs += [folder/"stable"/p.relative_to(folder/"cache") for p in inputs]
            inputs += [p.with_suffix(".json") for p in inputs if "stable" in p.parts]
            inputs += [folder/"denoise.json",folder/"denoise-library.json",folder/"halo.json"]
        if (out/"halo.json").exists():
            inputs += [p.with_suffix(".emit.npz") for p in inputs if p.suffix == ".png" and "cache" in p.parts]
        if available and not all(path.is_file() for path in inputs):
            continue
        signature = hashlib.sha256(json.dumps([ids, passes, measure["facings"],
            [measure["frames"][name][i] for i in ids],
            [digest(Path(__file__).with_name(f+".py")) for f in
             ("export","halo","depth","sparkle","spill","rest","denoise","emission","plan")],
            read(out/"halo.json") if (out/"halo.json").exists() else None,
            [digest(p) for p in inputs + [Path(__file__), folder / "cache/settings.json"]]
        ]).encode()).hexdigest()
        if (available and stamp.exists() and stamp.read_text() == signature and
                all((dest / f"{name}-{s}x-{t}.jpg").is_file() for s in (1, 2) for t in ("dark", "light"))):
            continue
        contact(out, number, name, measure, passes, folder)
        stamp.write_text(signature)
        print("Motion", name, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("number", type=int)
    p.add_argument("--passes", type=int, default=1)
    p.add_argument("--available", action="store_true")
    p.add_argument("--pass-a", action="store_true", help="Select nearby even source indices without extra renders")
    a = p.parse_args()
    motion(a.out, a.number, a.passes, a.available, a.pass_a)
