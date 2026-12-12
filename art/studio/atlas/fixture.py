"""Generate deterministic render substitutes. No production artwork is used."""
import argparse
from contextlib import nullcontext
from concurrent.futures import ProcessPoolExecutor
import json
from math import cos, sin, tau
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

LOOPS = ("idle", "move", "guard", "held")
COUNTS = dict(idle=60, move=32, guard=32, held=32, hurt=16, evade=20,
              displaced=20, faint=28)
COUNTS.update({"act.light": 22, "act.heavy": 30, "sig.pulse": 28, "sig.flare": 32})
SOCKETS = ["ground", "head", "eye_l", "eye_r", "emitter", "status", "carry"]


def probe(name, side, phase, seed):
    """A bobbing survey drone with asymmetric fins, seven fiducials and a beacon."""
    im = Image.new("RGBA", (1400, 1200))
    d = ImageDraw.Draw(im)
    wave = sin(tau * phase * (2 if name in ("move", "sig.flare") else 1))
    push = sin(phase * tau / 2) ** 2
    x = 700 + round(65 * wave if name in LOOPS else 130 * push)
    y = 620 + round(56 * cos(phase * tau))
    if name == "guard":
        y += 80
    elif name == "held":
        x = 700
    elif name == "faint":
        y += round(160 * phase)
    elif name in ("evade", "move"):
        y -= round(104 * push)
    else:
        y -= round(75 * push)
    face = 126 if side else 46
    points = dict(ground=[700, 1100], head=[x, y-178],
                  eye_l=[x+face-77, y-38], eye_r=[x+face+77, y-38],
                  emitter=[x+365, y+65], status=[x-60, y-360], carry=[x-80, y+222])
    ink, steel, shell, gold = "#203552", "#6892ae", "#c5e6f2", "#ffbd59"

    def oval(cx, cy, rx, ry, fill):
        d.ellipse((cx-rx, cy-ry, cx+rx, cy+ry), fill)

    for s in (-1, 1):
        lift = int(65 * wave) * s
        wing = [(x+s*140, y+126), (x+s*430, y-135+lift), (x+s*320, y+120+lift)]
        d.polygon(wing, steel)
        d.line(wing, shell, 16)
    d.line([points["head"], points["status"]], steel, 18)
    oval(*points["status"], 30+round(10*push), 30+round(10*push), gold)
    oval(x, y, 316, 245, ink)
    oval(x, y-16, 300, 222, steel)
    oval(x, y-50, 284, 190, shell)
    oval(x+face, y-38, 179, 112, ink)
    for key in ("eye_l", "eye_r"):
        oval(*points[key], 30, 51, "#93d5ff")
    for key in ("carry", "emitter"):
        oval(*points[key], 46, 46, ink)
        oval(*points[key], 32, 32, gold)
    if name.startswith(("sig.", "act.")):
        radius = int(50+95*push)
        oval(*points["emitter"], radius, radius, (255, 204, 130, 175))
    for cx, cy in points.values():
        oval(cx, cy, 18, 18, ink)
        oval(cx, cy, 11, 11, "#fff6d8")
    # Extend edge color under a soft alpha fringe without a black matte.
    bounds = im.getbbox()
    tile = im.crop(bounds)
    rgb = tile.convert("RGB")
    alpha = tile.getchannel("A")
    fringe = rgb.resize((rgb.width//3, rgb.height//3)).filter(ImageFilter.MaxFilter(7))
    rgb.paste(fringe.resize(tile.size), mask=alpha.point(lambda v: 0 if v else 255))
    # Soften internal color transitions like the outer silhouette before adding grain.
    rgb = rgb.filter(ImageFilter.GaussianBlur(5))
    noise = np.random.default_rng(seed).integers(-3, 4, alpha.size[::-1], dtype=np.int16)
    data = np.clip(np.asarray(rgb) + noise[:, :, None], 0, 255).astype(np.uint8)
    tile = Image.fromarray(data)
    tile.putalpha(alpha)
    im.paste(tile, bounds)
    im.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(2.4)))
    return im, points


def render(args):
    root, name, facing, count, tiny = args
    folder = root / name / facing
    folder.mkdir(parents=True, exist_ok=True)
    tracks = {s: [] for s in SOCKETS}
    for i in range(count):
        if tiny:
            im = Image.new("RGBA", (48, 40))
            x = [4, 12, 20, 4, 4][i]
            if i != 3:
                draw = ImageDraw.Draw(im)
                draw.rectangle((x, 8, x+15, 23), "#1077ee")
                draw.rectangle((x, 4, x+3, 7), (255, 255, 255, 1))
            points = {s: [x+2*j+0.25, 8+j] for j, s in enumerate(SOCKETS)}
            points["ground"] = [24, 32]
        else:
            phase = i / (count if name in LOOPS else count-1)
            im, points = probe(name, facing == "side", phase, i)
        for key in tracks:
            tracks[key].append(points[key])
        im.save(folder / f"{i:04}.png", compress_level=1)
    return name, facing, tracks


def generate(root, tiny=False, jobs=None):
    canvas, origin = ([48, 40], [24, 32]) if tiny else ([1400, 1200], [700, 1100])
    facings = {key: dict(canvas=canvas, origin=origin, azimuthDeg=az,
                         elevationDeg=el, faces="right")
               for key, az, el in [("side", 90, 5), ("three_quarter", 40, 15)]}
    clips = {}
    counts = {"idle": 5, "act.light": 5, "faint": 5} if tiny else COUNTS
    tasks = []
    for name, count in counts.items():
        fps = 12 if name in LOOPS else 24
        duration = round(count * 1000 / fps, 3)
        labels = ("beat",) if name in LOOPS else ("emit", "recover")
        if name in ("faint", "hurt", "displaced", "evade"):
            labels = ("down" if name == "faint" else "impact",)
        events = [dict(name=s, timeMs=round(t*duration)) for s, t in zip(labels, (.38, .76))]
        travel = dict(distanceM=.45, fromMs=120, toMs=430) if name == "act.heavy" else None
        clips[name] = dict(loop=name in LOOPS, fps=fps, frameCount=count,
                           durationMs=duration, events=events, travel=travel, sockets={})
        tasks.extend((root, name, f, count, tiny) for f in facings)
    with ProcessPoolExecutor(jobs) if not tiny else nullcontext() as pool:
        for name, facing, tracks in (pool.map if pool else map)(render, tasks):
            clips[name]["sockets"][facing] = tracks
            print(name, facing, flush=True)
    manifest = dict(format="xalians-sprite-frames-v1", species="hypnopet",
                    assetVersion="0.1.0", look="synthetic-probe", finish="standard",
                    masterScale=4, pixelsPerMeter=1600, facings=facings, sockets=SOCKETS, clips=clips)
    (root / "frames.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--tiny", action="store_true")
    parser.add_argument("--jobs", type=int)
    args = parser.parse_args()
    generate(args.folder, args.tiny, args.jobs)
