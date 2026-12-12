"""Compare finished v3 sprites from identical masters, with no Blender work."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, gaussian_filter

from boards import DARK, LIGHT, GOLD, INK, extent, jpg, on, text
from emission import read_horn
from export import combine, clean, scaled, LINEAR
from halo import check_horn, composite, validate
from halo_board import alpha_bands
from job import read, save
from plan import layer_path, FACINGS
from sparkle import eye_regions, limit

TRANCE = "sig.chromatic-horn-trance"
STEADY = "sig.empathic-steadying"


def pose(out, measure, name, index, view, settings):
    folder = out / ("gain-proof" if index % 2 else "cache")
    path = layer_path(folder, name, view, index, 1)
    frame = measure["frames"][name][index]
    facing = measure["facings"][view]
    scale = measure["scale"]
    image = combine(folder, name, view, index, 1, facing["canvas"])
    raw = clean(image, scale)[0]
    cfg = settings["sparkleClamp"]
    eyes = eye_regions(frame, facing, scale, cfg)
    raw = limit(raw, LINEAR, cfg, protected=eyes)

    def finish(config):
        im, stats = composite(raw, [path], frame["controls"], scale, config, LINEAR, [3], eyes)
        return clean(im, scale)[0], stats

    return raw, finish, path, eyes, frame["controls"]


def publish(out, stem, panels, info):
    folder = out / "review"
    sheet = Image.new("RGB", (max(im.width for im in panels.values()), sum(im.height for im in panels.values())), INK)
    top = 0
    for key, im in panels.items():
        jpg(im, folder / stem / (key + ".jpg"))
        sheet.paste(im, ((sheet.width-im.width)//2, top))
        top += im.height
    jpg(sheet, folder / (stem+".jpg"))
    save(folder / (stem+".json"), info)


def horn_panel(before, after, label, scale, master):
    a, b = [scaled(im, master//scale) for im in (before, after)]
    box = extent([a,b], 8*scale)
    a, b = a.crop(box), b.crop(box)
    w, h = a.size
    board = Image.new("RGB", (4*(w+5)+28, h+91), INK)
    text(board, 16, 12, label, 18, bold=True)
    text(board, board.width-16, 13, f"{scale}x    /    HORN", 17, GOLD, True, "rt")
    for j, (bg, theme) in enumerate(((DARK, "Dark"), (LIGHT, "Light"))):
        for k, image in enumerate((a,b)):
            x = 16 + (2*j+k)*(w+5)
            text(board, x, 46, theme + ("   /   new" if k else "   /   previous"), 16, GOLD if k else "#faf8f4")
            board.paste(on(image, bg), (x,74))
    return board


def horn(out, old, new):
    measure = read(out / "measure.json")
    master = measure["scale"]
    panels, checks = {}, {}
    for name, index in [(TRANCE, 23), (TRANCE, 12), (STEADY, 20)]:
        for v in FACINGS:
            raw, finish, path, eyes, controls = pose(out, measure, name, index, v, new)
            before, _ = finish(old)
            after, stats = finish(new)
            key = f"{name}-{index+1}-{v}"
            strength = min(1, controls["horn_glow"])
            check_horn(name, controls, new, stats)
            if not stats["hornHue"]:
                raise ValueError(f"No visible horn emission at {key}")
            stats["alphaP95"] = alpha_bands(raw, after, master, [path], [3], new, strength)
            mask = read_horn(path, raw.size) >= .5
            stats["hornGlow"] = strength
            for tag, im in (("source",raw), ("before",before), ("after",after)):
                rgb = np.asarray(im)[mask,:3]
                stats[tag] = dict(clipped=round(float((rgb.max(1)==255).mean()*100),3),
                                  median=np.median(rgb,axis=0).tolist())
            checks[key] = stats
            print(key, round(strength,3), stats["alphaP95"]["hornOnly"], stats["after"], flush=True)
            label = f"{name}    /    F{index+1}    /    {v}    /    phase {controls['horn_phase']:.2f}    /    3 spp"
            for s in (1,2):
                panels[f"{key}-{s}x"] = horn_panel(before, after, label, s, master)
    publish(out, "halo-3", panels, dict(previous=old, settings=new, checks=checks))


def gold_stats(im):
    r, g, b, a = np.moveaxis(np.asarray(im), 2, 0)
    gold = (r > 200) & (b < 140) & (a > 200)
    green = g.astype(np.float32)
    contrast = (green - gaussian_filter(green, 2.5))[binary_erosion(gold, iterations=3)]
    return dict(gold=int(gold.sum()), green=np.percentile(g[gold], [25, 50, 75]).tolist(),
                detail=round(float(np.std(contrast)), 2))


def inner_panel(images, ref, label, scale, master, pick):
    samples = [scaled(im, master//scale) for im in images.values()]
    box = extent(samples, 8*scale)
    w, h = samples[0].crop(box).size
    board = Image.new("RGB", (5*(w+5)+28, h+94), INK)
    text(board, 16, 12, label, 18, bold=True)
    text(board, board.width-16, 13, f"{scale}x    /    INNER BLOOM", 17, GOLD, True, "rt")
    pic = ref.copy()
    pic.thumbnail((w,h), Image.Resampling.LANCZOS)
    text(board, 16, 46, "Reference", 16)
    board.paste(pic, (16+(w-pic.width)//2, 74+(h-pic.height)//2))
    for j, (amount, im) in enumerate(zip(images, samples)):
        x = 16 + (j+1)*(w+5)
        note = "Current" if not amount else f"{amount:.2f}"
        if pick == amount:
            note += "    /    pick"
        text(board, x, 46, note, 16, GOLD if pick == amount else "#faf8f4")
        board.paste(on(im.crop(box), DARK), (x,74))
    return board


def inner(out, new, reference, pick):
    measure = read(out / "measure.json")
    master = measure["scale"]
    with Image.open(reference) as im:
        ref = im.convert("RGB")
    panels, checks = {}, {}
    for name, index, view in [(STEADY,20,v) for v in FACINGS] + [("act.heavy",16,"three_quarter")]:
        raw, finish, _, eyes, controls = pose(out, measure, name, index, view, new)
        key = f"{name}-{index+1}-{view}"
        checks[key], images = {}, {}
        yy, xx = np.ogrid[:raw.height, :raw.width]
        protected = np.logical_or.reduce([(yy-y)**2+(xx-x)**2 <= r*r for x,y,r in eyes])
        for strength in (0, .2, .35, .5):
            cfg = dict(new, innerBloom=dict(new["innerBloom"], strength=strength))
            image, _ = finish(cfg)
            images[strength] = image
            stats = gold_stats(scaled(image, master//2))
            if strength:
                a, b = np.asarray(images[0]), np.asarray(image)
                if not np.array_equal(a[:,:,3], b[:,:,3]) or not np.array_equal(a[protected], b[protected]):
                    raise ValueError("Inner bloom changed alpha or protected eye pixels")
            checks[key][str(strength)] = stats
            print(key, strength, stats, flush=True)
        label = f"{name}    /    F{index+1}    /    {view}    /    fur {controls['fur_glow']:.2f}    /    3 spp"
        for s in (1,2):
            panels[f"{key}-{s}x"] = inner_panel(images, ref, label, s, master, pick)
    publish(out, "inner-bloom-1", panels, dict(settings=new, checks=checks, pick=pick))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("old", type=Path)
    p.add_argument("new", type=Path)
    p.add_argument("--inner", type=Path, help="Reference image for the interior light comparison")
    p.add_argument("--pick", type=float, choices=(.2,.35,.5), default=.35)
    args = p.parse_args()
    if args.inner:
        inner(args.out, validate(read(args.new)), args.inner, args.pick)
    else:
        current = validate(read(args.new))
        if "innerBloom" in current:
            current["innerBloom"]["strength"] = 0
        horn(args.out, validate(read(args.old)), current)

