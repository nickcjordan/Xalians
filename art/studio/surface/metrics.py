"""Tabulate projected coverage and median sRGB from the matched ID passes."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.coat import GROOM, ZONES


def decoded(path):
    im = np.asarray(Image.open(path))
    return np.rint(im[:, :, :2].astype("f") * 32 / 255).astype(int) - 1


def coverage(out, run):
    stats = json.loads((out / "groom.json").read_text())["regions"]
    rows = []
    data = {}
    for view in ["side", "three_quarter"]:
        bare = decoded(out / f"skin-{view}.png")[:, :, 0]
        seen = decoded(out / f"id-{view}.png")[:, :, 0]
        for j, k in enumerate(GROOM):
            full = int((bare == j).sum())
            left = int((seen == j).sum())
            data.setdefault(k, {})[view] = (left, full)
    for name, rec in data.items():
        s = stats[name]

        def pct(value):
            l, f = value
            return f"{l * 100 / f:.3f}% ({l}/{f})" if f else "occluded"

        rows.append(
            f"|{name}|{s['density']:.1f}|{s['length']:.2f}|{s['lift']:.2f}|{pct(rec['side'])}|{pct(rec['three_quarter'])}|"
        )
    (run / "coverage.md").write_text(
        "# Coverage by root region\n\nOne primary ray per pixel, 4x. Visible skin pixels divided by the same region with hair hidden. A fully hidden region has no denominator.\n\n|Region|Roots per cm2|Arc mm|Lift mm|Side|Three quarter|\n|---|---:|---:|---:|---:|---:|\n"
        + "\n".join(rows)
        + "\n"
    )
    return data


def medians(out, run):
    reference = json.loads((run / "medians.json").read_text())
    samples = {}
    lit = {}
    for view in ["front", "profile", "back", "side", "three_quarter"]:
        path = out / f"id-{view}.png"
        ids = decoded(path).max(2)
        pale = np.asarray(Image.open(path))[:, :, 2] > 127
        im = np.asarray(Image.open(out / f"{view}.png").convert("RGB"))
        if im.shape[:2] != ids.shape:
            ids = np.asarray(
                Image.fromarray(ids.astype("i")).resize(
                    im.shape[:2][::-1], Image.Resampling.NEAREST
                )
            )
            pale = np.asarray(
                Image.fromarray(pale).resize(
                    im.shape[:2][::-1], Image.Resampling.NEAREST
                )
            )
        for j, k in enumerate(ZONES + ("lids", "eyes")):
            if k in ("lids", "hind_foot"):
                samples.setdefault(k + "_all", []).append(im[ids == j])
                rgb = im[(ids == j) & pale]
            else:
                rgb = im[ids == j]
            if view in ("side", "front", "three_quarter"):
                region = ids == j
                if view == "front":
                    region[:, : im.shape[1] // 2] = False
                if k in ("lids", "hind_foot"):
                    region &= pale
                if np.any(region):
                    lit.setdefault(k, []).append(im[region])
            if len(rgb):
                samples.setdefault(k, []).append(rgb)
    rows = []
    for k, target in reference.items():
        if not samples.get(k):
            rows.append(f"|{k}|{target}|occluded|n/a|")
            continue
        value = np.median(np.concatenate(samples[k]), axis=0).round().astype(int)
        rows.append(f"|{k}|{target}|{value.tolist()}|{(value - target).tolist()}|")
    lit_rows = []
    for k, target in reference.items():
        if k not in lit:
            continue
        value = np.median(np.concatenate(lit[k]), axis=0).round().astype(int)
        lit_rows.append(f"|{k}|{target}|{value.tolist()}|{(value - target).tolist()}|")
    (run / "lit.md").write_text(
        "# Key-side sRGB medians\n\nVisible pixels on the key side of front (right half) and both product views. No brightness selection or exclusion of cast shadows.\n\n|Region|Sheet|Cycles|Difference|\n|---|---|---|---|\n"
        + "\n".join(lit_rows)
        + "\n"
    )
    for k in ["lids", "hind_foot"]:
        value = (
            np.median(np.concatenate(samples[k + "_all"]), axis=0).round().astype(int)
        )
        rows.append(f"|{k} full area|mixed|{value.tolist()}|n/a|")
    (run / "color.md").write_text(
        "# sRGB medians\n\nPooled front, side, back, level profile and elevated three-quarter visible region samples, glow off. Lids and rear toes use the cream areas sampled on the sheet. For context the final two rows also include lashes and gold ankles. Last column is render minus sheet. The sheet shows an open smile. With the mouth closed, only the dark sliver of tongue at the lip margin contributes to its median. Compare open-mouth pigment on an open pose.\n\n|Region|Sheet|Cycles|Difference|\n|---|---|---|---|\n"
        + "\n".join(rows)
        + "\n"
    )


if __name__ == "__main__":
    out, run = map(Path, sys.argv[1:])
    coverage(out, run)
    medians(out, run)
