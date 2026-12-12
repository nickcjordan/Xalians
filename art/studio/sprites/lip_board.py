"""Inspect both open emotes at peak using the production finish and matched crops."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from boards import on, text, jpg, INK, GOLD
from export import combine, finish
from inbetweens import pending
from job import read, save
from plan import project


def compare(out):
    other = out/"full-rate"
    source = read(other/"source.json")
    before = read(out/"measure.json")
    after = read(other/"measure.json")
    settings = read(out/"halo.json")
    keys = list(pending(other, source["rows"], after, "lips"))[:4]
    sheet = Image.new("RGB", (1496, 1336), INK)
    text(sheet, 24, 19, "HYPNOPET    /    Open emotes    /    Same pose, lighting and finish", 24, bold=True)
    text(sheet, 24, 61, "Pass A    /    v4", 21, GOLD, True)
    text(sheet, 762, 61, "Repaired    /    v4b", 21, GOLD, True)
    report = {}
    for row, (name, view, i) in enumerate(keys):
        info = after["facings"][view]
        pose = after["frames"][name][i]
        x, y = (round(v) for v in project(pose["sockets"]["carry"], info, 4))
        box = x-112, y-114, x+238, y+146
        frames = []
        for col, (folder, measure) in enumerate(((out, before), (other, after))):
            raw = combine(folder/"cache", name, view, i, 1, info["canvas"])
            frame = finish(raw, measure, name, view, i, folder/"cache", [9], settings)[0]
            frames.append(np.asarray(frame))
            px, py = 24+738*col, 100+row*306
            text(sheet, px, py, f"{name}    /    {view}    /    F{i+1}    /    mouth {pose['controls']['mouth']:.3f}", 17)
            crop = on(frame.crop(box)).resize((700,520), Image.Resampling.NEAREST)
            sheet.paste(crop.crop((0,120,700,390)), (px,py+24))
        diff = np.any(frames[0] != frames[1], axis=2)
        changed = int(diff.sum())
        diff[box[1]:box[3],box[0]:box[2]] = False
        key = f"{name}/{view}/{i+1}"
        report[key] = dict(changedPixels=changed, outsideMouth=int(diff.sum()))
        print(key, report[key], flush=True)
    jpg(sheet, out/"review/preflight-lips.jpg")
    save(out/"review/preflight-lips.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    compare(parser.parse_args().out.resolve())

