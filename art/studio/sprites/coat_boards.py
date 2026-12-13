"""Compare finished masters with the previous lossless sprites on the page ground."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from boards import text, jpg, on, GOLD, MUTED, PAGE_DARK as BG
from export import combine, finish, scaled
from job import read, save
from plan import FACINGS, layer_path, project
from playback import Atlas
from single_scene import margins

TARGETS = ((248, 198, 122), (244, 191, 114), (233, 172, 93))
# Fixed 2x body windows relative to the ground socket, in screen pixels.
REHEARSAL_WINDOWS = {
    "side": [(104, -236, 136, -226), (126, -186, 184, -120), (-156, -416, -100, -406)],
    "three_quarter": [(124, -232, 140, -224), (158, -174, 180, -132), (-68, -396, -42, -372)],
}
# The new crest and the longer ear fringe enter the original sample rectangles.
WINDOWS = {
    "side": [*REHEARSAL_WINDOWS["side"][:2], (-156, -414, -100, -406)],
    "three_quarter": [REHEARSAL_WINDOWS["three_quarter"][0], (158, -174, 180, -138),
                      REHEARSAL_WINDOWS["three_quarter"][2]],
}


def proof_settings(config, strength, variant):
    settings = dict(config, restDepth=dict(gold=strength, ivory=strength))
    if variant == "depth":
        settings["innerBloom"] = dict(config["innerBloom"], strength=.26)
        settings["glowDepth"] = dict(config["glowDepth"], strength=.67)
    elif variant != "base":
        raise ValueError("Unknown comparison")
    return settings


def swatches(image, origin, view, scale, windows=WINDOWS):
    colors = []
    for box in windows[view]:
        region = image.crop(tuple(round(origin[i%2] + c*scale/2) for i, c in enumerate(box)))
        pixels = np.asarray(region)
        if pixels[:, :, 3].min() < 245:
            raise ValueError(f"Non-interior window in {view} at {box}")
        colors.append(np.rint(np.median(pixels[:, :, :3], axis=(0, 1))).astype(int).tolist())
    return colors


def colors(values):
    return "    ".join("/".join(map(str, rgb)) for rgb in values)


def place(board, tile, x, y, w, h, bg=BG):
    if tile.width > w or tile.height > h:
        raise ValueError(f"Insufficient room for {tile.size} in {w} by {h}")
    board.paste(on(tile, bg) if tile.mode == "RGBA" else tile,
                (x+(w-tile.width)//2, y+(h-tile.height)//2))


def stack(rows, path):
    board = Image.new("RGB", (max(row.width for row in rows), sum(row.height for row in rows)), BG)
    y = 0
    for row in rows:
        board.paste(row, ((board.width-row.width)//2, y))
        y += row.height
    jpg(board, path)


@lru_cache(maxsize=8)
def sheet_view(refs, view, height):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from surface.outline import trace, VIEWS
    key = "side" if view == "side" else "front"
    path = refs/f"sheet-view-{key}.png"
    im = Image.open(path).convert("RGBA")
    im.putalpha(Image.fromarray(trace(path).astype("uint8") * 255))
    floor, tip, _ = VIEWS["profile" if view == "side" else "front"]
    ratio = height/(floor-tip)
    im = im.crop(im.getbbox())
    return im.resize(tuple(round(n*ratio) for n in im.size), Image.Resampling.LANCZOS)


def registered(pairs, pad=10):
    """Use one tight box for all frames, preserving alignment through field changes."""
    limits = []
    for im, origin in pairs:
        limits.append([x-round(origin[i%2]) for i, x in enumerate(im.getbbox())])
    a, b, c, d = np.asarray(limits).T
    box = (min(a)-pad, min(b)-pad, max(c)+pad, max(d)+pad)
    return [im.crop(tuple(int(x+round(origin[i%2])) for i, x in enumerate(box))) for im, origin in pairs]


def previous_label(atlas, name, index):
    stride = 24//atlas.clips[name]["fps"]
    return "Release 6" if not index % stride else f"R6 held F{index-index%stride+1}"


def previous_cell(atlas, name, view, index):
    fps = atlas.clips[name]["fps"]
    stride = 24//fps
    return atlas.cell(name, view, index//stride), atlas.views[view]["origin"]


class Proof:
    def __init__(self, out, previous, refs):
        self.out, self.refs = out, refs
        self.measure = read(out/"measure.json")
        self.config = read(previous/"halo.json")
        self.old = {n: Atlas(previous, n) for n in (1, 2)}
        self.plan = read(out/"single-scene.json")
        self.tag = "R" if self.plan["rehearsal"] else "1"
        self.windows = REHEARSAL_WINDOWS if self.plan["rehearsal"] else WINDOWS
        self.dest = out/f"proof-{self.tag}"
        self.dest.mkdir(exist_ok=True)

    def origin(self, view, scale):
        return [x*scale/4 for x in self.measure["facings"][view]["origin"]]

    def path(self, name, i, view, scale, strength=1, variant="base"):
        return self.dest/f"{variant}-{name}-{i+1}-{view}-{scale}x-{strength:g}.png"

    def cell(self, *args):
        return Image.open(self.path(*args)).convert("RGBA")

    def process(self, job):
        name, i, view, strength, variant = job
        cache = self.out/"cache"
        size = self.measure["facings"][view]["canvas"]
        cfg = proof_settings(self.config, strength, variant)
        raw = combine(cache, name, view, i, 1, size)
        left, top, right, bottom = raw.getbbox()
        gap = min(left, top, raw.width-right, raw.height-bottom)
        if gap < 8:
            raise ValueError(f"Master margin {gap} at {name} F{i+1} {view}")
        result, stats, bloom = finish(raw, self.measure, name, view, i, cache, [9], cfg)
        medians = {}
        for n in (1, 2):
            frame = scaled(result, 4//n)
            frame.save(self.path(name, i, view, n, strength, variant), compress_level=2)
            if name == "idle" and i == 0:
                medians[n] = swatches(frame, self.origin(view, n), view, n, self.windows)
        return dict(clip=name, frame=i+1, facing=view, strength=strength, variant=variant,
                    rawMargin=gap, geometryMargin=margins(self.measure["frames"][name][i], self.measure)[view],
                    cleanup=stats, bloom=bloom, medians=medians)

    def compare(self):
        rows = []
        for name, i in self.plan["poses"]:
            tiles = []
            for view in FACINGS:
                for n in (2, 1):
                    pair = registered([previous_cell(self.old[n], name, view, i),
                                       (self.cell(name, i, view, n), self.origin(view, n))])
                    baseline = previous_label(self.old[n], name, i)
                    for label, im in zip((baseline, "Run D"), pair):
                        tiles.append((f"{view.replace('_', ' ')}   {n}x   /   {label}", im))
            height = max(im.height for _, im in tiles)
            widths = [max(im.width, 186)+10 for _, im in tiles]
            row = Image.new("RGB", (sum(widths)+32, height+104), BG)
            text(row, 16, 12, f"{name}    /    F{i+1}    /    {round(i*1000/24)} ms", 22, GOLD, True)
            x = 16
            for (label, im), w in zip(tiles, widths):
                text(row, x+w//2, 56, label, 15, MUTED, anchor="mt")
                place(row, im, x, 86, w, height)
                x += w
            jpg(row, self.dest/f"{name}-{i+1}.jpg")
            rows.append(row)
        stack(rows, self.out/f"preflight-{self.tag}.jpg")

    def shade(self):
        rows = []
        for view in FACINGS:
            for scale in (2, 1):
                origin = self.origin(view, scale)
                frames = [self.cell("idle", 0, view, scale, strength) for strength in (0, .5, 1)]
                height = round(origin[1]-frames[2].getbbox()[1])
                ref = sheet_view(self.refs, view, height)
                tiles = [ref, *registered([(im, origin) for im in frames])]
                w, h = max(416, max(im.width for im in tiles)+12), max(im.height for im in tiles)+12
                board = Image.new("RGB", (w*4+32, h+146), BG)
                text(board, 16, 14, f"Idle F1   /   {view.replace('_', ' ')}   /   {scale}x", 22, GOLD, True)
                text(board, board.width-16, 19, "Median RGB    /    lit back     haunch     crown", 17, MUTED, anchor="rt")
                for j, (label, im) in enumerate(zip(("Sheet", "Off", "Half", "Full"), tiles)):
                    x = 16+j*w
                    data = TARGETS if not j else swatches(frames[j-1], origin, view, scale, self.windows)
                    text(board, x+w//2, 58, label, 18, GOLD, True, "mt")
                    # The elevated camera projects the front paws below the ground socket.
                    # Match the horn tip after scaling the drawing to that socket.
                    if j == 0:
                        top = 83 + (h-tiles[-1].height)//2 + tiles[-1].getbbox()[1]
                        place(board, im, x, top, w, im.height)
                    else:
                        place(board, im, x, 83, w, h)
                    prefix = "Side  " if not j else ""
                    text(board, x+w//2, h+96, prefix+colors(data), 16, anchor="mt")
                rows.append(board)
        stack(rows, self.out/f"export-{self.tag}.jpg")

    def glow(self, comparison=False):
        pick = Image.open(self.refs/"glow-b-inner-glow.png").convert("RGB")
        rows = []
        for name, index in self.plan["poses"][5:7]:
            for n in (2, 1):
                variants = ["base", "depth"] if comparison else ["base"]
                labels = ["Glow pick"]
                pair = []
                for view in FACINGS:
                    images = [self.cell(name, index, view, n, 1, k) for k in variants]
                    pair.extend(registered([(im, (0, 0)) for im in images], pad=0))
                    labels.append(view.replace("_", " ")+"   /   R6 settings")
                    if comparison:
                        labels.append(view.replace("_", " ")+"   /   test")
                size = max(im.height for im in pair)
                tiles = [pick.resize((size, size), Image.Resampling.LANCZOS), *pair]
                w = max(im.width for im in tiles)+28
                board = Image.new("RGB", (len(tiles)*w, size+115), BG)
                value = self.measure["frames"][name][index]["controls"]["fur_glow"]
                text(board, 16, 14, f"{name}   /   F{index+1}    /    {n}x    /    fur glow {value:.3f}", 20, GOLD, True)
                if comparison:
                    text(board, board.width-16, 16, "Test    /    inner bloom 0.26    /    depth 0.67", 17, MUTED, anchor="rt")
                for j, (label, tile) in enumerate(zip(labels, tiles)):
                    text(board, j*w+w//2, 58, label, 16, MUTED, anchor="mt")
                    place(board, tile, j*w, 86, w, size)
                rows.append(board)
        stack(rows, self.out/f"glow-{self.tag}.jpg")

    def crest(self):
        """Compare the raised forelock with the thick-coat rehearsal at native 2x."""
        rows = []
        reference = self.out/"rehearsal"
        rehearsal = read(reference/"measure.json")
        for name, i in (("idle", 0), ("emote.cheer", 12), ("evade", 6), ("sig.empathic-steadying", 21)):
            board = Image.new("RGB", (1640, 444), BG)
            text(board, 16, 12, f"{name}    /    F{i+1}    /    2x", 21, GOLD, True)
            text(board, 1624, 16, "Release 6 strengths    /    visible eye mask on Run D", 17, MUTED, anchor="rt")
            for j, view in enumerate(FACINGS):
                old = reference/f"proof-R/base-{name}-{i+1}-{view}-2x-1.png"
                with Image.open(old) as before:
                    for k, (m, sprite) in enumerate(((rehearsal, before), (self.measure, self.cell(name, i, view, 2)))):
                        center = m["frames"][name][i]["sockets"]["head"]
                        x, y = np.rint(np.array(project(center, m["facings"][view], 4))/2).astype(int)
                        tile = sprite.crop((x-197, y-204, x+197, y+146))
                        left = (j*2+k)*410
                        label = ("F2d", "Run D")[k] + "    /    " + view.replace("_", " ")
                        text(board, left+205, 54, label, 17, MUTED, anchor="mt")
                        place(board, tile, left, 84, 410, 350)
            rows.append(board)
        stack(rows, self.out/"crest-1.jpg")

    def lids(self):
        """Center native and enlarged eye crops on the two posed sockets."""
        rows = []
        for name, i in (self.plan["poses"][j] for j in (1, 6, 4)):
            frame = self.measure["frames"][name][i]
            board = Image.new("RGB", (1560, 460), BG)
            text(board, 20, 15, f"{name}    /    F{i+1}    /    closed lids", 22, GOLD, True)
            finish_label = "Release 6 + visible eyes" if self.measure.get("eyeMask") else "Release 6"
            text(board, 1540, 19, f"Fur glow {frame['controls']['fur_glow']:.3f}    /    {finish_label}",
                 17, MUTED, anchor="rt")
            for j, view in enumerate(FACINGS):
                camera = self.measure["facings"][view]
                eyes = [project(frame["sockets"][k], camera, 4) for k in ("eye_l", "eye_r")]
                x, y = np.rint(np.mean(eyes, axis=0)/2).astype(int)
                tile = self.cell(name, i, view, 2).crop((x-124, y-90, x+124, y+90))
                for k, factor in enumerate((1, 2)):
                    left = j*780+12+k*258
                    label = view.replace("_", " ") + ("   /   2x" if k == 0 else "   /   2x at 200%")
                    text(board, left, 58, label, 16, MUTED)
                    size = (248*factor, 180*factor)
                    place(board, tile.resize(size, Image.Resampling.NEAREST), left, 85, size[0], 360)
            rows.append(board)
        stack(rows, self.out/f"lids-{self.tag}.jpg")

    def build(self, jobs, available=False, comparison=False):
        tasks = [(k, i, v, 1, "base") for k, i in self.plan["poses"]+self.plan["trial"] for v in FACINGS]
        tasks += [("idle", 0, v, s, "base") for v in FACINGS for s in (0, .5)]
        if comparison:
            tasks += [(k, i, v, 1, "depth") for k, i in self.plan["poses"][5:7] for v in FACINGS]
        tasks = list(dict.fromkeys(tasks))
        if available:
            def ready(task):
                k, i, v, strength, variant = task
                return layer_path(self.out/"stable", k, v, i, 1).with_suffix(".json").exists()
            tasks = [t for t in tasks if ready(t) and not self.record_path(t).exists()]
        with ThreadPoolExecutor(jobs) as pool:
            for task, row in zip(tasks, pool.map(self.process, tasks)):
                save(self.record_path(task), row)
        results = [read(p) for p in sorted(self.dest.glob("frame-*.json"))]
        save(self.dest/"numbers.json", dict(windows=self.windows, target=TARGETS, results=results))
        if not available:
            self.compare()
            self.shade()
            self.glow(comparison)
            self.lids()
            if not self.plan["rehearsal"] and (self.out/"rehearsal/proof-R").exists():
                self.crest()

    def record_path(self, task):
        name, i, view, strength, variant = task
        return self.dest/f"frame-{variant}-{name}-{i+1}-{view}-{strength:g}.json"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("previous", type=Path)
    p.add_argument("refs", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--available", action="store_true")
    p.add_argument("--glow-test", action="store_true", help="Compare reduced scatter and deeper shading")
    a = p.parse_args()
    Proof(a.out, a.previous, a.refs).build(a.jobs, a.available, a.glow_test)
