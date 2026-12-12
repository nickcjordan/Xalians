"""Compare depth strengths on the untouched, weighted 12 fps first production export."""
import argparse
from pathlib import Path
import time

import numpy as np
from PIL import Image

from boards import INK, GOLD, MUTED, text, jpg, extent, on
from depth import apply_depth, depth_mask
from export import LINEAR, scaled
from job import read, save
from plan import layer_path, FACINGS
from sparkle import eye_regions

DARK, LIGHT = (27, 34, 51), (246, 243, 236)
STEADY, HEAVY = "sig.empathic-steadying", "act.heavy"
STRENGTHS = {"Current": 0, "Light": .20, "Medium": .39, "Strong": .56}


def quartiles(image):
    rgba = np.asarray(image)
    r, g, b, a = np.moveaxis(rgba.astype(np.float32), 2, 0)
    # In the 15 to 60 degree sector, red is maximum and blue is minimum.
    gold = (a > 200) & (r > .45*255) & (r-b > .38*r) & (g-b >= .25*(r-b)) & (g <= r)
    values = np.percentile(rgba[gold, :3], [5, 25, 50, 75, 95], axis=0).T
    return dict(count=int(gold.sum()), rgb=np.rint(values).astype(int).tolist())


def compare(out, data, key, strengths, times):
    name, i, view = key
    if i%2 or data["scale"] != 4:
        raise ValueError("Expected 4x masters from Pass A")
    frame = data["frames"][name][i]
    control = frame["controls"]["fur_glow"]
    with Image.open(out/"frames"/name/view/f"{i//2:04}.png") as im:
        raw = im.convert("RGBA")
    paths = [layer_path(out/"cache", name, view, i, layer) for layer in (1, 2)]
    eyes = eye_regions(frame, data["facings"][view], 4, read(out/"halo.json")["sparkleClamp"])
    start = time.perf_counter()
    mask = depth_mask(raw, paths, [3,6], 4, control, eyes)
    cost = time.perf_counter() - start
    results = {}
    for label, strength in strengths.items():
        start = time.perf_counter()
        result = apply_depth(raw, mask, strength, LINEAR, 16 if label == "Corrected" else 0)
        if strength and control > 1:
            times.append(cost + time.perf_counter() - start)
        if control <= 1 and result.tobytes() != raw.tobytes():
            raise ValueError("Rest changed")
        if result.getchannel("A").tobytes() != raw.getchannel("A").tobytes():
            raise ValueError("Silhouette changed")
        results[label] = result
    return results

WIDTH = 2304


def comparisons(title, pictures, ref, pick):
    big = {k: scaled(v, 2) for k,v in pictures.items()}
    small = {k: scaled(v, 4) for k,v in pictures.items()}
    a, b = extent(big.values(), 10), extent(small.values(), 5)
    height = a[3]-a[1]
    per = (WIDTH-630)//2
    output = Image.new("RGB", (WIDTH, 2*(height+60)+66), INK)
    text(output, 28, 16, title, 24, bold=True)
    text(output, WIDTH-28, 19, "GLOW DEPTH    /    9 samples    /    2x + 1x", 19, GOLD, True, "rt")
    for row, pair in enumerate((("Current","Light"), ("Medium","Strong"))):
        y = 94 + row*(height+60)
        pic = ref.copy()
        pic.thumbnail((566, height), Image.Resampling.LANCZOS)
        output.paste(pic, ((600-pic.width)//2, y+(height-pic.height)//2))
        text(output, 28, y-30, "Glow reference", 18)
        for col, label in enumerate(pair):
            x = 610 + per*col
            caption = label + f"    /    {STRENGTHS[label]:.2f}" + ("    /    recommended" if pick == label else "")
            text(output, x, y-30, caption, 18, GOLD if label == pick else "#faf8f4", True)
            large, little = big[label].crop(a), small[label].crop(b)
            if large.width+little.width+12 > per:
                raise ValueError("Exceeded sheet width")
            output.paste(on(large, DARK), (x, y))
            output.paste(on(little, DARK), (x+large.width+6, y+height-little.height))
    return output


def crops(samples, pick):
    board = Image.new("RGB", (WIDTH, 532), INK)
    text(board, 28, 14, f"Steadying    /    F21    /    native 2x detail    /    Current and {pick}", 23, bold=True)
    # Coordinates on the unchanged 2x field, in ear, shoulder and haunch order.
    regions = [[(466,352), (344,423), (467,542)], [(555,369), (394,417), (508,521)]]
    for row, (view, centers) in enumerate(zip(FACINGS, regions)):
        y = 87 + row*227
        for j, ((x0,y0), part) in enumerate(zip(centers, ("Ear","Shoulder","Haunch"))):
            x = 30 + 562*j
            for k, label in enumerate(("Current", pick)):
                im = samples[view][label]
                tile = im.crop((x0-134,y0-88,x0+134,y0+88))
                board.paste(on(tile,DARK),(x+k*274,y))
                text(board, x+k*274, y-27, f"{part}    /    {label}",17,GOLD if k else "#faf8f4")
        text(board, 1770, y+60, view, 24, GOLD, True)
        text(board, 1770, y+98, "2x    /    native pixels", 18, MUTED)
    return board


def ramp(out, data, view, pick, times):
    seq = data["frames"][STEADY]
    peak = max(range(0,len(seq),2), key=lambda i:seq[i]["controls"]["fur_glow"])
    tiles, info = [], {}
    for i in range(0,peak+1,2):
        control = seq[i]["controls"]["fur_glow"]
        variants = compare(out, data, (STEADY, i, view), {"Current":0, pick:STRENGTHS[pick]}, times)
        base, trial = [scaled(im, 4) for im in variants.values()]
        diff = np.asarray(on(base,DARK), dtype=np.int16)-np.asarray(on(trial,DARK), dtype=np.int16)
        info[i+1] = dict(level=round(control,4), delta=round(float(np.abs(diff).mean()),4))
        tiles.append((f"F{i+1}    /    {control:.3f}", trial))
    box = extent([t[1] for t in tiles], 6)
    w, h = box[2]-box[0], box[3]-box[1]
    per = (WIDTH-48)//6
    if w > per:
        raise ValueError("Strip too wide")
    board = Image.new("RGB", (WIDTH, 2*(h+52)+60), INK)
    text(board, 28, 16, f"{pick}    /    {view}    /    Rest to peak    /    1x    /    every exported frame at 12 fps", 23, bold=True)
    for j, (title, im) in enumerate(tiles):
        x, y = 24 + (j%6)*per, 88 + (j//6)*(h+52)
        text(board,x,y-27,title,17,GOLD if j==len(tiles)-1 else "#faf8f4")
        board.paste(on(im.crop(box), DARK), (x,y))
    return board, info


def light_panel(samples, pick):
    output = Image.new("RGB", (WIDTH, 755), INK)
    text(output, 28, 14, f"{pick}    /    F21    /    Steadying on light    /    2x + 1x", 23, bold=True)
    for i, view in enumerate(FACINGS):
        x = 165 + 1090*i
        big, small = samples[view][pick], samples[view]["light"]
        a,b = [im.crop(extent([im], 7)) for im in (big,small)]
        text(output,x,63,view,18,GOLD,True)
        output.paste(on(a,LIGHT), (x,96))
        output.paste(on(b,LIGHT), (x+a.width+12,96+a.height-b.height))
    return output


def footer(rows, cost):
    output = Image.new("RGB", (WIDTH, 848), INK)
    text(output, 28, 22, "Hue-selected gold    /    4x export    /    P5, P25, P50, P75, P95", 24, bold=True)
    for x,label in zip([28,530,950,1370,1790],["Pose and strength","Red","Green","Blue","Selected pixels"]):
        text(output,x,72,label,19,GOLD,True)
    for n, (label, item) in enumerate(rows.items()):
        y = 109+n*33
        color = GOLD if label.endswith("Strong") or not n else "#faf8f4"
        text(output,28,y,label,18,color)
        for x, row in zip([530,950,1370],item["rgb"]):
            text(output,x,y,"   /   ".join(map(str,row)),18,color)
        text(output,1790,y,f"{item['count']:,}",18,color)
    for j, line in enumerate([
        "Selection uses 15 to 60 degrees of hue, saturation above 0.38, value above 0.45 and alpha above 200. The glow reference uses its native resolution.",
        "Form comes from the coat shader's emitted green. No linear Combined or unlit pass exists in the masters. The display PNG clips some highlights.",
        "Divide by the shader pulse of 0.947 times (1 minus (1 minus normalized glow) to the power 1.9). Normalized glow runs from 0 at 1 to 1 at 3.",
        "Form uses 76% local signal and 24% direct signal. Two 15 px box passes at 4x. Shadow weight falls from 1 at 0.63 to 0 at 2.08. No per-frame normalization.",
        "Gold selection fades from B/R 0.10 to 0.165. Exclude horn coverage and eye disks. No changes to silhouette alpha. The outer halo keeps its original emission.",
        "Strength scales from zero at coat control 1 to full at 2.7. Multiply the lit interior in linear RGB by retention raised to 1, 0.80 and 2.42, respectively.",
        f"Additional cost per active view including sidecar reads    /    median {cost['median']:.3f} s    /    mean {cost['mean']:.3f} s    /    P95 {cost['p95']:.3f} s    /    one CPU worker",
    ]):
        text(output,28,568+38*j,line,18, MUTED if j<6 else GOLD)
    return output


def build(out, reference, pick):
    data = read(out/"measure.json")
    report = read(out/"export.json")
    if report["stage"] != "A" or set(report["passes"].values()) != {2}:
        raise ValueError("Use a complete nine-sample Pass A export")
    with Image.open(reference) as im:
        ref = im.convert("RGB")
    rows = {"Reference": quartiles(ref.convert("RGBA"))}
    panels, times, samples, ramps = {}, [], {}, {}
    heavy = data["frames"][HEAVY]
    peak = max(range(0,len(heavy),2), key=lambda i:heavy[i]["controls"]["fur_glow"])
    for key in [(STEADY,20,v) for v in FACINGS]+[(HEAVY,peak,FACINGS[1])]:
        name, i, view = key
        label = ("Steadying" if name == STEADY else "Heavy") + f" F{i+1}    /    {view}"
        print(label, flush=True)
        images = compare(out, data, key, STRENGTHS, times)
        for k, image in images.items():
            rows[f"{label}    /    {k}"] = quartiles(image)
        panels[f"{name}-{view}"] = comparisons(label, images, ref, pick)
        if name == STEADY:
            samples[view] = {"Current": scaled(images["Current"],2), pick: scaled(images[pick],2),
                             "light": scaled(images[pick],4)}
    for view in FACINGS:
        panels["ramp-"+view], ramps[view] = ramp(out,data,view,pick,times)
        print(view, list(r["delta"] for r in ramps[view].values()), flush=True)
    panels["light"] = light_panel(samples,pick)
    panels["crops"] = crops(samples,pick)
    cost = dict(median=float(np.median(times)), mean=float(np.mean(times)), p95=float(np.percentile(times,95)))
    panels["table"] = footer(rows,cost)
    folder = out/"review"/"glow-depth-1"
    sheet = Image.new("RGB", (WIDTH,sum(p.height for p in panels.values())), INK)
    y = 0
    for label, panel in panels.items():
        jpg(panel, folder/(label+".jpg"))
        sheet.paste(panel, (0,y))
        y += panel.height
    jpg(sheet,folder.with_suffix(".jpg"))
    save(folder.with_suffix(".json"),dict(pick=pick, strengths=STRENGTHS, measurements=rows,
                                          timings=cost, ramp=ramps, production=False))
    print(sheet.size, cost, flush=True)


def amber_panel(title, images, ref):
    crops = [{k: scaled(im, divisor) for k,im in images.items()} for divisor in (2,4)]
    a,b = [extent(c.values(), 6) for c in crops]
    h = a[3]-a[1]
    output = Image.new("RGB", (WIDTH, 2*(h+60)+66), INK)
    text(output, 28, 16, title, 24, bold=True)
    text(output, WIDTH-28, 19, "AMBER    /    9 samples    /    2x + 1x", 19, GOLD, True, "rt")
    for row, pair in enumerate((("Current","Strong"), ("Corrected","Corrected"))):
        y = 94 + row*(h+60)
        pic = ref.copy()
        pic.thumbnail((566, h), Image.Resampling.LANCZOS)
        output.paste(pic, ((600-pic.width)//2, y+(h-pic.height)//2))
        text(output, 28, y-30, "Glow reference", 18)
        for col, label in enumerate(pair):
            x = 610 + 837*col
            light = row and col
            text(output, x, y-30, label + ("    /    light" if light else "    /    dark"), 18,
                 GOLD if row else "#faf8f4", True)
            large, small = crops[0][label].crop(a), crops[1][label].crop(b)
            if large.width + small.width + 10 > 837:
                raise ValueError("Panel overflow")
            bg = LIGHT if light else DARK
            output.paste(on(large, bg), (x,y))
            output.paste(on(small, bg), (x+large.width+6,y+h-small.height))
    return output


def corrected(out, reference):
    data = read(out/"measure.json")
    report = read(out/"export.json")
    if (report["stage"] != "A" or set(report["passes"].values()) != {2}
            or report["halo"].get("glowDepth", {}).get("strength")):
        raise ValueError("Use the unmodified product 2 export for this comparison")
    with Image.open(reference) as im:
        ref = im.convert("RGB")
    rows = {"Reference": quartiles(ref.convert("RGBA"))}
    panels, times = {}, []
    targets = [(STEADY,20,v) for v in FACINGS]
    for name in (HEAVY,"act.light"):
        seq = data["frames"][name]
        peak = max(range(0,len(seq),2), key=lambda i:seq[i]["controls"]["fur_glow"])
        targets.append((name, peak, FACINGS[1]))
    for name,i,view in targets:
        label = ("Steadying" if name == STEADY else name) + f" F{i+1}    /    {view}"
        images = compare(out, data, (name,i,view), {"Current":0,"Strong":.56,"Corrected":.56}, times)
        strong, fixed = [np.asarray(images[k]) for k in ("Strong","Corrected")]
        for c in (0,2,3):
            if not np.array_equal(strong[:,:,c], fixed[:,:,c]):
                raise ValueError("Only green may change")
        for k, image in images.items():
            rows[f"{label}    /    {k}"] = quartiles(image)
        panels[f"{name}-{view}"] = amber_panel(label, images, ref)
    table = Image.new("RGB", (WIDTH, 730), INK)
    text(table, 28, 22, "4x gold    /    P5, P25, P50, P75, P95    /    hue from corresponding RGB percentiles", 24, bold=True)
    columns = [28,555,950,1350,1740]
    for x, label in zip(columns, ["View","Red","Green","Blue","Hue in degrees"]):
        text(table,x,75,label,19,GOLD,True)
    for i,(label,stats) in enumerate(rows.items()):
        r,g,b = np.array(stats["rgb"])
        hue = (60*(g-b)/(r-b)).round(2).tolist()
        stats["hue"] = hue
        color = GOLD if i==0 or label.endswith("Corrected") else "#faf8f4"
        for x,value in zip(columns,[label]+["   /   ".join(map(str,q)) for q in [r,g,b,hue]]):
            text(table,x,114+i*34,value,18,color)
        if label.endswith("Corrected"):
            print(label, stats, flush=True)
    text(table,28,587,"The comparison uses the same 9-sample masters and the same 0.5 inner bloom throughout. Strong uses depth 0.56. Corrected keeps its red, blue and alpha byte for byte.",18,MUTED)
    text(table,28,627,"The correction removes up to 16 green levels in the midtones and 19.2 in the upper midtones. It fades out below 157 and above 210, reaching zero at 113 and 230.",18,MUTED)
    text(table,28,667,"Dark RGB 27, 34, 51    /    Light RGB 246, 243, 236    /    Gold selection uses hue 15 to 60 degrees, saturation above 0.38, value above 0.45 and alpha above 200.",18,MUTED)
    panels["table"] = table
    folder = out/"review"/"glow-depth-2"
    sheet = Image.new("RGB",(WIDTH,sum(im.height for im in panels.values())),INK)
    y = 0
    for key, panel in panels.items():
        jpg(panel,folder/(key+".jpg"))
        sheet.paste(panel,(0,y))
        y += panel.height
    jpg(sheet,folder.with_suffix(".jpg"))
    save(folder.with_suffix(".json"), dict(strength=.56,amber=16,measurements=rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("--pick", default="Strong", choices=list(STRENGTHS)[1:])
    p.add_argument("--corrected", action="store_true")
    args = p.parse_args()
    if args.corrected:
        corrected(args.out,args.reference)
    else:
        build(args.out,args.reference,args.pick)

