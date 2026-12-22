"""Single-scene review from lossless atlas cells at native size."""
from statistics import mean

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion

from boards import PAGE_DARK, PAGE_GRAY, PAGE_LIGHT, GOLD, text, on
from coat_boards import sheet_view, registered, stack
from job import read, save
from plan import FACINGS
from playback import Atlas


def home(atlases, previous, refs, number, dest):
    rows = []
    for view in FACINGS:
        for atlas in reversed(atlases):
            scale = atlas.scale
            old = previous[scale]
            current, baseline = atlas.cell("idle", view, 0), old.cell("idle", view, 0)
            origin = atlas.views[view]["origin"]
            height = round(origin[1] - current.getbbox()[1])
            sheet = sheet_view(refs, view, height)
            pair = registered([(baseline, old.views[view]["origin"]), (current, origin)])
            w = max(sheet.width, pair[0].width) + 24
            # Keep the toe plane aligned. The camera elevation can put near toes below ground.
            floor = round(pair[1].getbbox()[1]+height)
            h = max(sheet.height, pair[0].height) + 32
            for label, bg in (("Page", PAGE_DARK), ("Gray", PAGE_GRAY), ("Light", PAGE_LIGHT)):
                board = Image.new("RGB", (3*w, h+88), PAGE_DARK)
                text(board, 14, 12, f"Idle F1    /    {view.replace('_', ' ')}    /    {scale}x    /    {label}", 21, GOLD, True)
                for j, tile in enumerate([sheet, *pair]):
                    name = ("Sheet side" if view == "side" else "Sheet front", atlas.previous, atlas.title)[j]
                    text(board, j*w+w//2, 52, name, 16, anchor="mt")
                    cell = Image.new("RGB", (w, h), bg)
                    top = 15 + (floor-sheet.height if j == 0 else 0)
                    if top < 0 or top+tile.height > h:
                        raise ValueError("Home pose outside board")
                    cell.paste(on(tile, bg), ((w-tile.width)//2, top))
                    board.paste(cell, (w*j, 84))
                rows.append(board)
    stack(rows, dest/f"product-{number}.jpg")


def gold(image):
    """Opaque gold interior, leaving a two-pixel guard at pigment boundaries."""
    rgb = np.asarray(image, "i")
    r, g, b, a = rgb.transpose(2, 0, 1)
    span = r-b
    hue = 60*(g-b)/np.maximum(1, span)
    mask = (a >= 250) & (r >= g) & (g >= b) & (hue >= 18) & (hue <= 52) & (span > r*.3)
    return rgb[:, :, :3], binary_erosion(mask, iterations=2)


def stability(atlas, view):
    prior, mask = gold(atlas.cell("idle", view, 0))
    steps = []
    areas = []
    for i in range(1, atlas.clips["idle"]["frameCount"]):
        current, other = gold(atlas.cell("idle", view, i))
        inside = mask & other
        if not inside.any():
            raise ValueError("Empty gold comparison")
        areas.append(int(inside.sum()))
        steps.append(float(np.abs(prior[inside] - current[inside]).mean()))
        prior, mask = current, other
    return dict(mad=mean(steps), steps=steps, areas=areas)


def motion(atlases, previous, stats, number, dest):
    atlas = atlases[1]
    baseline = previous[2]
    if set(atlas.clips) != set(baseline.clips):
        raise ValueError("Clip set changed")
    lines = [f"# {atlas.title} product {number}", "",
             "Absolute RGB differences at 2x on the dark page ground, in 8-bit levels. "
             "Loops compare last to first. Shots compare last to idle F1, including the deliberate faint hold.",
             "", "|Clip|Facing|FPS|Frames|Boundary|Boundary step|Median step|Largest step|",
             "|---|---|---:|---:|---|---:|---:|---:|"]
    report = {}
    for name, clip in atlas.clips.items():
        if any(clip[k] != baseline.clips[name][k] for k in ("loop", "markers", "durationMs", "travel")):
            raise ValueError(f"{atlas.previous} timing changed for {name}")
        for view in FACINGS:
            data = stats[2][view][name]
            kind = "Seam" if clip["loop"] else "To idle"
            lines.append(f"|{name}|{view}|{clip['fps']}|{clip['frameCount']}|{kind}|"
                         f"{data['endMAD']:.4f}|{data['medianStep']:.4f}|{data['largestStep']:.4f}|")
    lines += ["", "## Gold fur during idle", "",
              "Mean of the consecutive idle frame RGB differences at 2x. Each pair uses the intersection "
              "of both opaque gold interiors, eroded twice. Alpha at least 250, red through yellow hue "
              "18 to 52 degrees, saturation over 30 percent. This includes movement from breathing and blinking. "
              "A positive change warrants inspection for shimmer. The highest step names its arrival "
              "frame in the 24 fps source and the zero-based index in the 12 fps atlas.", "",
              f"|Facing|{atlas.previous}|{atlas.title}|Change|Highest step in {atlas.title}|",
              "|---|---:|---:|---:|---:|"]
    for view in FACINGS:
        base, now = stability(baseline, view), stability(atlas, view)
        report[view] = dict(previous=base, current=now)
        arrival = int(np.argmax(now["steps"])) + 1
        lines.append(f"|{view}|{base['mad']:.4f}|{now['mad']:.4f}|{now['mad']-base['mad']:+.4f}|"
                     f"F{arrival*2+1}, index {arrival} ({max(now['steps']):.4f})|")
    lines += ["", "## Detached components", "", "|Scale|Facing|Alpha islands|", "|---|---|---:|"]
    for n, views in stats.items():
        for view, clips in views.items():
            lines.append(f"|{n}x|{view}|{sum(v['islands'] for v in clips.values())}|")
    lines += ["", "See ../sprites-card.md for page and rendering totals and studio-hd-validation.txt "
              "for the lossless validator output."]
    (dest/f"motion-{number}.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    save(dest/f"motion-{number}.json", report)


def review(out, previous, atlases, refs, stats, number, dest):
    baseline = {n: Atlas(previous, n) for n in (1, 2)}
    if read(out/"source.json")["rows"] != read(previous/"source.json")["rows"]:
        raise ValueError("Published clips differ from the requested source")
    home(atlases, baseline, refs, number, dest)
    motion(atlases, baseline, stats, number, dest)
    baseline[2].page.cache_clear()
