"""Check the visible-eye pass against exactly matched release 6 finishes."""
import argparse
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import numpy as np
from PIL import Image

from boards import GOLD, MUTED, text
from coat_boards import BG, place, stack
from emission import read_eye, read_emit, read_horn
from export import combine, finish, scaled
from job import read, save
from plan import FACINGS, layer_path, project
from stable_cache import populate

POSES = [("idle", 24), ("sig.empathic-steadying", 21), ("faint", 31), ("emote.yawn", 27),
         ("idle", 0), ("emote.cheer", 12)]


def check_visibility(visible, sockets, opened):
    """For the matched poses, check both eyes or a fully occluded pair."""
    if not opened:
        if visible.any():
            raise ValueError("Eyeball visible through a closed lid")
        return
    # Check near the socket centers without defining the edge of either eye.
    for u, v in sockets:
        x, y = round(u), round(v)
        if not visible[y-8:y+9, x-8:x+9].any():
            raise ValueError(f"Missing open eye at {x}, {y}")


def compare(out):
    m, cfg = read(out/"measure.json"), read(out/"halo.json")
    rehearsal = read(out/"single-scene.json")["rehearsal"]
    folder, tag = (out/"eyes", "R") if rehearsal else (out, "1")
    populate(folder, False, 1)
    rows, metrics = [], []
    poses = POSES if rehearsal else POSES + [("act.heavy", 15)]
    for key, i in poses:
        f = m["frames"][key][i]
        for view in FACINGS:
            cam = m["facings"][view]
            size = cam["canvas"]
            cache = folder/"cache"
            path = layer_path(cache, key, view, i, 1)
            visible = read_eye(path, size)
            sockets = [project(f["sockets"][k], cam, 4) for k in ("eye_l", "eye_r")]
            check_visibility(visible, sockets, (key, i) in poses[4:])
            raw = combine(cache, key, view, i, 1, size)
            reference = layer_path(out/"cache", key, view, i, 1)
            if rehearsal:
                with Image.open(reference) as control, Image.open(path) as trial:
                    if trial.convert("RGBA").tobytes() != control.convert("RGBA").tobytes():
                        raise ValueError("Raw color or alpha changed")
                for reader in (read_emit, read_horn):
                    if not np.array_equal(reader(path, size), reader(reference, size)):
                        raise ValueError("Prior passes changed")
            x, y = np.rint(np.mean(sockets, 0)/2).astype(int)
            row = Image.new("RGB", (1624, 506), BG)
            text(row, 18, 10, f"{key}    /    F{i+1}    /    {view.replace('_', ' ')}", 22, GOLD, True)
            report = dict(clip=key, frame=i+1, facing=view, covered=int(visible.sum()))
            if rehearsal:
                report["extraBytes"] = (path.with_suffix(".emit.npz").stat().st_size -
                                        reference.with_suffix(".emit.npz").stat().st_size)
            else:
                with ZipFile(path.with_suffix(".emit.npz")) as archive:
                    report["compressedEyeBytes"] = archive.getinfo("eye.npy").compress_size
            tiles = []
            for j, label in enumerate(("Before", "Visible eye pass")):
                start = perf_counter()
                image = finish(raw.copy(), dict(m, eyeMask=bool(j)), key, view, i, cache, [9], cfg)[0]
                report["afterSeconds" if j else "beforeSeconds"] = round(perf_counter()-start, 4)
                tiles.append(image)
                tile = scaled(image, 2).crop((x-130, y-99, x+130, y+99))
                left = 12 + 812*j
                for factor in [1, 2]:
                    width = 260*factor
                    text(row, left, 53, label+("   /   2x" if factor == 1 else "   /   2x at 200%"), 16, MUTED)
                    place(row, tile.resize((width, 198*factor), Image.Resampling.NEAREST), left, 83, width, 396)
                    left += width+11
            for factor in (1, 2, 4):
                a, b = [np.asarray(scaled(t, factor)) for t in tiles]
                mask = visible.reshape(a.shape[0], factor, a.shape[1], factor).any((1, 3))
                changed = np.any(a != b, axis=2)
                n = int((mask & changed).sum())
                if n or not np.array_equal(a[:, :, 3], b[:, :, 3]):
                    raise ValueError(f"Eye or alpha mismatch at {key} F{i+1} {view} {4//factor}x")
                report[f"{4//factor}x"] = dict(changedEyes=n, affected=int(changed.sum()), eyePixels=int(mask.sum()))
            if rehearsal:
                with Image.open(out/f"proof-R/base-{key}-{i+1}-{view}-2x-1.png") as ref:
                    if ref.tobytes() != scaled(tiles[0], 2).tobytes():
                        raise ValueError("Original control changed")
            count = report["covered"]
            text(row, 1604, 16, f"Visible eye pixels at 4x   {count:,}    /    changed at 4x, 2x and 1x   0",
                 17, MUTED, anchor="rt")
            print(report, flush=True)
            rows.append(row)
            metrics.append(report)
    stack(rows, out/f"eyes-fix-{tag}.jpg")
    save(out/f"eyes-fix-{tag}.json", metrics)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    compare(parser.parse_args().out.resolve())
