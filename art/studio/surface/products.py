"""Review true filtered PNG pixels and object IDs at the locked product scale."""

import colorsys
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import label as components

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import BG, PAPER, label, paste
from surface.coat import GROOM, ZONES
from surface.metrics import decoded
from surface.sprites import downsample, reconstruct

VIEWS = ("side", "three_quarter")
GLOWS = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0)
HORNS = (0.0, 0.5, 1.0, 2.0, 3.0)
PHASES = (0.0, 0.25, 0.5, 0.75)


def measure(master, path):
    product, alpha = downsample(master, 2, allow_expanded=True)
    pix = np.asarray(product)
    im = np.asarray(Image.open(path))
    ids = decoded(path)[::2, ::2]
    zone = ids.max(2)
    regions = {}
    for i, name in enumerate(ZONES + ("lids", "eyes")):
        sel = (zone == i) & (pix[:, :, 3] == 255)
        if name == "hind_foot":
            sel &= im[::2, ::2, 2] < 128
        rgb = pix[sel, :3]
        if not len(rgb):
            continue
        med = np.median(rgb, axis=0)
        h, s, _ = colorsys.rgb_to_hsv(*med)
        regions[name] = {
            "n": len(rgb),
            "rgb": med.astype(int).tolist(),
            "h": round(float(h * 360), 3),
            "s": round(float(s), 4),
            "clip": round(float(100 * (rgb.max(1) == 255).mean()), 4),
        }
    exposed = ids[:, :, 0]
    gaps = (exposed >= 0) & (exposed < len(GROOM)) & (exposed != ZONES.index("muzzle"))
    sizes = np.bincount(components(gaps, np.ones((3, 3)))[0].ravel())[1:]
    one, small = downsample(master, 1, allow_expanded=True)
    return (
        product,
        one,
        {
            "regions": regions,
            "alpha2": alpha,
            "alpha1": small,
            "gap": int(sizes.max(initial=0)),
            "gap_px": int(gaps.sum()),
        },
    )


def cream_rows(data, ref):
    rows = [
        "# Ivory and ear lining at 2x",
        "",
        "Channel medians use opaque pixels and primary ray IDs. Delta uses the same region in side at rest without emission. Sparse samples can include the edge of an adjacent region.",
        "",
        "|Frame and facing|Region|n|sRGB|Delta|R minus B|",
        "|---|---|---:|---|---|---:|",
    ]
    for key, m in data.items():
        for name in ("mask", "bib", "inner_ear", "cheek", "sock"):
            r = m["regions"].get(name)
            if not r:
                rows.append(f"|{key}|{name}|0|hidden| | |")
                continue
            c = r["rgb"]
            diff = (np.array(c) - ref[name]["rgb"]).tolist()
            rows.append(f"|{key}|{name}|{r['n']}|{c}|{diff}|{c[0] - c[2]}|")
    return rows


def rest(p, run, tag):
    data = {}
    rows = [
        "# Leg color by facing at 2x",
        "",
        "HSV of median sRGB, excluding cream on the hind foot. The hock sample uses the gold portion of hind_foot. The thigh uses haunch. The reference for each view is its own flank.",
        "",
        "|View|Region|n|sRGB|Hue|Saturation|Hue delta|Saturation delta|",
        "|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for view in (*VIEWS, "front"):
        _, _, m = measure(Image.open(p / (view + ".png")), p / ("id-" + view + ".png"))
        data[view] = m
        if view == "front":
            continue
        ref = m["regions"]["flank"]
        for k in ("flank", "foreleg", "haunch", "hind_foot"):
            r = m["regions"][k]
            rows.append(
                f"|{view}|{k}|{r['n']}|{r['rgb']}|{r['h']:.2f}|{r['s']:.3f}|{r['h'] - ref['h']:+.2f}|{r['s'] - ref['s']:+.3f}|"
            )
    (run / f"legs-{tag}.md").write_text("\n".join(rows) + "\n")
    (run / f"rest-{tag}.json").write_text(json.dumps(data, indent=2))
    (run / f"cream-{tag}.md").write_text(
        "\n".join(cream_rows(data, data["side"]["regions"])) + "\n"
    )


def pair(board, x, y, width, height, images, bg):
    tile = Image.new("RGB", (width, height), bg)
    a, b = [im.crop(im.getbbox()) for im in images]
    gap = (width - a.width - b.width) // 3
    assert min(gap, height - a.height) >= 0, (gap, height, a.size)
    paste(tile, a, gap, (height - a.height) // 2)
    paste(tile, b, 2 * gap + a.width, (height - b.height) // 2)
    board.paste(tile, (x, y))


def clip_sheets(p, run, tag):
    path = p / "clips"
    checks = json.loads((path / "clips.json").read_text())
    projections = {}
    pages = []
    for name, d in checks.items():
        frames = []
        for view in VIEWS:
            key = f"{name}-{view}.png"
            a, b, m = measure(Image.open(path / key), path / ("id-" + key))
            frames.append((a, b))
            projections[name + " " + view] = m
        h = max(a.getbbox()[3] - a.getbbox()[1] for a, _ in frames) + 8
        if not pages or sum(2 * t[0] + 67 for t in pages[-1]) + 2 * h + 67 > 2400:
            pages.append([])
        pages[-1].append((h, frames, name, d))
    for page, items in enumerate(pages):
        board = Image.new("RGB", (2320, sum(2 * t[0] + 67 for t in items)), PAPER)
        y = 0
        for h, frames, name, d in items:
            for j, ims in enumerate(frames):
                for i, bg in enumerate((BG[0], BG[2])):
                    pair(board, 1160 * j, y + i * h, 1160, h, ims, bg)
            c = d["controls"]
            label(
                board,
                24,
                y + 2 * h + 3,
                f"{name.upper()}   /   F{d['index']}   /   SIDE     +     THREE QUARTER   /   2x + 1x    /   mouth {c['mouth']:.2f}   blink {c['blink']:.2f}   fur {c['fur_glow']:.2f}   horn {c['horn_glow']:.2f}   phase {c['horn_phase']:.2f}",
                21,
            )
            label(
                board,
                24,
                y + 2 * h + 33,
                f"Maximum root error {d['root_max_mm']:.6f} mm    /    eye gap {d['eye_gap_mm']:.2f} mm    /    lowest center {d['floor_mm']:.3f} mm    /    including radius {d['radius_floor_mm']:.3f} mm    /    oral and lid crossings {sum(d['crossings'].values())}",
                18,
            )
            y += 2 * h + 67
        file = "posed" if page == 0 else "posed-" + chr(97 + page)
        board.save(run / f"{file}-{tag}.jpg", quality=97, subsampling=0)
    (run / f"clip-pixels-{tag}.json").write_text(json.dumps(projections, indent=2))
    data = json.loads((run / f"rest-{tag}.json").read_text())
    (run / f"cream-{tag}.md").write_text(
        "\n".join(cream_rows({**data, **projections}, data["side"]["regions"])) + "\n"
    )
    print("Clip pages", len(pages))


def glow_sheets(p, run, tag):
    stats = {}
    rows = [
        "# Rest pose, gold emission ladder",
        "",
        "Fixed 4x film, 2x opaque region medians. Hue is HSV in degrees. Clip is any channel at 255. Side and three-quarter preserve the same world scale. Delta uses zero in the same view.",
        "",
        "|View|Glow|Region|n|sRGB|Delta|Hue|Clip %|",
        "|---|---:|---|---:|---|---|---:|---:|",
    ]
    for page, levels in enumerate((GLOWS[:3], GLOWS[3:])):
        board = Image.new("RGB", (2400, 2040), PAPER)
        for i, level in enumerate(levels):
            for j, view in enumerate(VIEWS):
                key = f"glow-{level}-{view}"
                a, _, m = measure(
                    Image.open(p / (key + ".png")), p / ("id-" + view + ".png")
                )
                stats[key] = m
                ref = stats["glow-0.0-" + view]["regions"]
                for name, r in m["regions"].items():
                    delta = (np.array(r["rgb"]) - ref[name]["rgb"]).tolist()
                    rows.append(
                        f"|{view}|{level}|{name}|{r['n']}|{r['rgb']}|{delta}|{r['h']:.1f}|{r['clip']:.3f}|"
                    )
                a = a.crop(a.getbbox())
                assert max(a.size) <= 600, a.size
                x = 1200 * j
                y = 680 * i
                for k, bg in enumerate((BG[0], BG[2])):
                    tile = Image.new("RGB", (600, 600), bg)
                    paste(tile, a, (600 - a.width) // 2, (600 - a.height) // 2)
                    board.paste(tile, (x + 600 * k, y))
                flank = m["regions"]["flank"]
                label(
                    board,
                    x + 24,
                    y + 608,
                    f"{view.upper()}    /    2x    /    fur_glow {level}    /    flank {flank['rgb']}    /    H {flank['h']:.1f}    /    clip {flank['clip']:.2f}%",
                    22,
                )
                label(
                    board,
                    x + 24,
                    y + 642,
                    "    /    ".join(
                        f"{k} {m['regions'][k]['rgb']}" for k in ("mask", "bib", "sock")
                    ),
                    19,
                )
        board.save(
            run / (("glow-b-" if page else "glow-") + tag + ".jpg"),
            quality=97,
            subsampling=0,
        )
    (run / f"glow-{tag}.json").write_text(json.dumps(stats, indent=2))
    (run / f"glow-{tag}.md").write_text("\n".join(rows) + "\n")
    board = Image.new("RGB", (1760, 2240), PAPER)
    for i, level in enumerate(HORNS):
        for j, phase in enumerate(PHASES):
            a = Image.fromarray(
                reconstruct(Image.open(p / f"phase-{level}-{phase}-crest.png"))
            )
            tile = Image.new("RGB", (440, 384), BG[2] if j % 2 else BG[0])
            paste(tile, a, 28, 0)
            x, y = 440 * j, 448 * i
            board.paste(tile, (x, y))
            label(
                board, x + 22, y + 397, f"HORN    {level}    /    PHASE    {phase}", 21
            )
    board.save(run / f"horn-{tag}.jpg", quality=97, subsampling=0)


if __name__ == "__main__":
    p, run = map(Path, sys.argv[1:3])
    for job in sys.argv[4:]:
        {"rest": rest, "clips": clip_sheets, "glow": glow_sheets}[job](
            p, run, sys.argv[3]
        )
