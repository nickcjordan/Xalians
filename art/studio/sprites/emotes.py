"""Check the expanded field and show the two new expressions at game scales."""
import argparse
from pathlib import Path
from PIL import Image

from boards import INK, GOLD, text, jpg, on, extent
from export import combine, finish, scaled
from job import read, save
from plan import FACINGS, emote_keys
from preflight import check


def clearance(measure, name, view):
    x, y = measure["facings"][view]["origin"]
    w, h = measure["facings"][view]["canvas"]
    rate = measure["scale"] * 400
    j = FACINGS.index(view) * 2
    result = []
    for i, frame in enumerate(measure["frames"][name]):
        lower, upper = frame["bounds"]
        gaps = [x+lower[j]*rate, y-upper[j+1]*rate, w-x-upper[j]*rate, h-y+lower[j+1]*rate]
        result.append((min(gaps), i+1))
    gap, frame = min(result)
    if gap <= 8:
        raise ValueError(f"BLOCKED field {name} {frame} {gap} ({view})")
    return dict(frame=frame, pixels=round(gap, 3))


def overview(out, check_only=False):
    m, src = read(out/"measure.json"), read(out/"source.json")
    keys = list(emote_keys(src["rows"]))
    minima = {f"{name}/{view}": clearance(m, name, view) for name, view, i in keys}
    print("Geometry", minima)
    if check_only:
        return
    margins = check(out, m, keys)
    print("Raw alpha", margins)
    halo = read(out/"halo.json")
    halo.pop("denoise", None)
    halo.pop("restDepth", None)
    panels = []
    base = out.parent/"review/preflight-emotes"
    for name, view, i in keys:
        key = f"{name}/{view}/{i+1}"
        size = m["facings"][view]["canvas"]
        row = m["frames"][name][i]
        frame = combine(out/"cache", name, view, i, 1, size)
        image = finish(frame, m, name, view, i, out/"cache", [9], halo)[0]
        large, small = scaled(image, 2), scaled(image, 4)
        bg = (27, 34, 51)
        box = extent([small], 6)
        small = small.crop(box)
        # Keep the entire 2x field visible, including the floor below the jump.
        board = Image.new("RGB", (1190, 890), INK)
        text(board, 18, 18, f"{name}    /    F{i+1}    /    {view}", 25, bold=True)
        text(board, 1168, 23, f"{round(i*1000/24)} ms    /    9 spp    /    2x + 1x", 20, GOLD, True, "rt")
        board.paste(on(large, bg), (16, 70))
        board.paste(on(small, bg), (822, 70+large.height-small.height))
        ctrl = row["controls"]
        gap = minima[f"{name}/{view}"]["pixels"]
        text(board, 18, 830, f"Raw alpha margin   {margins[key]} px     /     Whole clip geometry minimum   {gap:.1f} px     /     Both at 4x", 19, bold=True)
        text(board, 18, 862, f'Mouth   {ctrl["mouth"]:.3f}     /     Blink   {ctrl["blink"]:.3f}     /     Skin minimum   {row["floorMm"]["body"]:.2f} mm', 17, GOLD)
        if 822 + small.width > board.width:
            raise ValueError("1x cell too wide")
        jpg(board, base/f"{name}-{view}.jpg")
        panels.append(board)
    sheet = Image.new("RGB", (2380, 1780), INK)
    for k, panel in enumerate(panels):
        sheet.paste(panel, (k%2*1190, k//2*890))
    jpg(sheet, base.with_suffix(".jpg"))
    save(base.with_suffix(".json"), dict(geometry=minima, alpha=margins))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--field-only", action="store_true")
    a = p.parse_args()
    overview(a.out, a.field_only)

