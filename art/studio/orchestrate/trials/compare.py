"""Compare GPU sprite views with run E's cached CPU masters. NumPy and Pillow only, no Blender.

    python -B compare.py --gpu DIR --run-e DIR --sprites DIR --views views-all.json --out DIR

Writes compare.json, compare.md and board.jpg. Both sides are straight-alpha 8-bit masters. Each difference is given
over the whole canvas and over the covered pixels (alpha above 0 on either side), because most of the canvas is empty.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BOARD = (("idle", "side", 0), ("emote.yawn", "side", 16), ("sig.empathic-steadying", "three_quarter", 21),
         ("evade", "three_quarter", 6))
CROP, GAIN = 760, 8
GROUND, INK, MUTED = (18, 20, 24), (236, 236, 232), (160, 164, 170)


def master(folder, view):
    return folder / view["clip"] / view["facing"] / f"{view['index']:04}" / "001.png"


def load(path):
    with Image.open(path) as image:
        if image.mode != "RGBA":
            raise ValueError(f"{path} is {image.mode}, expected RGBA")
        return np.asarray(image).astype(np.int16)


def compare(cpu, gpu):
    if cpu.shape != gpu.shape:
        raise ValueError(f"Size differs: CPU {cpu.shape}, GPU {gpu.shape}")
    signed = gpu - cpu
    size = np.abs(signed)
    over = size.max(2) > 3
    covered = (cpu[..., 3] > 0) | (gpu[..., 3] > 0)
    alpha = size[..., 3]
    return dict(mean=size.mean((0, 1)).round(4).tolist(), meanCovered=size[covered].mean(0).round(4).tolist(),
                signedCovered=signed[covered].mean(0).round(4).tolist(), max=size.max((0, 1)).tolist(),
                over3=round(float(over.mean()) * 100, 4), over3Covered=round(float(over[covered].mean()) * 100, 4),
                alphaIdentical=not alpha.any(), alphaPixels=int((alpha > 0).sum()), alphaMax=int(alpha.max()))


def emission(cpu, gpu):
    """Mean absolute Emit difference (scene linear) and the differing eye-mask pixels, when both sides saved them."""
    if not (cpu.exists() and gpu.exists()):
        return {}
    with np.load(cpu) as a, np.load(gpu) as b:
        return dict(emitMean=round(float(np.abs(a["rgb"].astype(float) - b["rgb"]).mean()), 6),
                    eyePixelsDiffering=int((a["eye"] != b["eye"]).sum()))


def on_ground(rgba):
    alpha = rgba[..., 3:] / 255
    return (rgba[..., :3] * alpha + np.array(GROUND) * (1 - alpha)).round().astype(np.uint8)


def text(draw, xy, words, size, color=INK):
    draw.text(xy, words, fill=color, font=ImageFont.truetype("arial.ttf", size))


def board(rows, run_e, gpu_dir, target):
    gap, top, label = 16, 90, 46
    sheet = Image.new("RGB", (3 * CROP + 4 * gap, top + len(rows) * (CROP + label + gap)), GROUND)
    draw = ImageDraw.Draw(sheet)
    for column, words in enumerate(("CPU (run E master)", "GPU (this trial)", f"Difference, {GAIN}x brighter")):
        text(draw, (gap + column * (CROP + gap), 28), words, 34)
    for number, (view, box) in enumerate(rows):
        cpu, gpu = load(master(run_e / "cache", view)), load(master(gpu_dir, view))
        y = top + number * (CROP + label + gap)
        text(draw, (gap, y), f"{view['label']}, {view['facing']}, master pixels", 26, MUTED)
        a, b = on_ground(cpu), on_ground(gpu)
        difference = np.abs(a.astype(int) - b).max(2)
        strong = np.clip(difference * GAIN, 0, 255).astype(np.uint8)
        for column, image in enumerate((a, b, np.repeat(strong[..., None], 3, 2))):
            crop = Image.fromarray(image).crop(box)
            sheet.paste(crop, (gap + column * (CROP + gap), y + label))
    sheet.save(target, quality=93, subsampling=0)


def crop_box(sprites, measure, view):
    """A CROP-sized square around the head, from run E's own projection."""
    sys.dont_write_bytecode = True
    if str(sprites) not in sys.path:
        sys.path.insert(0, str(sprites))
    from plan import project
    info = measure["facings"][view["facing"]]
    sockets = measure["frames"][view["clip"]][view["index"]]["sockets"]
    x, y = np.mean([project(sockets[k], info, measure["scale"]) for k in ("head", "eye_l", "eye_r")], axis=0)
    w, h = info["canvas"]
    left = int(np.clip(x - CROP / 2, 0, w - CROP))
    upper = int(np.clip(y - CROP / 2, 0, h - CROP))
    return left, upper, left + CROP, upper + CROP


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for name in ("--gpu", "--run-e", "--views", "--out", "--sprites"):
        parser.add_argument(name, type=Path, required=True)
    args = parser.parse_args()
    views = json.loads(args.views.read_text())
    measure = json.loads((args.run_e / "measure.json").read_text())
    rows = []
    for view in views:
        cpu, gpu = master(args.run_e / "cache", view), master(args.gpu, view)
        rows.append(dict(view, **compare(load(cpu), load(gpu)),
                         **emission(cpu.with_suffix(".emit.npz"), gpu.with_suffix(".emit.npz"))))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "compare.json").write_text(json.dumps(rows, indent=1))
    lines = ["| View | Facing | Mean abs diff R / G / B / A (canvas) | Same, covered pixels | Signed mean, covered |"
             " Pixels over 3 (canvas) | Pixels over 3 (covered) | Alpha identical |", "|---|---|---|---|---|---|---|---|"]
    show = lambda values: " / ".join(f"{v:.2f}" for v in values)
    for r in rows:
        alpha = "yes" if r["alphaIdentical"] else f"no, {r['alphaPixels']} px, max {r['alphaMax']}"
        lines.append(f"| {r['label']} | {r['facing']} | {show(r['mean'])} | {show(r['meanCovered'])} |"
                     f" {show(r['signedCovered'])} | {r['over3']:.2f}% | {r['over3Covered']:.2f}% | {alpha} |")
    (args.out / "compare.md").write_text("\n".join(lines) + "\n")
    find = {(v["clip"], v["facing"], v["index"]): v for v in views}
    board([(find[k], crop_box(args.sprites, measure, find[k])) for k in BOARD if k in find],
          args.run_e, args.gpu, args.out / "board.jpg")
    print(f"{len(rows)} views, alpha identical in {sum(r['alphaIdentical'] for r in rows)}")


if __name__ == "__main__":
    main()
