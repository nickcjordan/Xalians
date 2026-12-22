"""Reconstruct game cells and timed WebPs exclusively from the shipped atlas pages."""
from functools import lru_cache
from PIL import Image, _webp
import numpy as np

from boards import DARK, LIGHT, PAGE_DARK, PAGE_LIGHT, GOLD, INK, PAPER, text, on
from job import read
from plan import FACINGS


class Atlas:
    def __init__(self, out, scale):
        self.single = (out/"single-scene.json").exists()
        self.matte = self.single and "matteReference" in read(out/"single-scene.json")
        self.title = "Run E" if self.matte else "Run D"
        self.previous = "Release 8" if self.matte else "Release 6"
        self.dark, self.light = (PAGE_DARK, PAGE_LIGHT) if self.single else (DARK, LIGHT)
        self.folder = out / "atlas" / f"{scale}x"
        self.manifest = read(self.folder / "atlas.json")
        self.views = self.manifest["facings"]
        self.clips = self.manifest["clips"]
        self.pages = self.manifest["pages"]
        self.scale = scale

    @lru_cache(maxsize=3)
    def page(self, number):
        with Image.open(self.folder / self.pages[number]["file"]) as page:
            return page.convert("RGBA")

    def cell(self, name, view, index):
        clip = self.clips[name]
        tile = clip["facings"][view]["frames"][index]
        p, x, y, w, h, dx, dy = tile
        im = Image.new("RGBA", self.views[view]["cell"])
        if p >= 0:
            im.paste(self.page(p).crop((x, y, x+w, y+h)), (dx, dy))
        return im


def intervals(clip):
    times = [round(i*1000/clip["fps"]) for i in range(clip["frameCount"])] + [clip["durationMs"]]
    delays = [b-a for a, b in zip(times, times[1:])]
    if min(delays) <= 0:
        raise ValueError(f"Invalid final sample duration {delays}")
    return delays


def stage_sequence(clips, excerpts=False):
    shots = [key for key, clip in clips.items() if not clip["loop"]]
    order = []
    intro = 333 if "move" in clips else 1000
    gap = 83 if "move" in clips else 450

    def add(name, limit=None, first=0):
        for i, length in enumerate(intervals(clips[name])[first:], first):
            if limit is not None:
                length = min(length, limit)
                limit -= length
            order.append((name, i, length))
            if limit == 0:
                break

    add("idle", intro)
    for name in shots:
        if excerpts:
            clip = clips[name]
            markers = {m["name"]:m["timeMs"] for m in clip["markers"]}
            center = next((markers[k] for k in ("apex", "peak", "emit", "impact", "clear", "down")
                           if k in markers), clip["durationMs"]//2)
            start = max(0, min(center-380, clip["durationMs"]-760))
            add(name, 760, int(start*clip["fps"]/1000))
        else:
            add(name)
        add("idle", gap)
    if "guard" in clips:
        add("guard")
    if "move" in clips:
        for _ in range(3):
            add("move")
    if "move" not in clips:
        order *= max(1, round(12000 / sum(x[2] for x in order)))
    return order


def animate(path, frames, durations):
    # Pillow 12's high-level writer materializes the whole sequence. Feed libwebp
    # one RGB frame at a time to keep 24 fps stage reels below the laptop's RAM budget.
    encoder = None
    clock = 0
    for frame, delay in zip(frames, durations, strict=True):
        if encoder is None:
            encoder = _webp.WebPAnimEncoder(frame.size, 0, 0, False, 9, 17, False, False)
        encoder.add(frame.convert("RGBA").getim(), clock, True, 75, 100, 2)
        clock += delay
    encoder.add(None, clock, True, 75, 100, 0)
    tmp = path.with_suffix(".part.webp")
    tmp.write_bytes(encoder.assemble(b"", b"", b""))
    with Image.open(tmp) as check:
        total = 0
        for i in range(check.n_frames):
            check.seek(i)
            check.load()
            total += check.info["duration"]
        if total != sum(durations):
            raise ValueError(f"Wrong duration for {path}: {total}")
    tmp.replace(path)


def animations(atlas, dest):
    for name, clip in atlas.clips.items():
        for view in FACINGS:
            frames = (on(atlas.cell(name, view, i), atlas.dark) for i in range(clip["frameCount"]))
            animate(dest / f"anim-{name}-{view}.webp", frames, intervals(clip))
    sequence = stage_sequence(atlas.clips)
    width = sum(view["cell"][0] for view in atlas.views.values())
    height = max(view["cell"][1] for view in atlas.views.values())

    def stage():
        for name, index, _ in sequence:
            image = Image.new("RGB", (width, height+54), INK)
            x = 0
            for view in FACINGS:
                cel = on(atlas.cell(name, view, index), atlas.dark)
                image.paste(cel, (x, 54))
                x += cel.width
            text(image, 22, 15, "HYPNOPET", 21, GOLD, True)
            text(image, width-22, 15, name, 21, PAPER, True, "rt")
            yield image

    if atlas.single:
        animate(dest / "stage-full.webp", stage(), [ms for _, _, ms in sequence])
        sequence = stage_sequence(atlas.clips, excerpts=True)
    animate(dest / "stage.webp", stage(), [ms for _, _, ms in sequence])


def difference(a, b, bg=DARK):
    """Mean absolute difference of the two displayed dark-background cells, 0 to 255."""
    return float(np.abs(np.asarray(on(a, bg), np.int16) - np.asarray(on(b, bg), np.int16)).mean())
