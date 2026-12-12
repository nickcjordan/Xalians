"""Measure high-frequency residuals and independent seed variation on registered frames."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter, median_filter, minimum_filter

from export import average, scaled, clean, combine, LINEAR
from sparkle import limit, neighborhoods, eye_regions
from boards import INK, GOLD, on, jpg, text
from job import read, save
from plan import FACINGS, layer_path, layer_samples


def stats(image, pair=None):
    data = np.asarray(image)
    rgb = data[:, :, :3].astype("i2")
    median = median_filter(rgb, size=(5, 5, 1))
    # Reject transitions in the median image without rejecting isolated impulses.
    opaque = minimum_filter(data[:, :, 3], 5) == 255
    spread = maximum_filter(median, (5, 5, 1)) - minimum_filter(median, (5, 5, 1))
    flat = opaque & (spread.max(2) <= 15)
    if not flat.any():
        raise ValueError("No opaque low-gradient regions")
    diff = np.abs(rgb[flat] - median[flat]).max(1)
    result = dict(pixels=int(flat.sum()), specks=int((diff > 25).sum()),
                  percent=round(float((diff > 25).mean() * 100), 3),
                  whitePercent=round(float((rgb[flat].min(1) == 255).mean() * 100), 3))
    if pair:
        a, b = [np.asarray(x) for x in pair]
        same = flat & (a[:, :, 3] == 255) & (b[:, :, 3] == 255)
        delta = a[same, :3].astype(float) - b[same, :3]
        result.update(independentPixels=int(same.sum()), seedMAD=round(float(np.abs(delta).mean()), 3),
                      seedP95=round(float(np.percentile(np.abs(delta), 95)), 3))
    return result


def compare(images, master, weights=None):
    mean = average(images, weights)
    result = {}
    for scale in [1, 2]:
        factor = master // scale
        pair = [scaled(im, factor) for im in images[:2]] if len(images) >= 2 else None
        result[str(scale)] = stats(scaled(mean, factor), pair)
    return result


def probe(out, name, frame, passes):
    master = read(out / "measure.json")["scale"]
    weights = layer_samples(read(out / "cache/settings.json"), frame-1, passes)
    report = dict(clip=name, frame=frame, layers=passes, samples=weights, master=master, views={})
    for view in FACINGS:
        layers = []
        for layer in range(1, len(weights)+1):
            path = layer_path(out / "cache", name, view, frame-1, layer)
            with Image.open(path) as im:
                layers.append(im.copy())
        report["views"][view] = compare(layers, master, weights)
    print(report)
    dest = out / "review"
    dest.mkdir(exist_ok=True)
    save(dest / f"grain-{name}-{frame}-{passes}.json", report)


def clamp_board(out, number, count, settings):
    measure = read(out / "measure.json")
    cfg = dict(read(settings)["sparkleClamp"], enabled=True)
    master = measure["scale"]
    board = Image.new("RGB", (1590, 1210), INK)
    text(board, 20, 17, "HYPNOPET    /    IDLE    /    2x at 400%    /    9 spp", 23, bold=True)
    text(board, 1570, 22, f"Linear threshold {cfg['threshold']}    /    gradient {cfg['gradient']}",
         18, GOLD, True, "rt")
    result = {}
    for j, view in enumerate(FACINGS):
        size = measure["facings"][view]["canvas"]
        weights = layer_samples(read(out / "cache/settings.json"), 0, count)
        if sum(weights) != 9 or master != 4:
            raise ValueError("Use a 9-sample 4x idle frame")
        image = combine(out/"cache", "idle", view, 0, len(weights), size, weights)
        raw = clean(image, master)[0]
        protected = eye_regions(measure["frames"]["idle"][0], measure["facings"][view], master, cfg)
        regions = neighborhoods(raw, LINEAR, cfg["gradient"], protected)
        before = scaled(raw, 2)
        scores = {"off": stats(before)}
        for threshold in sorted({.025, .06, .10, .14, .18, cfg["threshold"]}):
            clamped = limit(raw, LINEAR, dict(cfg, threshold=threshold), regions)
            trial = scaled(clamped, 2)
            scores[str(threshold)] = stats(trial)
            if threshold == cfg["threshold"]:
                after = trial
        # Compare a 2x iris core with room for both catchlights in each eye.
        for ex, ey, radius in protected:
            yy, xx = np.ogrid[:before.height, :before.width]
            iris = (xx-ex/2)**2 + (yy-ey/2)**2 < (.38*radius)**2
            if not np.array_equal(np.asarray(before)[iris], np.asarray(after)[iris]):
                raise ValueError("Eye pixels changed")
        result[view] = scores
        x = 20 + 780*j
        text(board, x, 62, view.replace("_", " ").upper(), 18, GOLD, True)
        old, new = scores["off"]["percent"], scores[str(cfg["threshold"])]["percent"]
        text(board, x+756, 62, f"Off  {old}%     /     On  {new}%", 18, anchor="rt")
        print(view, {key: d["percent"] for key, d in scores.items()}, flush=True)
        l, t, r, b = before.getbbox()
        for k, (label, rx, ry) in enumerate([
                ("Flank", .76 if j == 0 else .88, .60), ("Cheek ruff", .30 if j == 0 else .42, .417), ("Catchlight", .175, .33)]):
            cx, cy = round(l+(r-l)*rx), round(t+(b-t)*ry)
            y = 100 + 365*k
            for side, im in enumerate([before, after]):
                tile = on(im.crop((cx-46,cy-40,cx+46,cy+40)))
                offset = x+381*side
                text(board, offset, y, label+"    /    "+["Off", "On"][side], 17)
                board.paste(tile.resize((368,320), Image.Resampling.NEAREST), (offset,y+27))
    jpg(board, out/f"review/grain-clamp-{number}.jpg")
    save(out/f"review/clamp-test-{number}.json", dict(settings=cfg, results=result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("clip")
    parser.add_argument("frame", type=int, help="One-based Blender frame")
    parser.add_argument("--passes", type=int, default=1)
    parser.add_argument("--clamp-board", type=int)
    parser.add_argument("--settings", type=Path, default=Path(__file__).with_name("halo.json"))
    args = parser.parse_args()
    if args.clamp_board:
        if args.clip != "idle" or args.frame != 1:
            parser.error("Clamp board requires idle frame 1")
        clamp_board(args.out, args.clamp_board, args.passes, args.settings)
    else:
        probe(args.out, args.clip, args.frame, args.passes)
