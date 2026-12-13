"""Rehearsal only. Compare the same frame at three sample counts after Stable and Full."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

from boards import GOLD, MUTED, text, on
from coat_boards import BG, stack
from export import finish, scaled
from job import read, save
from journal import records
from plan import FACINGS, layer_path, seed
from stable_cache import cached, populate
from transfer import digest

CROPS = {"side": (72, 520, 290, 697), "three_quarter": (132, 483, 373, 706)}
PATCHES = {"side": (154, 643, 172, 654), "three_quarter": (219, 656, 242, 666)}


def measure(image, patch):
    """Separate average tone and fine detail within the same opaque interior patch."""
    x, y, r, b = patch
    a = np.asarray(image)
    if a[y:b, x:r, 3].min() != 255:
        raise ValueError("Patch touches the outline")
    value = a[:, :, :3] @ np.array([.2126, .7152, .0722], "f")
    detail = value - gaussian_filter(value, 1.25)
    return dict(box=patch, mean=float(value[y:b, x:r].mean()),
                detailSD=float(detail[y:b, x:r].std()))


def compare(out):
    plan = read(out/"single-scene.json")
    if not plan["rehearsal"]:
        raise ValueError("Sampling diagnosis is limited to the rehearsal")
    data = read(out/"measure.json")
    cfg = read(out/"halo.json")
    if cfg.pop("denoise") != "Stable" or cfg["restDepth"] != dict(gold=1, ivory=1):
        raise ValueError("Use the original Stable and Full finish")
    results = {view: {} for view in FACINGS}
    cells = {}
    for n in (9, 18, 36):
        folder = out/"snout"/str(n)
        cache = folder/"cache"
        log = {item["facing"]: item for item in records(cache/"times.jsonl")}
        populate(folder, False, 1)
        for view in FACINGS:
            item = log[view]
            path = layer_path(cache, "faint", view, 31, 1)
            if (item["scene"] != plan["scene"] or item["samples"] != n or item["seed"] != seed(1)
                    or item["png"] != digest(path)):
                raise ValueError("Trial inputs changed")
            # Stable was applied above. Keep the nine-sample production gate intact.
            with Image.open(cached(folder, path)) as im:
                src = im.convert("RGBA")
            full, _, _ = finish(src, data, "faint", view, 31, cache, [n], cfg)
            tile = scaled(full, 2)
            if n == 9:
                with Image.open(out/f"proof-R/base-faint-32-{view}-2x-1.png") as proof:
                    if proof.tobytes() != tile.tobytes():
                        raise ValueError("Nine-sample control differs from the preflight")
            results[view][n] = measure(tile, PATCHES[view])
            cells[view, n] = on(tile.crop(CROPS[view]), BG)
    rows = []
    for view in FACINGS:
        w, h = cells[view, 9].size
        board = Image.new("RGB", (6*w+88, 3*h+198), BG)
        text(board, 16, 14, f"Faint F32    /    {view.replace('_', ' ')}    /    Stable and Full", 22, GOLD, True)
        text(board, 16, 48, "Native 2x above. Same crop at 200% below. Mean luminance and fine detail SD under the eye.", 17, MUTED)
        for j, n in enumerate((9, 18, 36)):
            values = results[view][n]
            x = 16+j*(2*w+24)
            text(board, x, 89, f"{n} samples", 18, GOLD, True)
            text(board, x+2*w, 90, f"Mean {values['mean']:.1f}    /    SD {values['detailSD']:.2f}", 16, MUTED, anchor="rt")
            crop = cells[view, n]
            board.paste(crop, (x+w//2, 132))
            board.paste(crop.resize((w*2, h*2), Image.Resampling.NEAREST), (x, 166+h))
        rows.append(board)
    stack(rows, out/"snout-samples-R.jpg")
    save(out/"snout-samples-R.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    compare(parser.parse_args().out.resolve())
