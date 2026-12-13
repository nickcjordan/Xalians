"""Compare unmarked proof frames with the projected strand exits."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from boards import GOLD, MUTED, text, on
from coat_boards import BG, Proof, place, stack
from plan import FACINGS, axes


def projected(points, field):
    right, up, _ = axes(field["azimuthDeg"], field["elevationDeg"])
    return np.array(field["origin"])/2 + .8 * points @ np.stack([right, -up]).T


def marks(proof, name, i):
    with np.load(proof.out/"trial"/f"{name}-{i+1}.npz") as data:
        hits = {key: data[key] for key in data.files if key not in ("ids", "seconds")}
    rows = []
    for view in FACINGS:
        frame = proof.cell(name, i, view, 2)
        small = proof.cell(name, i, view, 1)
        field = proof.measure["facings"][view]
        points = {k: projected(v, field) for k, v in hits.items() if len(v)}
        if not points:
            continue
        centers = np.concatenate(list(points.values()))
        left, top = np.floor(centers.min(0)).astype(int) - (132, 150)
        right, bottom = np.ceil(centers.max(0)).astype(int) + (132, 150)
        crop = on(frame.crop((left, top, right, bottom)), BG)
        crop = crop.resize((crop.width*2, crop.height*2), Image.Resampling.NEAREST)
        marked = crop.copy()
        draw = ImageDraw.Draw(marked)
        for key, pts in points.items():
            color = {"ear": "#48f8ff", "mouth": "#ff5562", "elbow": "#fc73ed"}.get(key, "#a1ff59")
            for x, y in (pts-(left, top))*2:
                draw.ellipse((x-1.5, y-1.5, x+1.5, y+1.5), fill=color)
        full = frame.crop(frame.getbbox())
        small = small.crop(small.getbbox())
        w = max(full.width, small.width)+20
        h = max(crop.height, full.height+small.height+22)
        board = Image.new("RGB", (w+2*crop.width+64, h+156), BG)
        text(board, 18, 14, f"{name}    /    F{i+1}    /    {view.replace('_', ' ')}", 22, GOLD, True)
        text(board, 18, 53, "   ".join(f"{key} {len(p)}" for key, p in points.items()), 16)
        text(board, 18, 83, "Projected exits include hidden surfaces. Cyan ear, pink elbow, red oral contact, green other folds.", 16, MUTED)
        place(board, full, 8, 137, w, full.height)
        place(board, small, 8, 148+full.height, w, small.height)
        text(board, 18, 112, "2x and 1x", 15, MUTED)
        for j, tile in enumerate((crop, marked)):
            x = w+24+j*(crop.width+12)
            text(board, x, 112, ("2x at 200%", "Projected intersections")[j], 15, MUTED)
            board.paste(tile, (x, 137))
        rows.append(board)
    if rows:
        stack(rows, proof.out/f"crossings-{name}-F{i+1}-R.jpg")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("refs", type=Path)
    parser.add_argument("--available", action="store_true")
    args = parser.parse_args()
    proof = Proof(args.out, args.previous, args.refs)
    for key, index in dict.fromkeys(map(tuple, proof.plan["trial"] + proof.plan["poses"][10:])):
        if not args.available or all(proof.path(key, index, v, 2).exists() for v in FACINGS):
            marks(proof, key, index)
