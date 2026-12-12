"""Matched proof boards and tables for curve cost and progressive rendering."""

import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import BG, PAPER, label, paste
from surface.coat import GROOM
from surface.metrics import decoded
from surface.speckle import measure
from surface.sprites import downsample


def leaks(p):
    rows = []
    for view in ["side", "three_quarter"]:
        bare, coat = [
            decoded(p / f"{tag}-{view}.png")[:, :, 0] for tag in ["skin", "id"]
        ]
        for j, k in enumerate(GROOM):
            raw = int((bare == j).sum())
            if raw:
                seen = int((coat == j).sum())
                rows.append((100 * seen / raw, k, view, seen, raw))
    return rows


def economy(out, run, n):
    stats = json.loads((out / "efficiency.json").read_text())
    board = Image.new("RGB", (2250, 1820), PAPER)
    rows = []
    label(
        board,
        24,
        10,
        "HYPNOPET    /    CURVES    /    2x FROM 1280    /    5 SPP    /    CPU 12 THREADS    /    ONE COLD FRAME PER FILE OPEN",
        26,
    )
    for i, key in enumerate(["original", "thick", "ribbon", "short", "mid", "light"]):
        s = stats[key]
        tile = Image.new("RGB", (744, 630), BG[1])
        im, a = downsample(Image.open(out / key / "side.png"), 2)
        paste(tile, im, 52, -5)
        x = i % 3 * 750
        y = i // 3 * 870 + 60
        board.paste(tile, (x, y))
        quality = s["quality"]
        desc = "   ".join(
            str(v[0])
            for k, v in s["config"].items()
            if "hair_type" in k or "shape" in k or "subdiv" in k
        )
        label(
            board,
            x + 22,
            y + 640,
            f"{key.upper()}    /    {desc}    /    {s['seconds']:.2f} s",
            24,
        )
        label(
            board,
            x + 22,
            y + 686,
            f"{s['count']:,} strands    /    {s['points']} points    /    {quality:.0%} roots    /    {quality**-0.5:.2f}x width",
            21,
        )
        if (out / key / "id-side.png").exists():
            info = leaks(out / key)
            peak, zone, view, _, _ = max(t for t in info if t[1] != "muzzle")
            muzzle = max(t[0] for t in info if t[1] == "muzzle")
            label(
                board,
                x + 22,
                y + 728,
                f"Peak skin without muzzle    {peak:.3f}%    /    {zone}    /    {view}",
                20,
            )
            label(
                board,
                x + 22,
                y + 763,
                f"Muzzle    {muzzle:.3f}%    /    side raw islands    {a['raw_islands']}",
                20,
            )
            rows.extend(
                f"|{key}|{view}|{zone}|{seen}|{raw}|{pct:.3f}%|"
                for pct, zone, view, seen, raw in info
            )
    (run / f"densities-{n}.md").write_text(
        "# Density trial holdout pixels\n\n|Test|View|Area|Exposed|Total|Share|\n|---|---|---|---:|---:|---:|\n"
        + "\n".join(rows)
        + "\n"
    )
    board.save(run / f"density-{n}.jpg", quality=96, subsampling=0)


def progressive(out, run, n):
    folder = out / "layers"
    cost = json.loads((folder / "times.json").read_text())
    board = Image.new("RGB", (2220, 2080), PAPER)
    report = {}
    for j, (s, times) in enumerate(cost.items()):
        x = 740 * j
        for i, t in enumerate(times):
            y = (0, 415, 1240)[i]
            scale = 1 if i == 0 else 2
            tile = Image.new("RGB", (732, scale * 320), BG[1])
            im, a = downsample(Image.open(folder / f"side-{s}-{i + 1}.png"), scale)
            paste(tile, im, 366 - im.width // 2, 0)
            board.paste(tile, (x, y))
            label(
                board,
                x + 20,
                y + scale * 320 + 10,
                f"{s} spp    /    {i + 1} layers    /    {scale}x    /    {sum(times[: i + 1]):.2f} s cumulative",
                23,
            )
            if scale == 2:
                data = measure(out, "side", im)
                report[f"{s}x{i + 1}"] = data
                for k, name in enumerate(["mask", "bib", "flank", "outer_ear"]):
                    d = data[name]
                    label(
                        board,
                        x + 20 + k % 2 * 355,
                        y + 702 + 35 * (k // 2),
                        f"{name}   {d['percent']:.3f}%    /    {d['total']} px",
                        19,
                    )
                label(
                    board,
                    x + 20,
                    y + 775,
                    f"{a['raw_islands']} raw islands    /    {a['output_islands']} in output",
                    18,
                )
    board.save(run / f"layers-{n}.jpg", quality=96, subsampling=0)
    (run / f"layers-{n}.json").write_text(
        json.dumps({"seconds": cost, "measurements": report}, indent=2)
    )


if __name__ == "__main__":
    for cmd in sys.argv[4:]:
        {"economy": economy, "progressive": progressive}[cmd](
            Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
        )
