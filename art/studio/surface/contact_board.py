"""Actual-size blink and smile crops, registered mouth spans and the floor contact crop."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import find_objects
from scipy.ndimage import label as components

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import BG, PAPER, label, paste
from surface.sprites import downsample


def closed(out, run, num):
    board = Image.new("RGB", (2200, 1530), PAPER)
    label(
        board,
        30,
        24,
        "HYPNOPET    /    BLINK AND MOUTH    /    2x + 1x    /    NATIVE GRID    /    4x SOURCE",
        29,
    )
    stats = {}
    for i, pose in enumerate(["mouth-closed", "blink"]):
        for j, key in enumerate(["side", "three_quarter"]):
            raw = Image.open(out / f"pose-{pose}-{key}.png")
            x, y = j * 1100, 100 + i * 705
            tile = Image.new("RGB", (1090, 535), BG[1])
            results = []
            for scale in (2, 1):
                im, _data = downsample(raw, scale)
                cx = (103 if j == 0 else 119) * scale
                cy = 101 * scale
                clip = im.crop(
                    (cx - 96 * scale, cy - 96 * scale, cx + 96 * scale, cy + 96 * scale)
                )
                paste(tile, clip, 20 if scale == 2 else 430, 265 - 96 * scale)
                if not i:
                    # Mouth window in registered 1x coordinates. Skip the nose and the dark eye.
                    coords = [59, 137, 110, 163] if j == 0 else [80, 155, 134, 178]
                    patch = im.crop(tuple(c * scale for c in coords))
                    rgb = np.asarray(patch)
                    dark = (
                        (rgb[:, :, 1] < 126)
                        & (rgb[:, :, 3] > 180)
                        & (rgb[:, :, 0] > rgb[:, :, 1])
                    )
                    bounds = find_objects(
                        components(dark, structure=np.ones((3, 3)))[0]
                    )
                    w, h = max(
                        ((c.stop - c.start, r.stop - r.start) for r, c in bounds),
                        default=(0, 0),
                    )
                    results.append(f"{scale}x   {w} x {h} px")
                    stats[f"{key}-{scale}x"] = [w, h]
                    if scale == 1:
                        # Include the nose above the measured lip window for context.
                        left, top, right, bottom = coords
                        patch = im.crop((left - 7, top - 17, right - 7, bottom))
                        paste(
                            tile,
                            patch.resize(
                                (patch.width * 7, patch.height * 7),
                                Image.Resampling.NEAREST,
                            ),
                            664,
                            116,
                        )
                elif scale == 1:
                    patch = clip.crop(
                        (53, 88, 123, 128) if j == 0 else (74, 109, 144, 149)
                    )
                    paste(
                        tile,
                        patch.resize((350, 200), Image.Resampling.NEAREST),
                        675,
                        166,
                    )
            board.paste(tile, (x, y))
            label(
                board,
                x + 20,
                y + 552,
                key.upper()
                + "    /    "
                + pose.upper()
                + "    /    2x    +    1x    +    pixel detail",
                25,
            )
            label(
                board,
                x + 20,
                y + 602,
                ("Dark span     " + "     /     ".join(results))
                if not i
                else "Full blink    /    native lid shells and rim    /    fur glow 0",
                23,
            )
    label(
        board,
        30,
        1488,
        "Mouth detail 7x and blink detail 5x. Span uses connected warm pixels below green 126 and alpha above 180 inside the mouth window.",
        20,
    )
    board.save(run / f"closure-{num}.jpg", quality=97, subsampling=0)
    (run / f"lips-{num}.json").write_text(json.dumps(stats, indent=2))
    print(stats)


def contact(out, run, num):
    data = json.loads((out / "ground.json").read_text())
    raw = Image.open(out / "touch.png")
    bounds = raw.getbbox()
    y = round(640 + 0.13 * 1280 / 0.94)
    img = Image.new("RGB", (1280, 780), BG[1])
    paste(img, raw, 0, 690 - y)
    board = Image.new("RGB", (2000, 1360), PAPER)
    board.paste(img, (0, 0))
    strip = img.crop((0, 536, 1280, 737))
    board.paste(strip.resize((2000, 314), Image.Resampling.LANCZOS), (0, 798))
    label(board, 1310, 54, "FAINT    /    24    /    CPU", 29)
    for k, (key, row) in enumerate(data.items()):
        for l, line in enumerate(
            [
                key.upper(),
                f"Lowest off    {row['unclamped']:.3f} mm",
                f"Lowest on    {row['clamped']:.3f} mm",
                f"At 2 mm    {row['raised']:.3f} mm",
                f"{row['count']:,} points clamped",
            ]
        ):
            label(board, 1310, 137 + k * 296 + 48 * l, line, 24)
    label(
        board,
        36,
        1150,
        "WORLD CONTACT    /    Input floor 0 mm    /    Clearance 0.30 mm    /    No floor plane",
        30,
    )
    label(
        board,
        36,
        1210,
        f"Level orthographic contact proof    /    940 mm field width    /    occupied width {bounds[2] - bounds[0]} px    /    enlarged strip below",
        24,
    )
    label(
        board,
        36,
        1267,
        "Minimum is measured at strand control points. The rendered stroke has a finite radius.",
        23,
    )
    board.save(run / f"floor-{num}.jpg", quality=96, subsampling=0)


if __name__ == "__main__":
    for task in sys.argv[4:]:
        {"floor": contact, "closed": closed}[task](
            Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
        )
