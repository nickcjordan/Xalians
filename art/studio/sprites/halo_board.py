"""Compare real emission, strength options and rest aura without changing product settings."""
import argparse
from pathlib import Path
from PIL import Image

from boards import on, text, jpg, extent, DARK, LIGHT, GRAY, INK, GOLD
from export import combine, clean, scaled, LINEAR, islands
from halo import check_horn, composite, validate, blur
from job import read, save
from journal import records
from plan import layer_path, layer_samples, FACINGS, GLOW_POSES
from sparkle import limit, eye_regions
from emission import read_horn
from scipy.ndimage import distance_transform_edt
import numpy as np


def panel(raw, glow, ref, label, scale, master):
    a, b = [scaled(im, master//scale) for im in (raw, glow)]
    if islands(b)[1]:
        raise ValueError(f"Detached glow at {label} {scale}x")
    box = extent([a, b], 6*scale)
    a, b = a.crop(box), b.crop(box)
    w, h = a.size
    board = Image.new("RGB", (7*(w+5)+28, h+91), INK)
    text(board, 16, 12, label, 20, bold=True)
    text(board, board.width-16, 13, f"{scale}x    /    glow proof", 18, GOLD, True, "rt")
    for i, name in enumerate(["Reference", "Dark", "Gray", "Light"]):
        if not i:
            pic = ref.copy()
            pic.thumbnail((w, h), Image.Resampling.LANCZOS)
            board.paste(pic, (16+(w-pic.width)//2, 74+(h-pic.height)//2))
            text(board, 16, 45, name, 16)
            continue
        for j, frame in enumerate([a, b]):
            x = 16+(2*i-1+j)*(w+5)
            text(board, x, 45, name + ("    /    halo" if j else "    /    source"), 16, GOLD if j else "#faf8f4")
            board.paste(on(frame, [DARK, GRAY, LIGHT][i-1]), (x, 74))
    return board


HORN = {"sig.chromatic-horn-trance": [19, 23, 27], "sig.empathic-steadying": [20]}
RECHECK = {"sig.empathic-steadying": [20], "act.heavy": [15], "sig.chromatic-horn-trance": [23]}


def glow_rows(measure, settings, layers, poses, pass_a=False):
    for name, ids in poses.items():
        for requested in ids:
            index = requested - requested % 2 if pass_a else requested
            weights = layer_samples(settings, index, layers)
            for view in FACINGS:
                yield dict(clip=name, index=index, requested=requested, facing=view,
                           samples=sum(weights), weights=weights,
                           controls=measure["frames"][name][index]["controls"])


def alpha_bands(raw, comp, scale, paths, weights, cfg=None, strength=1):
    """Measure exterior alpha in 5 mm bands, both overall and near visible horn."""
    a, b = [np.asarray(im.getchannel("A")) for im in (raw, comp)]
    def profile(mask, alpha=b):
        d = distance_transform_edt(~mask) / (.4 * scale)
        result = []
        for lo in range(0, 25, 5):
            band = alpha[(a == 0) & (d > lo) & (d <= lo+5)]
            result.append(round(float(np.percentile(band, 95)), 1) if band.size else None)
        return result
    horn = sum(read_horn(p, raw.size).astype(np.float32)*w for p, w in zip(paths, weights, strict=True))
    mask = horn / sum(weights)
    result = dict(body=profile(a >= 128), nearHorn=profile(mask >= .5))
    if cfg:
        target = cfg["hornBloom"]
        alpha = strength * blur(mask, target, scale*.4, round(cfg["reachMm"]*scale*.4))
        cap = target["maxAlpha"] * (strength if target.get("core") else 1)
        alpha = np.minimum(alpha*cfg["alphaGain"], cap)
        result["hornOnly"] = profile(mask >= .5, np.rint(alpha*255))
    return result


def strengths(raw, variants, label, scale, master):
    frames = [scaled(im, master//scale) for im in [raw, *variants]]
    box = extent(frames, 6*scale)
    frames = [im.crop(box) for im in frames]
    w, h = frames[0].size
    board = Image.new("RGB", (4*(w+5)+27, 3*(h+37)+44), INK)
    text(board, 16, 12, f"{label}    /    {scale}x", 18, bold=True)
    for i, (bg, theme) in enumerate([(DARK, "Dark"), (GRAY, "Gray"), (LIGHT, "Light")]):
        for j, (im, caption) in enumerate(zip(frames, ("Source", "0.6", "1.0", "1.5"))):
            x, y = 16+j*(w+5), 40+i*(h+37)
            text(board, x, y, f"{theme}    /    {caption}", 16, GOLD if j == 2 else "#faf8f4")
            board.paste(on(im, bg), (x, y+25))
    return board


def build(out, reference, number, settings, layers=None, aura=.55, horn=False, recheck=False, pass_a=False):
    config = validate(dict(read(settings), enabled=True))
    measure = read(out/"measure.json")
    master = measure["scale"]
    dest = out/"review"
    stem = ("horn-bloom-" if horn else "halo-") + str(number)
    poses = HORN if horn else RECHECK if recheck else GLOW_POSES
    if horn:
        folder = out/"horn-proof"
        layers = 1
        rows = glow_rows(measure, dict(samples=3), 1, poses)
    elif layers:
        folder = out/"cache"
        rows = glow_rows(measure, read(folder/"settings.json"), layers, poses, pass_a)
    else:
        if recheck:
            raise ValueError("Specify --layers for the production recheck")
        config["hornBloom"] = {"enabled": False}
        folder = out/"proof"
        rows = records(folder/"times.jsonl")
    info = {}
    panels, choices = [], []
    with Image.open(reference) as im:
        ref = im.convert("RGB")
    for row in rows:
        name, view, index = row["clip"], row["facing"], row["index"]
        key = f"{name}-{index+1}-{view}"
        if key in info:
            continue
        weights = row.get("weights", [1])
        source = folder
        if recheck and layers == 1 and index % 2:
            source = out / "gain-proof"
            weights = [3]
            row["samples"] = 3
        paths = [layer_path(source, name, view, index, i+1) for i in range(len(weights))]
        raw, _ = clean(combine(source, name, view, index, len(paths), measure["facings"][view]["canvas"],
                               weights), master)
        protected = ()
        if "sparkleClamp" in config:
            cfg = config["sparkleClamp"]
            protected = eye_regions(measure["frames"][name][index], measure["facings"][view], master, cfg)
            raw = limit(raw, LINEAR, cfg, protected=protected)
        idle = name == "idle"
        if idle:
            exact, bypass = composite(raw, paths, row["controls"], master, dict(config, restAura=0), LINEAR)
            if bypass or exact.tobytes() != raw.tobytes():
                raise ValueError("Rest frame changed with restAura zero")
            if not layers:
                info[key] = dict(identical=True)
                continue
        active = dict(config, restAura=aura) if idle else config
        comp, stats = composite(raw, paths, row["controls"], master, active, LINEAR, weights, protected)
        if not stats or (not idle and stats["peakEmit"] <= 0):
            raise ValueError(f"No emission in {key}")
        check_horn(name, row["controls"], active, stats)
        comp, stats["cleanup"] = clean(comp, master)
        if config.get("hornBloom", {}).get("enabled"):
            settings_for_bands = config if stats.get("hornHue") else None
            stats["alphaP95"] = alpha_bands(raw, comp, master, paths, weights, settings_for_bands,
                                              min(1, row["controls"]["horn_glow"]))
        stats.update(samples=row["samples"], index=index, weights=weights)
        info[key] = stats
        label = (f"{name}    /    {view}    /    index {index} (F{index+1})    /    {index/24:.3f} s"
                 f"    /    phase {row['controls']['horn_phase']:.2f}    /    {row['samples']} spp")
        if idle:
            label += f"    /    restAura {aura}"
            stats["identicalWithoutAura"] = True
        if layers and not (horn or recheck) and (name, row['requested']) in {("sig.empathic-steadying", 20), ("sig.chromatic-horn-trance", 23)}:
            variants = []
            for amount in (.6, 1, 1.5):
                preset = dict(config, weights=[v*amount for v in config["weights"]])
                variant = composite(raw, paths, row["controls"], master, preset, LINEAR, weights, protected)[0]
                variants.append(clean(variant, master)[0])
            for scale in (1, 2):
                tile = strengths(raw, variants, label, scale, master)
                jpg(tile, dest/stem/f"strength-{key}-{scale}x.jpg")
                choices.append(tile)
        for scale in (1, 2):
            tile = panel(raw, comp, ref, label, scale, master)
            jpg(tile, dest/stem/f"{key}-{scale}x.jpg")
            panels.append(tile)
    if len(panels) != (4*sum(map(len, poses.values())) if layers else 16) or (not layers and any(f"idle-1-{v}" not in info for v in FACINGS)):
        raise ValueError("Incomplete glow comparisons")
    if layers and not (horn or recheck) and len(choices) != 8:
        raise ValueError("Incomplete strength comparisons")
    panels.extend(choices)
    sheet = Image.new("RGB", (max(p.width for p in panels), sum(p.height for p in panels)), INK)
    y = 0
    for p in panels:
        sheet.paste(p, ((sheet.width-p.width)//2, y))
        y += p.height
    jpg(sheet, dest/f"{stem}.jpg")
    save(dest/f"{stem}.json", dict(settings=config, checks=info))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("number")
    p.add_argument("--layers", type=int, help="Read the nine real poses and rest pose from the render cache")
    p.add_argument("--settings", type=Path, default=Path(__file__).with_name("halo.json"))
    p.add_argument("--aura", type=float, default=.55, help="Test strength for idle only")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--horn-proof", action="store_true", help="Inspect the real horn coverage renders")
    mode.add_argument("--recheck", action="store_true", help="Compare three production glow poses")
    p.add_argument("--pass-a", action="store_true", help="Use the nearest earlier even index")
    a = p.parse_args()
    build(a.out, a.reference, a.number, a.settings, a.layers, a.aura, a.horn_proof, a.recheck, a.pass_a)
