"""Compare matching regions and sprite bearings from full-resolution proof renders."""

import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import BG, PAPER, label, paste
from surface.sprites import downsample


def region_pairs(out, refs, run, num, filtered=False):
    zones = json.loads((out / "groom.json").read_text())["regions"]
    parts = [
        ("crown", "front", 0, 511, 203),
        ("cheek", "front", 70, 367, 160),
        ("bib", "side", -137, 242, 245),
        ("haunch", "side", 148, 180, 252),
        ("tail_tip", "side", 193, 244, 208),
        ("outer_ear", "front", 203, 183, 223),
    ]
    board = Image.new("RGB", (2400, 2025), PAPER)
    for i, (key, view, x, z, width) in enumerate(parts):
        left = (i % 2) * 1200
        top = i // 2 * 675
        front = view == "front"
        ref = Image.open(refs / f"sheet-view-{view}.png").convert("RGB")
        ref = ImageOps.expand(ref, border=256, fill="white")
        pitch = (1311 if front else 1158) / 650
        scene = Image.open(out / ("front.png" if front else "profile.png")).convert(
            "RGBA"
        )
        if filtered:
            if key == "outer_ear":
                scene = Image.open(out / "quarter.png").convert("RGBA")
            scene, _ = downsample(scene, 2)
        factor = 0.5 if filtered else 1.0
        for j, (im, cx, ground, ppm) in enumerate(
            [
                (
                    ref,
                    825 if front else 434 + 288 * pitch,
                    1584 if front else 1443,
                    pitch,
                ),
                (scene, (640 if front else 664) * factor, 1152 * factor, 1.6 * factor),
            ]
        ):
            # Center the matching anatomy in each crop without rescaling.
            if j:
                dx, dz = {
                    "haunch": (57, 0),
                    "outer_ear": (-45, -15) if filtered else (0, 0),
                    "tail_tip": (32, 0),
                    "cheek": (0, 30),
                    "bib": (0, 19),
                    "crown": (0, 16),
                }.get(key, (0, 0))
                cx += dx * ppm
                ground -= dz * ppm
            box = (
                cx + (x - width / 2) * ppm,
                ground - (z + width / 2) * ppm,
                cx + (x + width / 2) * ppm,
                ground - (z - width / 2) * ppm,
            )
            native = im.crop(tuple(map(round, box)))
            if filtered:
                if not j:
                    native = native.resize(
                        (round(width * 0.8),) * 2, Image.Resampling.LANCZOS
                    )
                paste(
                    board,
                    native.convert("RGBA"),
                    left + 295 + 590 * j - native.width // 2,
                    top + 162 - native.height // 2,
                )
                tile = native.resize((300, 300), Image.Resampling.LANCZOS)
                paste(board, tile.convert("RGBA"), left + 145 + 590 * j, top + 289)
                continue
            tile = native.resize((590, 590), Image.Resampling.LANCZOS)
            if j == 0:
                board.paste(tile, (left + 5, top + 5))
            else:
                paste(board, tile, left + 605, top + 5)
        data = zones[key]
        render_label = (
            (
                "2x QUARTER"
                if key == "outer_ear"
                else ("2x FRONT" if front else "2x PROFILE")
            )
            if filtered
            else "RENDER"
        )
        label(
            board,
            left + 15,
            top + 603,
            key.replace("_", " ").upper()
            + f"    /    SHEET     +     {render_label}     /     {width} mm crop"
            + ("     /     native above, detail below" if filtered else ""),
            21,
        )
        label(
            board,
            left + 15,
            top + 635,
            f"{data['length']:.1f} mm whole-region mean arc     /     {data['lift']:.1f} mm lift     /     {data['density']:.0f} roots per sq cm",
            18,
        )
    board.save(run / f"tufts-{num}.jpg", quality=95, subsampling=0)


def yaw(out, run, num):
    board = Image.new("RGB", (2040, 753), PAPER)
    for i, key in enumerate(["side", "yaw10", "yaw20"]):
        master = Image.open(out / (key + ".png"))
        im, s = downsample(master, 2)
        tile = Image.new("RGB", (660, 640), BG[1])
        paste(tile, im, 10, 0)
        board.paste(tile, (10 + i * 680, 0))
        label(
            board,
            26 + i * 680,
            650,
            f"YAW {i * 10} degrees toward front     /     5 degrees up     /     2x",
            21,
        )
        label(
            board,
            26 + i * 680,
            695,
            f"1280 master     /     islands {s['raw_islands']} raw, {s['output_islands']} delivered",
            19,
        )
    board.save(run / f"yaw-{num}.jpg", quality=95, subsampling=0)


if __name__ == "__main__":
    out, refs, run = map(Path, sys.argv[1:4])
    region_pairs(out, refs, run, sys.argv[4], "--filtered" in sys.argv)
    if sys.argv[4] == "2":
        yaw(out, run, sys.argv[4])
