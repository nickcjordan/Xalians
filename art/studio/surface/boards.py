"""Compose the rendered sprite masters and orthographic reference comparisons."""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

INK = "#282433"
PAPER = "#fffefd"
LIGHT = "#f6f4f2"
BG = [LIGHT, "#88868c", "#221f26"]
FONT = "C:/Windows/Fonts/segoeui.ttf"


def label(board, x, y, text, size=18, fill=INK):
    ImageDraw.Draw(board).text(
        (x, y), text, font=ImageFont.truetype(FONT, size), fill=fill
    )


def sprite(path, size):
    im = Image.open(path).convert("RGBA")
    return im.resize((size, size), Image.Resampling.LANCZOS)


def paste(board, im, x, y):
    board.paste(im, (x, y), im)


def comparison(out, refs, run, num):
    from surface.sprites import downsample

    stats = json.loads((out / "groom.json").read_text())
    im = Image.new("RGB", (2400, 2400), PAPER)
    label(im, 34, 12, "HYPNOPET    /    COAT STUDY     " + num, 26)
    label(
        im,
        675,
        17,
        "TURNAROUND    /    2x reconstruction fitted to sheet size         SPRITES    /    native pixels",
        20,
    )
    sheet = Image.open(refs / "sheet-turnaround-v2.png").convert("RGB")
    for j, (l, r, view) in enumerate(
        [
            (0, 397, "front"),
            (398, 812, "quarter"),
            (770, 1196, "profile"),
            (1197, 1618, "back"),
        ]
    ):
        crop = sheet.crop((l, 100, r, 659))
        if j == 1:
            ImageDraw.Draw(crop).polygon(
                [(368, 0), (414, 0), (414, 338), (380, 338), (371, 270)], fill="white"
            )
        if j == 2:
            ImageDraw.Draw(crop).polygon(
                [(0, 301), (21, 301), (21, 340), (62, 464), (65, 559), (0, 559)],
                fill="white",
            )
        h = 472
        w = round(crop.width * h / crop.height)
        im.paste(
            crop.resize((w, h), Image.Resampling.LANCZOS),
            (j * 600 + (600 - w) // 2, 64),
        )
        label(im, 30 + j * 600, 540, "SHEET    /    " + view.upper())
        film = Image.open(out / (view + ".png"))
        if film.size == (1280, 1280):
            art, _ = downsample(film, 2)
            art = art.resize((560, 560), Image.Resampling.LANCZOS)
        else:
            art = sprite(out / (view + ".png"), 560)
        paste(im, art, 600 * j + 20, 556)
        label(im, 30 + j * 600, 1100, view.upper() + "   /   700 px per m   /   glow 0")
    for j, bg in enumerate(BG):
        panel = Image.new("RGB", (800, 1130), bg)
        for i, name in enumerate(["side", "three_quarter"]):
            for size, x in [(640, -56), (320, 505)]:
                img = Image.open(
                    out / "sprites" / f"{name}-{size // 320}x.png"
                ).convert("RGBA")
                bb = img.getbbox()
                img = img.crop(bb)
                paste(
                    panel,
                    img,
                    int(x + size / 2 - img.width / 2),
                    282 + i * 565 - img.height // 2,
                )
        im.paste(panel, (800 * j, 1140))
        label(
            im, 32 + 800 * j, 2280, "SIDE  +  THREE QUARTER     /     2x     +     1x"
        )
    label(
        im,
        32,
        2335,
        f"Cycles CPU     /     {stats['count']:,} strands     /     seed {stats['seed']}     /     {Image.open(out / 'sprites' / 'side-4x.png').width} px source     /     400 px per m at 1x     /     tail lift {stats['regions']['tail_tip']['lift']:.1f} mm     /     bib lift {stats['regions']['bib']['lift']:.1f} mm",
        21,
    )
    im.save(run / f"look-{num}.jpg", quality=94, subsampling=0)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["out", "refs", "run"]:
        p.add_argument(key, type=Path)
    p.add_argument("num")
    args = p.parse_args()
    comparison(args.out, args.refs, args.run, args.num)
