"""Test raw alpha on the tightest poses and compare a new look to an existing export."""
import argparse
from pathlib import Path

from PIL import Image

from boards import INK, GOLD, text, jpg, extent, on
from export import combine, finish, scaled
from job import read, save
from plan import FACINGS, PREFLIGHT, layer_path, preflight


def check(out, measure, keys):
    margins = {}
    for name, view, i in keys:
        with Image.open(layer_path(out/"cache", name, view, i, 1)) as frame:
            left, top, right, bottom = frame.getchannel("A").getbbox()
            gap = min(left, top, frame.width-right, frame.height-bottom)
        margins[f"{name}/{view}/{i+1}"] = gap
        if gap < 8:
            raise ValueError(f"BLOCKED field {name} {i+1} {gap} ({view})")
    return margins


def compare(out, prior, measure):
    halo = read(out/"halo.json")
    # Compare the two looks using the E settings shared at initial preflight.
    halo.pop("denoise", None)
    halo.pop("restDepth", None)
    previous = read(prior/"measure.json")
    if measure["facings"] != read(prior/"measure.json")["facings"]:
        raise ValueError("Need matching cameras")
    if read(out/"cache/settings.json")["samples"] != 9:
        raise ValueError("Use the 9-sample preflight job")
    tiles = []
    for name, i in PREFLIGHT:
        for view in FACINGS:
            size = measure["facings"][view]["canvas"]
            frame = combine(out/"cache", name, view, i, 1, size)
            new = finish(frame, measure, name, view, i, out/"cache", [9], halo)[0]
            baseline = combine(prior/"cache", name, view, i, 2, size, [3, 6])
            with finish(baseline, previous, name, view, i, prior/"cache", [3, 6], halo)[0] as old:
                images = (old, new)
                pairs = []
                for factor in (2, 4):
                    pair = [scaled(im, factor) for im in images]
                    box = extent(pair, 6)
                    pairs.append([im.crop(box) for im in pair])
            for light in ([False, True] if name == PREFLIGHT[1][0] else [False]):
                bg = (246, 243, 236) if light else (27, 34, 51)
                wide, small = pairs
                w = wide[0].width + small[0].width + 12
                h = wide[0].height
                panel = Image.new("RGB", (2*w+60, h+86), INK)
                text(panel, 16, 14, f"{name}    /    F{i+1}    /    {view}", 22, bold=True)
                text(panel, panel.width-16, 15, "2x  +  1x     /     9 samples     /     Production E glow",
                     18, GOLD, True, "rt")
                for j, label in enumerate(("Run B    /    v3", "Run C    /    v4")):
                    x = 16+j*(w+24)
                    text(panel, x, 47, label, 18, GOLD, True)
                    panel.paste(on(wide[j], bg), (x, 74))
                    panel.paste(on(small[j], bg), (x+wide[j].width+10, 74+h-small[j].height))
                key = f"{name}-{view}" + ("-light" if light else "")
                jpg(panel, out/"review/preflight-c"/(key+".jpg"))
                tiles.append(panel)
    board = Image.new("RGB", (max(t.width for t in tiles), sum(t.height for t in tiles)), INK)
    y = 0
    for tile in tiles:
        board.paste(tile, ((board.width-tile.width)//2, y))
        y += tile.height
    jpg(board, out/"review/preflight-c.jpg")
    print(board.size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    m = read(args.out/"measure.json")
    keys = list(preflight(m))
    margins = check(args.out, m, keys[:6] if args.compare else keys)
    print(margins)
    if args.compare:
        compare(args.out, args.compare, m)
    else:
        save(args.out/"preflight.json", margins)

