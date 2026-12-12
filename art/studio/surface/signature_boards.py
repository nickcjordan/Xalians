"""Compare signature renders at both native scales. Measurements precede JPEG."""

import argparse
import colorsys
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import BG, PAPER, label, paste
from surface.coat import GROOM, ZONES
from surface.metrics import decoded
from surface.products import measure
from surface.sprites import downsample, reconstruct

VIEWS = ("side", "three_quarter")
VALUES = (1.0, 1.39, 2.0, 2.44, 2.7, 3.0)
CREAMS = ("mask", "bib", "cheek", "sock", "tail_tip")
GOLD = ("flank", "haunch", "foreleg", "outer_ear", "ear_tip", "crown")
LUMA = np.array([0.2126, 0.7152, 0.0722])


def write(img, run, name):
    assert max(img.size) <= 2400
    img.save(run / (name + ".jpg"), quality=97, subsampling=0)


def median(pix):
    return np.rint(np.median(pix, axis=0)).astype(int).tolist()


def center(tile, img, x, y, w, h):
    assert img.width <= w and img.height <= h, (img.size, w, h)
    paste(tile, img, x + (w - img.width) // 2, y + (h - img.height) // 2)


def reference(board, path, box, y, width, caption):
    im = Image.open(path).convert("RGB")
    if box:
        im = im.crop(box)
    height = round(width * im.height / im.width)
    board.paste(im.resize((width, height), Image.Resampling.LANCZOS), (16, y))
    label(board, 16, y + height + 10, caption, 17)


def ladder(work, run, refs, tag):
    data = {}
    key = json.loads((run / "medians.json").read_text())
    pages = [Image.new("RGB", (2400, 2376), PAPER) for _ in range(2)]
    for page in pages:
        ref = refs / "glow-b-inner-glow.png"
        label(page, 16, 20, "HYPNOPET", 31)
        label(page, 16, 72, "FUR GLOW    /    V3", 21)
        reference(page, ref, None, 130, 290, "Inner glow reference")
        reference(page, ref, (372, 134, 754, 484), 493, 290, "Crown and eye")
        reference(page, ref, (672, 408, 971, 730), 832, 290, "Ear and ruff")
        reference(page, ref, (221, 611, 610, 1052), 1215, 290, "Shadows and toes")
        for j, note in enumerate(
            [
                "Both sprite cameras",
                "Side above",
                "Three-quarter below",
                "",
                "1280 px transparent film",
                "400 px per meter at 1x",
                "9 samples, CPU",
                "",
                "1.00    Rest",
                "1.39    Light",
                "2.44    Heavy",
                "2.70    Steadying",
                "3.00    Peak",
                "",
                "No outer halo added.",
            ]
        ):
            label(page, 16, 1636 + 41 * j, note, 19)
    quantiles = [
        "## Distribution of peak gold",
        "",
        "Filtered 2x film. Keep alpha above 200 and red above 200. Exclude ivory with blue at least 140. The five green-channel columns use the same selection across cameras. R, G and B in brackets are the channel medians. The comparison row reads the earlier L5 film if present.",
        "",
        "|Version|Camera|Level|Gold pixels|RGB|P5|P25|P50|P75|P95|",
        "|---|---|---:|---:|---|---:|---:|---:|---:|---:|",
    ]

    def distribution(version, camera, level, pixels):
        red, _, blue, alpha = pixels.transpose(2, 0, 1)
        gold = pixels[(red > 200) & (alpha > 200) & (blue < 140), :3]
        q = "|".join(
            f"{value:.0f}" for value in np.percentile(gold[:, 1], [5, 25, 50, 75, 95])
        )
        quantiles.append(f"|{version}|{camera}|{level}|{len(gold)}|{median(gold)}|{q}|")

    summary = [
        "# Signature response",
        "",
        "Opaque 2x pixels from fixed 4x films. R, G and B clipping are separate. Gold excludes cream regions. Dark samples are the lowest tenth by rest luma for each region. The last column is the largest absolute difference between this dark subset and the full median of that region at the indicated level.",
        "",
        "|View|Coat|Zone|Pixels|sRGB|R clip %|G clip %|B clip %|Dark sRGB|Gap|",
        "|---|---:|---|---:|---|---:|---:|---:|---|---:|",
    ]
    response = [
        "# Ivory at rest and peak",
        "",
        "Same opaque full-region samples as the ladder. Luma uses the weighted sRGB sum. The tail tip ID includes partial roots near the two-tone transition.",
        "",
        "|Facing|Zone|Sheet|Rest|Rest minus sheet|Peak|Blue change|Luma change|",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    rims = [
        "# Gold silhouette",
        "",
        "Distance from the alpha 0.5 contour at 2x. Each band is one pixel thick. The camera-facing ID selects the flank, haunch, foreleg, ear or crown. The table excludes the ivory. The first band contains partially covered pixels.",
        "",
        "|View|Distance px|n|Rest|Peak|",
        "|---|---:|---:|---|---|",
    ]
    for j, v in enumerate(VIEWS):
        ids = work / f"id-{v}.png"
        zones = decoded(ids)[::2, ::2].max(2)
        for i, level in enumerate(VALUES):
            name = f"glow-{level}-{v}"
            big, small, m = measure(Image.open(work / (name + ".png")), ids)
            data[name] = m
            rgb = np.asarray(big)
            if i == 0:
                base = rgb
                earlier = work / "control5" / f"glow-3.0-{v}.png"
                if earlier.exists():
                    distribution(
                        "L5", v, 3, np.asarray(downsample(Image.open(earlier), 2)[0])
                    )
            if level >= 2.7:
                distribution("L" + tag, v, level, rgb)
            f = m["regions"]["flank"]
            for k in GROOM:
                sel = (zones == ZONES.index(k)) & (rgb[:, :, 3] == 255)
                q = rgb[sel, :3]
                if not len(q):
                    continue
                y0 = base[sel, :3] @ LUMA
                dark = median(q[y0 <= np.quantile(y0, 0.10)])
                r, g, b = (q == 255).mean(0) * 100
                med = median(q)
                gap = max(abs(np.subtract(med, dark)))
                summary.append(
                    f"|{v}|{level}|{k}|{len(q)}|{med}|{r:.2f}|{g:.2f}|{b:.2f}|{dark}|{gap}|"
                )
                if i == 5 and k in CREAMS:
                    neutral = median(base[sel, :3])
                    delta = np.subtract(med, neutral)
                    response.append(
                        f"|{v}|{k}|{key[k]}|{neutral}|{np.subtract(neutral, key[k]).tolist()}|{med}|{delta[2]}|{delta @ LUMA:+.1f}|"
                    )
            if i == 5:
                dist = distance_transform_edt(rgb[:, :, 3] >= 128)
                gold = np.isin(zones, [ZONES.index(k) for k in GOLD])
                for band in range(8):
                    selected = gold & (dist > band) & (dist <= band + 1)
                    rims.append(
                        f"|{v}|{band + 1}|{selected.sum()}|{median(base[selected, :3])}|{median(rgb[selected, :3])}|"
                    )
            for page, bg in zip(pages, [BG[2], BG[0]], strict=True):
                tile = Image.new("RGB", (688, 532), bg)
                center(tile, big.crop(big.getbbox()), 0, 0, 452, 532)
                center(tile, small.crop(small.getbbox()), 452, 0, 236, 532)
                x, y = 320 + (i % 3) * 694, 10 + (i // 3) * 1186 + 584 * j
                page.paste(tile, (x, y))
                label(
                    page,
                    x + 9,
                    y + 540,
                    f"{v.upper()}   /   {level:.2f}   /   2x + 1x   /   flank {f['rgb']}   /   H {f['h']:.1f}",
                    18,
                )
    for board, name in zip(pages, ["glow", "glow-light"], strict=True):
        write(board, run, f"{name}-{tag}")
    summary[2:2] = quantiles + ["", "## Regional measurements", ""]
    for name, rows in [("glow", summary), ("ivory", response), ("rim", rims)]:
        (run / f"{name}-{tag}.md").write_text("\n".join(rows) + "\n")
    (run / f"glow-{tag}.json").write_text(json.dumps(data, indent=2))


def phases(work, run, refs, tag):
    # These are 320-pixel windows of the 4x camera, kept on the film grid.
    crop = decoded(work / "id-three_quarter.png")[120:440, 320:640].max(2)
    ids = crop[::2, ::2] == ZONES.index("horn")
    page = Image.new("RGB", (1936, 1532), PAPER)
    label(page, 20, 20, "HORN   /   V3", 30)
    ref = refs / "horn-c-crystal-spiral.png"
    reference(page, ref, (400, 0, 660, 464), 112, 300, "Crystal reference")
    reference(page, ref, None, 786, 300, "Full reference")
    for i, note in enumerate(
        [
            "Three-quarter",
            "2x and 1x, fixed scale",
            "9 samples per pixel",
            "H and S from median RGB",
            "No halo composited",
        ]
    ):
        label(page, 19, 1185 + i * 44, note, 18)
    rows = [
        "# Horn response",
        "",
        "The 320 px master crop starts at pixel (320,120) in the three-quarter view. The ID selects opaque horn pixels after 2x reconstruction. Hue and saturation come from median RGB. Pixel saturation is the median of individual HSV saturation values.",
        "",
        "|Horn|Phase|Median|Hue|Sat|Pixel sat|R clip %|G clip %|B clip %|",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for i, lev in enumerate([0.0, 0.5, 1.0]):
        for j, phase in enumerate([0.0, 0.115, 0.25, 0.5, 0.75]):
            x, y = 340 + j * 318, 8 + i * 508
            master = Image.open(work / f"phase-{lev}-{phase}-three_quarter.png")
            assert master.size == (320, 320), master.size
            big = Image.fromarray(reconstruct(master, 2, 1.22))
            small = Image.fromarray(reconstruct(master, 4, 0.6))
            pix = np.asarray(big)
            rgb = pix[ids & (pix[:, :, 3] == 255), :3]
            col = median(rgb)
            h, s, _ = colorsys.rgb_to_hsv(*col)
            r, g, b = 100 * np.mean(rgb == 255, axis=0)
            sat = np.median(1 - rgb.min(1) / np.maximum(1, rgb.max(1)))
            rows.append(
                f"|{lev}|{phase}|{col}|{h * 360:.1f}|{s:.3f}|{sat:.3f}|{r:.2f}|{g:.2f}|{b:.2f}|"
            )
            for k, bg in enumerate([BG[2], BG[0]]):
                tile = Image.new("RGB", (312, 198), bg)
                paste(tile, big, 13, 19)
                paste(tile, small, 209, 59)
                page.paste(tile, (x, y + k * 198))
            label(page, x + 7, y + 405, f"Horn {lev}    /    phase {phase}", 19)
            label(page, x + 7, y + 439, f"H {h * 360:.1f}    /    S {s:.2f}", 18)
            label(page, x + 7, y + 465, f"RGB  {col}", 17)
    write(page, run, f"horn-{tag}")
    (run / f"horn-{tag}.md").write_text("\n".join(rows) + "\n")


def comparison(work, run, tag):
    # Stack a pair of versions per pose with both cameras on one row.
    rows = []
    for name, frame in [("sig.empathic-steadying", 20), ("act.heavy", 15)]:
        for folder, ver in [("control5", "5"), ("clips", tag)]:
            imgs = []
            for view in VIEWS:
                master = Image.open(work / folder / f"{name}-{view}.png")
                im, _ = downsample(master, 2, allow_expanded=True)
                sm, _ = downsample(master, 1, allow_expanded=True)
                imgs.extend([im.crop(im.getbbox()), sm.crop(sm.getbbox())])
            rows.append((name, frame, ver, imgs))
    height = sum(max(im.height for im in row[-1]) + 60 for row in rows)
    if height > 2400:
        # Keep both scales intact when the rear-up needs a tall tile.
        batches = [rows[:2], rows[2:]]
    else:
        batches = [rows]
    for j, batch in enumerate(batches):
        page = Image.new(
            "RGB",
            (2320, sum(max(im.height for im in row[-1]) + 60 for row in batch)),
            PAPER,
        )
        y = 0
        for key, f, v, imgs in batch:
            h = max(im.height for im in imgs) + 8
            for i in range(2):
                a, b = imgs[i * 2 : i * 2 + 2]
                tile = Image.new("RGB", (1160, h), BG[2])
                center(tile, a, 0, 0, 580, h)
                for k, bg in enumerate([BG[2], BG[0]]):
                    box = Image.new("RGB", (290, h), bg)
                    center(box, b, 0, 0, 290, h)
                    tile.paste(box, (580 + 290 * k, 0))
                x = i * 1160
                page.paste(tile, (x, y))
                label(
                    page,
                    x + 20,
                    y + h + 9,
                    f"L{v}   /   {key.upper()}   /   F{f}   /   {VIEWS[i].upper()}   /   2x   +   1x dark and light   /   {a.width} x {a.height} at 2x",
                    18,
                )
            y += h + 52
        write(page, run, ("glow-c-" if j else "glow-b-") + tag)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("work", "run", "refs"):
        parser.add_argument(key, type=Path)
    parser.add_argument("tag")
    parser.add_argument("tasks", nargs="+")
    args = parser.parse_args()
    for item in args.tasks:
        if item == "comparison":
            comparison(args.work, args.run, args.tag)
        else:
            {"ladder": ladder, "phases": phases}[item](
                args.work, args.run, args.refs, args.tag
            )
