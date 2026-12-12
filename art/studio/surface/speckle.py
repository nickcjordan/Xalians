"""Compare flat interiors of the same registered 2x product across shaders."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, median_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import BG, PAPER, label, paste
from surface.coat import ZONES
from surface.metrics import decoded
from surface.sprites import downsample


def measure(out, view, im):
    regions = decoded(out / f"id-{view}.png").max(2)
    ids = regions[::2, ::2]
    a = np.asarray(im)[:, :, :3].astype(np.int16)
    median = median_filter(a, size=(5, 5, 1))
    residual = np.abs(a - median).max(2)
    result = {}
    for k in [
        "mask",
        "bib",
        "flank",
        "outer_ear",
        "sock",
        "haunch",
        "muzzle",
        "tail_tip",
        "inner_ear",
    ]:
        inside = (ids == ZONES.index(k)) & (np.asarray(im)[:, :, 3] == 255)
        flat = binary_erosion(inside, structure=np.ones((5, 5)))
        if not flat.any():
            continue
        pixels = a[flat]
        bad = int((residual[flat] > 25).sum())
        result[k] = {
            "specks": bad,
            "total": len(pixels),
            "percent": round(bad * 100 / len(pixels), 3),
            "clipped": round(100 * float((a[inside].max(1) == 255).mean()), 3),
            "white": round(100 * float((a[inside].min(1) == 255).mean()), 3),
            "median": np.median(pixels, axis=0).round().astype(int).tolist(),
        }
    return result


def publish(out, run, tag):
    lines = [
        "# Flat-area speckle, 2x",
        "",
        "For each opaque interior pixel compare each sRGB channel with its own 5 by 5 median. Count the pixel once if any absolute difference exceeds 25 levels. Interior requires that the whole window has the same region ID and full opacity. Clipping uses all opaque pixels in the region, including edges.",
        "",
        "|Facing|Area|Over 25|Interior|Share|Any channel 255|White 255|Median|",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for view in ["side", "three_quarter"]:
        im = Image.open(out / "sprites" / f"{view}-2x.png")
        for name, d in measure(out, view, im).items():
            lines.append(
                f"|{view}|{name}|{d['specks']}|{d['total']}|{d['percent']}%|{d['clipped']}%|{d['white']}%|{d['median']}|"
            )
    (run / f"speckle-{tag}.md").write_text("\n".join(lines) + "\n")


def ladder(out, run, choice, suffix):
    times = json.loads((out / "shader.json").read_text())
    keys = ["A", "B", "C", "D", "C5"]
    titles = ["Original", "Rough hair", "75% diffuse", "10% translucent", "C, clamp 5"]
    board = Image.new("RGB", (2350, 1580), PAPER)
    label(
        board,
        32,
        16,
        "HYPNOPET    /    PLUSH BASE    /    SIDE 20 DEGREES    /    BOX 1x    +    2x DETAIL    /    4x MASTERS    /    NO DENOISER",
        28,
    )
    results = {}
    for i, key in enumerate(keys):
        src = Image.open(out / f"trial3-{key}-{suffix}.png")
        im, alpha = downsample(src, 2, 0)
        m = measure(out, "side", im)
        results[key] = m
        x = i * 470
        tile = Image.new("RGB", (465, 456), BG[1])
        one, _ = downsample(src, 1, 0)
        paste(tile, one, 72, -16)
        paste(tile, im.crop((95, 168, 325, 321)), 0, 300)
        paste(tile, im.crop((339, 292, 570, 445)), 234, 300)
        board.paste(tile, (x, 65))
        label(board, x + 12, 532, key + "   /   " + titles[i], 24)
        label(
            board,
            x + 12,
            570,
            f"{times[key]:.2f} s   /   9 spp   /   {alpha['raw_islands']} alpha islands",
            19,
        )
        for j, k in enumerate(["mask", "bib", "flank", "outer_ear"]):
            if k in m:
                row = m[k]
                label(
                    board,
                    x + 12,
                    610 + 31 * j,
                    f"{k.replace('_', ' ')}    {row['percent']:.2f}%    {row['specks']} / {row['total']}",
                    18,
                )
        if key == choice:
            im, alpha = downsample(src, 2, 1.22)
            m = measure(out, "side", im)
            results["D filtered"] = m
            strip = Image.new("RGB", (1340, 640), BG[1])
            paste(strip, im, 0, 0)
            part = src.crop((210, 255, 725, 770))
            paste(strip, part, 694, 62)
            board.paste(strip, (0, 800))
            label(
                board,
                20,
                1454,
                key
                + "   /   2x Gaussian + box, sigma 1.22 master px   /   native 4x face    /    fur glow 0",
                23,
            )
            label(
                board,
                20,
                1496,
                "No fringe pass yet. Side 20 degrees toward front, 5 degrees up. 12 CPU threads.",
                19,
            )
            for j, (k, d) in enumerate(m.items()):
                label(
                    board,
                    1390,
                    899 + 49 * j,
                    f"{k.replace('_', ' '):14}    {d['median']}     /     {d['clipped']:.2f}%    /    {d['percent']:.3f}%",
                    22,
                )
    label(
        board, 1390, 821, "SELECTED    /    MEDIAN RGB    /    CLIP    /    SPECKLE", 24
    )
    label(
        board,
        1390,
        1375,
        "Speckle counts deviations greater than 25 in any channel from",
        21,
    )
    label(
        board,
        1390,
        1410,
        "the local 5 by 5 median, inside fully opaque same-region windows.",
        21,
    )
    label(
        board, 1390, 1460, "A through D use indirect clamp 3. C5 tests 5 instead.", 21
    )
    (run / "shader-3a.json").write_text(json.dumps(results, indent=2))
    board.save(run / "shader-3a.jpg", quality=97, subsampling=0)


if __name__ == "__main__":
    out, run = map(Path, sys.argv[1:3])
    if len(sys.argv) > 4:
        ladder(out, run, *sys.argv[3:])
    else:
        publish(out, run, sys.argv[3])
