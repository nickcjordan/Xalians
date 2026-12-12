"""Proof boards, labeled in their gutters with measured values."""

import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import BG, PAPER, label, paste, sprite
from surface.sprites import downsample, reconstruct


def details(out, run, num, filtered=True):
    data = json.loads((out / "groom.json").read_text())
    zones = data["regions"]
    board = Image.new("RGB", (2400, 2050), PAPER)
    parts = [
        ("face", "mask"),
        ("portrait", "cheek"),
        ("eye", "muzzle"),
        ("mouth", "muzzle"),
        ("ear", "ear_tip"),
        ("ruff", "bib"),
        ("forepaws", "sock"),
        ("hind", "hind_foot"),
        ("pads", "sole"),
        ("tail", "tail_tip"),
        ("crest", "crown"),
        ("stripe", "saddle"),
    ]
    for j, (view, zone) in enumerate(parts):
        x, y = j % 4 * 600, j // 4 * 675
        img = Image.open(out / (view + ".png"))
        if filtered:
            img = Image.fromarray(reconstruct(img))
        paste(board, img.resize((592, 592), Image.Resampling.LANCZOS), x + 4, y + 4)
        stat = zones[zone]
        label(
            board,
            x + 18,
            y + 604,
            view.upper() + "    /    " + zone.replace("_", " "),
            20,
        )
        label(
            board,
            x + 18,
            y + 633,
            f"{stat['density']:.0f} roots/cm^2     {stat['length']:.1f} mm arc     {stat['lift']:.1f} mm lift",
            18,
        )
    if filtered:
        label(
            board,
            18,
            2015,
            "Uniform reconstruction    /    linear premultiplied RGBA    /    Gaussian sigma 1.22 px    /    600 px film crops    /    no denoiser",
            18,
        )
        details(out, run, "film-" + num, False)
    else:
        label(
            board,
            18,
            2015,
            "Unfiltered film crops    /    600 px sources    /    no denoiser",
            18,
        )
    board.save(run / f"regions-{num}.jpg", quality=95, subsampling=0)


def comparison(out, run, num):
    board = Image.new("RGB", (2400, 1960), PAPER)
    for j, key in enumerate(["front", "profile", "back", "face", "portrait"]):
        size = 600
        x = (j % 2) * 1200 if j < 4 else 400
        y = j // 2 * 650
        for i, prefix in enumerate(["bare-", ""]):
            im = sprite(out / (prefix + key + ".png"), size)
            paste(board, im, x + size * i, y)
            label(
                board,
                x + size * i + 20,
                y + 605,
                f"{key.upper()}    /    {'root pigment' if not i else 'coat'}    /    {im.getbbox()[2] - im.getbbox()[0]} px frame occupancy",
                17,
            )
    board.save(run / f"bare-fur-{num}.jpg", quality=94, subsampling=0)


def posed(out, run, num):
    checks = json.loads((out / "pose-checks.json").read_text())
    for page in range(2):
        board = Image.new("RGB", (2400, 1905), PAPER)
        for i, key in enumerate(list(checks)[page * 6 : page * 6 + 6]):
            row = checks[key]
            x = i % 2 * 1200
            y = i // 2 * 635
            for j, view in enumerate(["side", "three_quarter"]):
                im, alpha = downsample(Image.open(out / f"pose-{key}-{view}.png"), 2)
                if alpha["raw_islands"]:
                    print(key, view, alpha)
                im = im.crop(im.getbbox())
                paste(
                    board,
                    im,
                    x + 300 + 600 * j - im.width // 2,
                    y + 287 - im.height // 2,
                )
            label(
                board,
                x + 35,
                y + 572,
                key.upper()
                + f"     /     2x     /     mouth {row['mouth']:g}     blink {row['blink']:g}     breath {row['breath']:g}     /     {row['seconds']:.2f} s evaluation     /     {row['root_max_mm']:.6f} mm max root error",
                18,
            )
        tag = "posed" if page == 0 else "posed-b"
        board.save(run / f"{tag}-{num}.jpg", quality=94, subsampling=0)
    board = Image.new("RGB", (1800, 1330), PAPER)
    for j, key in enumerate(["rest", "mouth-closed", "mouth-open", "blink", "inhale"]):
        x = j % 3 * 600
        y = j // 3 * 660
        im = sprite(out / f"pose-{key}-face.png", 600)
        paste(board, im, x, y)
        label(
            board,
            x + 16,
            y + 608,
            key.upper() + f"     /     min eye gap {checks[key]['eye_gap_mm']:.2f} mm",
            19,
        )
    board.save(run / f"expressions-{num}.jpg", quality=95, subsampling=0)


def glow(out, run, num):
    board = Image.new("RGB", (2240, 2370), PAPER)
    for j, value in enumerate([0.0, 0.5, 1.0, 1.5]):
        for i, bg in enumerate([BG[0], BG[2]]):
            tile = Image.new("RGB", (560, 520), bg)
            im, _ = downsample(Image.open(out / f"glow-{value}-three_quarter.png"), 2)
            paste(tile, im, -40, -60)
            board.paste(tile, (560 * j, i * 566))
            label(
                board,
                560 * j + 24,
                i * 566 + 525,
                f"FUR   {value:g}   /   HORN   0",
                20,
            )
    for i, level in enumerate([0.0, 0.5, 1.0]):
        for j, phase in enumerate([0.0, 0.25, 0.5, 0.75]):
            y = 1132 + i * 409
            tile = Image.new("RGB", (560, 365), BG[2])
            paste(tile, sprite(out / f"phase-{level}-{phase}-crest.png", 384), 88, -9)
            board.paste(tile, (560 * j, y))
            label(
                board,
                560 * j + 24,
                y + 370,
                f"HORN   {level:g}   /   PHASE   {phase:g}   /   FUR   1",
                19,
            )
    board.save(run / f"glow-{num}.jpg", quality=94, subsampling=0)


if __name__ == "__main__":
    tasks = {"detail": details, "bare": comparison, "posed": posed, "glow": glow}
    for key in sys.argv[4:]:
        tasks[key](Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
