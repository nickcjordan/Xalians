"""Measure a CPU OIDN pass on actual, sparkle-limited, nine-sample masters."""
import argparse
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, median_filter

from boards import INK, GOLD, text, on, extent, jpg
from denoise import denoise, stable
from depth_board import DARK, LIGHT
from export import combine, finish, scaled
from job import read, save
from plan import FACINGS

PATCH = {"ivory": (235, 430, 267, 498), "gold": (480, 478, 530, 545)}
LABELS = ["Current", "One third", "Two thirds", "Full", "Stable"]
FRAMES = [0, 2, 4]


def patch(im, key, blur=0):
    x, y, r, b = [2*n for n in PATCH[key]]
    data = np.asarray(im.crop((x-32,y-32,r+32,b+32)))
    a = data[32:-32,32:-32,3]
    if a.min() < 254:
        raise ValueError(f"Patch outside the body {key}")
    rgb = data[:,:,:3].astype("f")
    if blur:
        rgb = gaussian_filter(rgb, (blur,blur,0))
    return rgb[32:-32,32:-32]


def metric(images):
    stats = {}
    for key in PATCH:
        errors = []
        for im in images:
            rgb = patch(im, key)
            diff = np.abs(rgb - median_filter(rgb, size=(5,5,1)))
            errors.append(diff.max(2))
        a = np.stack(errors)
        stats[key] = dict(residual=round(float(a.mean()), 3),
                          over25=round(float((a>25).mean())*100, 3))
    for strength in (0,8):
        samples = np.stack([patch(im,"gold",strength) for im in images])
        delta = np.abs(np.diff(samples,axis=0)).mean((1,2,3))
        stats[f"mad{strength}"] = [round(float(v),5) for v in delta] + [round(float(delta.mean()),5)]
    return stats


def gather(out):
    m = read(out/"measure.json")
    cfg = read(out/"halo.json")
    cfg.pop("denoise", None)
    cfg.pop("restDepth", None)
    result, times = {}, []
    for v, i in [("side",j) for j in FRAMES]+[("three_quarter",0)]:
        frame = combine(out/"cache", "idle", v, i, 1, m["facings"][v]["canvas"])
        image = finish(frame, m, "idle", v, i, out/"cache", [9], cfg)[0]
        start = perf_counter()
        best = denoise(image, 2)
        fixed = stable(image, best)
        times.append(round(perf_counter()-start, 3))
        if fixed.getchannel("A").tobytes() != image.getchannel("A").tobytes():
            raise ValueError("Changed alpha")
        if best.getchannel("A").tobytes() != image.getchannel("A").tobytes():
            raise ValueError("Coverage changed")
        if not result and denoise(image, 2).tobytes() != best.tobytes():
            raise ValueError("Denoiser not repeatable")
        result[v, i] = [image, Image.blend(image,best,1/3), Image.blend(image,best,2/3), best, fixed]
        print(v, i, times[-1], flush=True)
    data = {label: metric([result["side",i][k] for i in FRAMES]) for k,label in enumerate(LABELS)}
    print(data, flush=True)
    return result, data, times


def summary(meta):
    return (f'Ivory   {meta["ivory"]["residual"]:.2f}     /     Gold   {meta["gold"]["residual"]:.2f}'
            f'     /     Haunch drift   {meta["mad0"][-1]:.3f}    and    {meta["mad8"][-1]:.3f} blurred')


def build(out):
    result, data, times = gather(out)
    dest = out/"review/grain-2"
    save(dest.with_suffix(".json"), dict(seconds=times, patches2x=PATCH, measures=data))
    eligible = [k for k,s in enumerate(data.values()) if s["mad8"][-1] <= data["Current"]["mad8"][-1]]
    pick = max(eligible)
    if pick != 4:
        raise ValueError("Check temporal stability")
    print("Pick", LABELS[pick], flush=True)
    panels = {}
    for v in FACINGS:
        src = result[v,0]
        large = [scaled(im,2) for im in src]
        small = [scaled(im,4) for im in src]
        a,b = extent(large,8),extent(small,4)
        w,h = a[2]-a[0],a[3]-a[1]
        step = w+small[0].crop(b).width+25
        panel = Image.new("RGB", (step*2+24, (h+96)*3+72), INK)
        text(panel, 16, 15, f"Hypnopet    /    {v}    /    2x + 1x    /    CPU Open Image Denoise",23,bold=True)
        text(panel, 16, 46, f"Master patch residuals and motion MAD in RGB units on the side view.    Mean time incl. stable step {np.mean(times):.2f} s per master with 2 threads.",16,GOLD)
        for k,label in enumerate(LABELS):
            x,y = 16+(k%2)*step, 112+(k//2)*(h+96)
            text(panel,x,y-29,label,20,GOLD,True)
            panel.paste(on(large[k].crop(a),DARK), (x,y))
            tile = small[k].crop(b)
            panel.paste(on(tile,DARK),(x+w+8,y+h-tile.height))
            text(panel,x,y+h+11,summary(data[label]),14)
        x,y = 16+step,112+2*(h+96)
        for line in ("Stable    /    production candidate", "",
                     "Use fine detail from full OIDN.",
                     "Keep broad tones from the original.",
                     "Preserve dark linework, catchlights and translucent strands.",
                     "Compare the last two numbers with Current.",
                     "A smaller blurred difference means less visible drift."):
            text(panel,x,y,line,17,GOLD if y==112+2*(h+96) else "#faf8f4")
            y += 36
        panels[v] = panel
    frames = [scaled(result["side",i][k],2) for k in (0,pick) for i in FRAMES]
    box = extent(frames, 6)
    w,h = box[2]-box[0],box[3]-box[1]
    panel = Image.new("RGB", (3*w+66,2*h+275), INK)
    text(panel, 16, 15, "Idle    /    2x    /    consecutive 12 fps views    /    haunch",22,bold=True)
    for j,k in enumerate((0,pick)):
        y = 100 + j*(h+80)
        s = data[LABELS[k]]
        text(panel,16,y-42,LABELS[k]+"     /     "+summary(s),18,GOLD,True)
        for t,i in enumerate(FRAMES):
            x = 16+t*(w+14)
            panel.paste(on(frames[j*3+t].crop(box),DARK),(x,y))
            text(panel,x,y+h+8,f"F{i+1}    /    {round(i*1000/24)} ms",15)
    text(panel,16,panel.height-45,"Residual = mean maximum channel difference from a 5x5 median. Motion = mean absolute RGB difference, then the same at sigma 8 master px.",15)
    panels["motion"] = panel
    panel = Image.new("RGB", (4*w+84,h+105), INK)
    for j,k in enumerate((0,pick,0,pick)):
        x = 16+j*(w+14)
        tile = frames[3*(j%2)].crop(box)
        panel.paste(on(tile, DARK if j<2 else LIGHT), (x,58))
        text(panel,x,20,LABELS[k],19,GOLD,True)
    text(panel,16,h+75,"2x native    /    neutral composite for filtering    /    alpha and translucent fiber colors identical",16)
    panels["edges"] = panel
    sheet = Image.new("RGB", (max(im.width for im in panels.values()),sum(im.height for im in panels.values())), INK)
    y = 0
    for key, panel in panels.items():
        jpg(panel,dest/(key+".jpg"))
        sheet.paste(panel, ((sheet.width-panel.width)//2,y))
        y += panel.height
    jpg(sheet,dest.with_suffix(".jpg"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    build(p.parse_args().out)

