"""Inspect shipped atlas pixels and rebuild stills, strips, movies and a delivery card."""
import argparse
from statistics import median
import math
from pathlib import Path

from PIL import Image, ImageDraw

from boards import DARK, LIGHT, GRAY, GOLD, INK, MUTED, PAPER, extent, text, on, jpg
from export import islands
from journal import records
from job import read, save
from plan import FACINGS, layer_samples
from playback import Atlas, animations, difference


def reference(sheet, view):
    """Separate the two adjacent drawings along the white gutter on the approved turnaround."""
    if sheet.size != (1983, 793):
        raise ValueError("Expected the approved Hypnopet sheet-turnaround-v2.png")
    boundary = [(766, 100), (765, 379), (822, 533), (824, 653)]
    shape = (boundary + [(1199, 653), (1199, 100)] if view == "side"
             else boundary + [(396, 653), (396, 100)])
    mask = Image.new("1", sheet.size)
    ImageDraw.Draw(mask).polygon(shape, fill=1)
    panel = Image.new("RGB", sheet.size, "white")
    panel.paste(sheet, mask=mask)
    return panel.crop((763 if view == "side" else 398, 109,
                       1199 if view == "side" else 824, 649))


MARKERS = {"ground": "#ffcc70", "status": "#b59afa", "head": "#61dcff",
           "emitter": "#45f6ac", "carry": "#ff788a", "eye_l": "#15f2f2", "eye_r": "#ff8afb"}


def socket_poses(atlas):
    # Use the same raised-head pose at 12 and 24 fps.
    key = "act.light" if "act.light" in atlas.clips else "hurt"
    clip = atlas.clips[key]
    beat = 0.25 if key == "act.light" else 0.125
    return [("idle", 0), (key, min(round(beat*clip["fps"]), clip["frameCount"]-1))]


def sockets(atlas, width):
    # Read the quantized tracks back from the product. In profile the two eyes
    # can overlap, so the hidden eye uses a larger concentric ring.
    poses = socket_poses(atlas)
    height = max(v["cell"][1] for v in atlas.views.values()) + 38
    board = Image.new("RGB", (4*width+50, height+108), INK)
    text(board, 20, 15, "SOCKETS    /    2x packed frames", 21, PAPER, True)
    for n, (key, color) in enumerate(MARKERS.items()):
        text(board, 20+(board.width-40)*n/7, 53, key, 17, color, True)
    for row, view in enumerate(FACINGS):
        ox, oy = atlas.views[view]["origin"]
        for col, (name, idx) in enumerate(poses):
            clip = atlas.clips[name]
            tracks = clip["facings"][view]["sockets"]
            im = atlas.cell(name, view, idx)
            left, top, right, bottom = im.getbbox()
            tile = Image.new("RGB", (width, height), atlas.dark)
            x, y = (width-left-right)//2, (height-im.height)//2
            tile.paste(im, (x, y), im)
            draw = ImageDraw.Draw(tile)
            for key, color in MARKERS.items():
                dx, dy = tracks[key][idx]
                u, v = x+ox+dx, y+oy+dy
                radius = 9 if key == "eye_r" else 5
                for r, ink, line in [(radius+1, INK, 4), (radius, color, 2)]:
                    draw.ellipse((u-r, v-r, u+r, v+r), outline=ink, width=line)
                draw.ellipse((u-1, v-1, u+1, v+1), fill=color)
            pos = 20+(2*row+col)*(width+4)
            text(board, pos+2, 83, f"{view.replace('_', ' ')}    /    {name}    /    {idx*1000/clip['fps']:.0f} ms",
                 15, MUTED)
            board.paste(tile, (pos, 106))
    return board


def product(atlases, sheet, number, dest):
    images = {(a.scale, v): a.cell("idle", v, 0) for a in atlases for v in FACINGS}
    sprites = {k: im.crop(im.getbbox()) for k, im in images.items()}
    bounds = [atlases[1].cell(name, v, i).getbbox() for name, i in socket_poses(atlases[1]) for v in FACINGS]
    width = max(470, max(im.width for im in sprites.values()) + 40,
                max(round(im.height*436/540) for im in sprites.values()) + 40,
                max(right-left for left, _, right, _ in bounds) + 40)
    heights = {s: max(sprites[s, v].height for v in FACINGS) + 36 for s in (1, 2)}
    board = Image.new("RGB", (4 * width + 50, 100 + 2 * (sum(heights.values()) + 86)), INK)
    text(board, 22, 20, "HYPNOPET     /     Home pose", 29, PAPER, True)
    text(board, board.width-22, 25, f"STUDIO HD     /     S{number}     /     LOSSLESS WEBP", 18, GOLD, True, "rt")
    for j, label in enumerate(["Model sheet", "Arena", "Mid gray", "Light"]):
        text(board, 20 + j*(width+4), 70, label, 16, MUTED)
    y = 100
    for view in FACINGS:
        ref = reference(sheet, view)
        text(board, 20, y+8, view.replace("_", " ").upper(), 19, GOLD, True)
        y += 42
        for scale in (2, 1):
            im = sprites[scale, view]
            h = heights[scale]
            for j, bg in enumerate(["white", DARK, GRAY, LIGHT]):
                tile = Image.new("RGB", (width, h), bg)
                art = on(im, bg) if j else ref.resize((round(ref.width*im.height/ref.height), im.height),
                                                       Image.Resampling.LANCZOS)
                tile.paste(art, ((width-art.width)//2, (h-art.height)//2))
                text(tile, 10, 10, f"{scale}x", 16, INK if j in (0, 3) else PAPER, True)
                board.paste(tile, (20 + j*(width+4), y))
            y += h+4
        y += 36
    overlay = sockets(atlases[1], width)
    jpg(overlay, dest / f"sockets-{number}.jpg")
    complete = Image.new("RGB", (board.width, board.height+overlay.height+22), INK)
    complete.paste(board)
    complete.paste(overlay, (0, board.height))
    jpg(complete, dest / f"product-{number}.jpg")


def highlights(atlas):
    # Choose beats once in seconds so the pose is stable across both frame rates.
    beats = {"idle": 0, "move": 0.21, "hurt": 0.17, "evade": 0.25,
             "guard": 0.34, "displaced": 0.25, "held": 0.62, "faint": 1.05,
             "act.light": 0.38, "act.heavy": 0.5,
             "sig.empathic-steadying": 0.875, "sig.chromatic-horn-trance": 0.92}
    result = {}
    for name, clip in atlas.clips.items():
        times = {m["name"]: m["timeMs"] for m in clip["markers"]}
        if "apex" in times:
            beat = times["apex"] / 1000
        elif "peak" in times and "open" in times:
            beat = times["peak"] / 1000
        elif "open" in times and "close" in times and times["open"] < times["close"]:
            beat = (times["open"] + times["close"]) / 2000
        else:
            beat = beats.get(name, clip["durationMs"] / 2000)
        result[name] = min(clip["frameCount"] - 1, round(beat * clip["fps"]))
    return result


def glance(atlas, number, dest):
    ids = highlights(atlas)
    images = {(name, v): atlas.cell(name, v, i) for name, i in ids.items() for v in FACINGS}
    boxes = {v: extent([images[name, v] for name in ids], 9) for v in FACINGS}
    width = max(b[2]-b[0] for b in boxes.values())
    height = max(b[3]-b[1] for b in boxes.values())
    cols = 3
    rows = math.ceil(len(ids)/cols)
    for style in ("glance", "silhouettes"):
        for theme, bg, fg in [("dark", atlas.dark, PAPER), ("light", atlas.light, INK)]:
            board = Image.new("RGB", (cols*(2*width+14)+30, rows*(height+50)+100), INK)
            text(board, 20, 21, "HYPNOPET    /    " + style.upper(), 24, bold=True)
            label = f"{atlas.title}    /    {number}" if atlas.single else f"S{number}"
            text(board, board.width-20, 26, f"{label}     /     1x     /     {theme}     /     side + three quarter",
                 17, GOLD, True, "rt")
            for j, (name, idx) in enumerate(ids.items()):
                row_count = min(cols, len(ids) - (j//cols)*cols)
                x = 20 + (cols-row_count)*(width+7) + (j%cols)*(2*width+14)
                y = 81 + (j//cols)*(height+50)
                text(board, x, y, name, 17, PAPER, True)
                ms = 1000*idx/atlas.clips[name]["fps"]
                text(board, x+2*width, y, f"{ms:.0f} ms", 16, MUTED, anchor="rt")
                for k, view in enumerate(FACINGS):
                    tile = Image.new("RGB", (width, height), bg)
                    im = images[name, view].crop(boxes[view])
                    pic = Image.new("RGB", im.size, fg) if style == "silhouettes" else im
                    tile.paste(pic, ((width-im.width)//2, height-im.height), im)
                    board.paste(tile, (x+k*width, y+29))
            jpg(board, dest / f"{style}-{theme}-{number}.jpg")


def strip(atlas, name, number, dest):
    clip = atlas.clips[name]
    count = clip["frameCount"]
    full = atlas.scale == 2 and name in ("move", "emote.happy", "emote.cheer")
    step = 2 if count > 24 and not full else 1
    ids = list(range(0, count, step))
    if ids[-1] != count-1:
        ids.append(count-1)
    frames = {v: [atlas.cell(name, v, i) for i in ids] for v in FACINGS}
    crops = {v: extent(frames[v], 8) for v in FACINGS}
    width = max(225, max(c[2]-c[0] for c in crops.values()))
    height = max(c[3]-c[1] for c in crops.values())
    rows = math.ceil(len(ids)/(6 if atlas.scale == 1 else 5))
    cols = math.ceil(len(ids)/rows)
    block = 2*height + 66
    board = Image.new("RGB", ((width+4)*cols+28, 80+rows*block), INK)
    text(board, 18, 20, f"HYPNOPET    /    {name}", 23, bold=True)
    label = f"{atlas.title}    /    {number}" if atlas.single else f"S{number}"
    text(board, board.width-18, 23, f"{label}    /    {clip['fps']} fps    /    {clip['durationMs']} ms    /    {atlas.scale}x",
         17, GOLD, True, "rt")
    for j, i in enumerate(ids):
        x = 16+(j % cols)*(width+4)
        y = 63+(j // cols)*block
        for k, view in enumerate(FACINGS):
            im = frames[view][j].crop(crops[view])
            tile = Image.new("RGB", (width, height), atlas.dark)
            tile.paste(on(im, atlas.dark), ((width-im.width)//2, height-im.height))
            board.paste(tile, (x, y+k*(height+2)))
        y += 2*height + 11
        ms = i*1000/clip["fps"]
        end = ids[j+1]*1000/clip["fps"] if j+1 < len(ids) else clip["durationMs"]
        events = [f"{e['name']} {e['timeMs']} ms" for e in clip["markers"] if ms <= e["timeMs"] < end]
        text(board, x+4, y, f"{i:02}     {ms/1000:.3f} to {end/1000:.3f} s", 16, MUTED)
        if events:
            text(board, x+4, y+21, "  /  ".join(events), 15, GOLD, True)
    suffix = "" if atlas.scale == 1 else "-2x"
    jpg(board, dest / f"strip-{name}{suffix}-{number}.jpg")


def transition(seam, jumps):
    typical = median(jumps) if jumps else 0.0
    return dict(endMAD=round(seam, 4), medianStep=round(typical, 4),
                largestStep=round(max(jumps, default=0), 4),
                checkSeam=seam > 1.5 * typical)


def loops(atlas, stats, number, dest):
    """Show the boundary and both adjacent steps with the same crop and no scaling."""
    for name, clip in atlas.clips.items():
        if not clip["loop"]:
            continue
        n = clip["frameCount"]
        ids = [(i % n) for i in (-2, -1, 0, 1)]
        frames = {v: [atlas.cell(name, v, i) for i in ids] for v in FACINGS}
        boxes = {v: extent(frames[v], 10) for v in FACINGS}
        w = max(250, max(b[2] - b[0] for b in boxes.values()))
        h = max(b[3] - b[1] for b in boxes.values())
        board = Image.new("RGB", (4*w + 62, 2*h + 194), INK)
        text(board, 18, 17, f"HYPNOPET    /    {name}    /    2x loop", 22, PAPER, True)
        for k, view in enumerate(FACINGS):
            y = 68 + k*(h+65)
            row = stats[view][name]
            label = (f"{view.replace('_', ' ')}     /     seam {row['endMAD']:.3f}     /     "
                     f"median step {row['medianStep']:.3f}")
            text(board, 18, y, label, 17, GOLD if row["checkSeam"] else MUTED)
            for j, im in enumerate(frames[view]):
                x = 18 + j*(w+4) + 12*(j >= 2)
                tile = Image.new("RGB", (w, h), atlas.dark)
                pic = on(im.crop(boxes[view]), atlas.dark)
                tile.paste(pic, ((w-pic.width)//2, h-pic.height))
                board.paste(tile, (x, y+27))
                text(board, x, y+h+31, f"{ids[j]:02}", 14, MUTED)
        jpg(board, dest / f"loop-{name}-{number}.jpg")


def quality(atlas, number, dest):
    edges = Image.new("RGB", (2*520+48, 2*410+114), INK)
    result = {}
    for row, view in enumerate(FACINGS):
        idle = atlas.cell("idle", view, 0)
        stats = {}
        for name, clip in atlas.clips.items():
            first = previous = atlas.cell(name, view, 0)
            total = 0
            jumps = []
            for i in range(clip["frameCount"]):
                im = atlas.cell(name, view, i)
                total += islands(im)[1]
                if i:
                    jumps.append(difference(previous, im, atlas.dark))
                previous = im
            seam = difference(previous, first if clip["loop"] else idle, atlas.dark)
            stats[name] = dict(islands=total, startMAD=round(difference(first, idle, atlas.dark), 4),
                               **transition(seam, jumps))
        result[view] = stats
        box = idle.getbbox()
        cx, cy = box[2]-27, box[1]+round(0.58*(box[3]-box[1]))
        crop = idle.crop((cx-65, cy-46, cx+65, cy+46))
        y = 70+row*410
        count = sum(s["islands"] for s in stats.values())
        text(edges, 18, y, f"{view.replace('_', ' ')}    /    {count} detached islands across all frames", 17, MUTED)
        for i, bg in enumerate([atlas.dark, atlas.light]):
            edges.paste(on(crop, bg).resize((520, 368), Image.Resampling.NEAREST), (18+i*532, y+28))
    label = f"{atlas.title}    /    {number}" if atlas.single else f"S{number}"
    text(edges, 18, 19, f"HYPNOPET    /    {atlas.scale}x outline at 400%    /    {label}", 22, GOLD, True)
    jpg(edges, dest / f"edge-{atlas.scale}x-{number}.jpg")
    return result


def card(out, atlases, stats):
    export = read(out / "export.json")
    settings = read(out / "cache/settings.json")
    q90 = read(out / "review/q90.json")
    atlas = atlases[0]
    quality = (f"Each quality layer contributes {settings['samples']} Cycles CPU samples."
               if not settings.get("splitSamples") else
               "Even source frames combine 3 and 6 Cycles CPU samples with weights 1 to 2. "
               "Each added odd frame uses a single 9-sample render.")
    if settings.get("splitSamples") and set(export["passes"].values()) == {1}:
        quality = "Each frame uses 3 Cycles CPU samples."
    elif settings.get("splitSamples") and export["stage"] == "A":
        quality = "Each frame combines 3 and 6 Cycles CPU samples with weights 1 to 2."
    lines = ["# Hypnopet | Studio HD", "",
             f"Pass {export['stage']}. Lossless WebP at 1x and 2x. The 1x scale is 400 pixels per meter. "
             f"{quality} The viewer mirrors around ground.", ""]
    if "halo" in export:
        cfg = export["halo"]
        lines += [f"Halo {'on' if cfg['enabled'] else 'off'}, rest aura {cfg.get('restAura', 0)}. "
                  f"Sparkle clamp {'on' if cfg.get('sparkleClamp', {}).get('enabled') else 'off'}. "
                  f"Horn bloom {'on' if cfg.get('hornBloom', {}).get('enabled') else 'off'}. "
                  f"Inner bloom strength {cfg.get('innerBloom', {}).get('strength', 0)}. "
                  f"Glow depth {cfg.get('glowDepth', {}).get('strength', 0)}, "
                  f"amber correction {cfg.get('glowDepth', {}).get('amber', 0)}. "
                  "See halo.json for the export settings.", ""]
        if cfg.get("coatLight") == {"spill": 1, "rim": .5}:
            notes = ("At export, the glowing coat gets a soft halo outside the fur and an inner bloom "
                     "that softens bright locks. The depth adjustment keeps shaded gold rich. "
                     "Ivory spill warms the cream fur closest to the gold. A half-strength rim lights "
                     "the outer hair tips. The horn blooms in its animated color. All of these effects "
                     "are baked into the sprites and switch off at rest.")
            if cfg.get("denoise"):
                notes += (" Stable uses CPU Open Image Denoise on the master first, keeping the original "
                          "broad tones and coverage. ")
                if cfg.get("restDepth"):
                    rest = cfg["restDepth"]
                    notes += (f"Rest depth (gold {rest['gold']:g}, ivory {rest['ivory']:g}) shades gold and "
                              "warms cream before sparkle cleanup. It fades to zero at peak glow.")
            for name, look in export.get("lookByClip", {}).items():
                notes += f" The {name} clip uses look {look} for the open mouth."
            if "repairMasters" in export or "singleLook" in export:
                if "repairMasters" in export:
                    notes += (" The v5 coat uses v6 face materials in 171 delivered views. "
                              "The 89 closedMasters entries have zero visible eye pixels and use the "
                              "full closure finish. The other 76 replacements use the side mouth lining "
                              "with original lid shading. The 165 repairMasters entries index the masters by clip "
                              "and facing, zero based after frameSources resolves held poses. "
                              "All other masters stay on v5. The far hind foot and cuff are unchanged.")
                else:
                    notes += f" All clips use one scene on look {export['singleLook']}."
                    if "liningMasters" in export:
                        notes += (" Each camera uses furred lids with eye and lid shadows off only when "
                                  "its eye matte is empty. Even one visible eye pixel keeps normal shading. "
                                  "The side view has a dark lining behind open mouths, including during blinks. "
                                  "Resolve frameSources first. The zero-based closedMasters and liningMasters "
                                  "lists identify full closures and lining-only views respectively.")
                notes += (" A visible eye pass preserves the original finish on eye samples at both scales. "
                          "Closed lids and occluding fur receive the coat finish.")
            elif export.get("frameSources"):
                notes += (" Look v4b also supplies the open happy and cheer frames and the new "
                          "in-betweens. Closed Pass A views retain v4. Exact holds reuse a single "
                          "sample. See frameSources in export.json for each folder and source index.")
            lines += [notes, ""]
            (out/"atlas-notes.md").write_text("# Hypnopet glow\n\n"+notes+"\n", encoding="utf-8")
    if ((out/"review/inner-bloom-1.jpg").exists() and export["stage"] == "A"
            and not export.get("halo", {}).get("glowDepth", {}).get("strength")):
        lines += ["The halo-3 and inner-bloom-1 sheets are historical three-sample comparisons. "
                  "The initial 0.35 recommendation on the sheet was superseded by the approved 0.5 used in this release.", ""]
    if export["stage"] == "R":
        lines += ["Rehearsal only. Idle is a one-second excerpt. It does not close the five-second cycle.", ""]
    lines += ["|Facing|Azimuth|Elevation|Faces|1x canvas|1x origin|",
              "|---|---:|---:|---|---|---|"]
    for view, info in atlas.views.items():
        lines.append(f"|{view}|{info['azimuthDeg']} deg|{info['elevationDeg']} deg|{info['faces']}|"
                     f"{info['cell']}|{info['origin']}|")
    lines += ["", "|Clip|Frames per facing|FPS|Duration (ms)|Loop|Events (ms)|Travel (m)|Samples per pixel|",
              "|---|---:|---:|---:|---|---|---:|---:|"]
    for key, c in atlas.clips.items():
        markers = ", ".join(f"{e['name']} {e['timeMs']}" for e in c["markers"]) or "-"
        distance = (c["travel"] or {}).get("distanceM", 0)
        lines.append(f"|{key}|{c['frameCount']}|{c['fps']}|{c['durationMs']}|{'yes' if c['loop'] else 'no'}|"
                     f"{markers}|{distance}|{sum(layer_samples(settings, 0, export['passes'][key]))}|")
    lines += ["", "|Scale|Pages|MP|Bytes|Q90 bytes|Q90 savings|Q90 PSNR (dB)|",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for a in atlases:
        size = sum(p["bytes"] for p in a.pages)
        pixels = sum(math.prod(p["size"]) for p in a.pages)
        trial = q90[str(a.scale)]
        lines.append(f"|{a.scale}x|{len(a.pages)}|{pixels/1e6:.2f}|{size:,}|{trial['bytes']:,}|"
                     f"{trial['saved']/size:.1%}|{trial['psnrDb']}|")
    times = {}
    elapsed = 0
    from sources import roots
    locations = roots(out, read(out/"source.json")["rows"])
    actual = export.get("frameSources", {})
    folders = set(locations.values())
    repaired = export.get("repairMasters", {})
    if repaired:
        folders.add(out/"repair")
    if actual:
        folders.update(out/rel for seq in actual.values() for rel, _ in seq)
    for folder in folders:
        for d in records(folder/"cache/times.jsonl"):
            elapsed += d["seconds"]
            times[folder, d["clip"], d["facing"], d["index"], d["layer"]] = d["seconds"]
    selected = {}
    master_count = 0
    for key, c in atlas.clips.items():
        for v in FACINGS:
            indices = range(0, c["frameCount"] * (24 // c["fps"]), 24 // c["fps"])
            replace = set(repaired.get(key, {}).get(v, []))
            unique = ({(out/("repair" if i in replace else rel), i) for rel, i in actual[key]} if actual else
                      {(locations[key], i) for i in indices})
            master_count += len(unique)
            selected[key, v] = sum(times[src, key, v, i, layer] for src, i in sorted(unique)
                                   for layer, _ in enumerate(layer_samples(settings, i, export["passes"][key]), 1))
    total = sum(selected.values())
    count = sum(c["frameCount"] for c in atlas.clips.values()) * len(FACINGS)
    lines += ["", f"The {count} delivered frames used {master_count} distinct masters and {total:,.1f} "
              f"render seconds, averaging {total/master_count:.2f} seconds per master and "
              f"{total/count:.2f} seconds per delivered frame across layers. At review time the cache log "
              f"totals {elapsed:,.1f} seconds including other passes, probes and retries. "
              f"Bounce limit is {settings['bounces'] or 'from the look'}.", "",
              "|Clip|Side seconds|Three-quarter seconds|Seconds per frame|",
              "|---|---:|---:|---:|"]
    for key, c in atlas.clips.items():
        left, right = [selected[key, v] for v in FACINGS]
        lines.append(f"|{key}|{left:.1f}|{right:.1f}|{(left+right)/(2*c['frameCount']):.2f}|")
    lines += ["", "## Transitions and alpha", "",
              "Mean absolute RGB differences on the dark background use an 8-bit scale. "
              "Loops compare last to first. One-shots compare last to idle frame zero. "
              "Faint holds its pose. The alpha check counts disconnected components above zero with eight neighbors.", ""]
    for scale, views in stats.items():
        entries = [(s["endMAD"], v, k) for v, items in views.items() for k, s in items.items()]
        detached = sum(s["islands"] for items in views.values() for s in items.values())
        lines.append(f"- {scale}x has {detached} detached islands.")
        for label, loops in [("loop", True), ("one-shot", False), ("return to idle", False)]:
            pool = [e for e in entries if atlas.clips[e[2]]["loop"] == loops]
            if label == "return to idle":
                pool = [e for e in pool if e[2] != "faint"]
            if pool:
                value, v, k = max(pool)
                lines.append(f"- Worst {scale}x {label} is {k} in {v} at {value:.3f}.")
    lines += ["", "### Loop boundaries at 2x", "",
              "Review marks flag a seam over 1.5 times the median within-loop step for visual inspection.", "",
              "|Loop|Facing|Seam|Median step|Largest step|Review|",
              "|---|---|---:|---:|---:|---|"]
    for view, entries in stats[2].items():
        for key, s in entries.items():
            if atlas.clips[key]["loop"]:
                lines.append(f"|{key}|{view}|{s['endMAD']:.3f}|{s['medianStep']:.3f}|"
                             f"{s['largestStep']:.3f}|{'check' if s['checkSeam'] else '-'}|")
    lines += ["", "## Playback", "",
              "Serve this directory over HTTP and open index.html. For a game, serve the atlas folder and "
              "the reader from art/studio/atlas/runtime with the game.", "",
              "```js", "import { loadAtlas, AtlasPlayer } from './runtime/atlas-v2.mjs'",
              "const atlas = await loadAtlas('./atlas', { scale: 2, clips: ['idle'] })",
              "const player = new AtlasPlayer(atlas, { facing: 'side', base: 'idle' })", "```", ""]
    lines += ["## Viewer mount options", "",
              "Use `await XaliansAtlasViewer.mount(container, options)` after loading the embed CSS and JS. "
              "Use the same relative folder to share page loads. Offscreen players suspend playback. "
              "Call `destroy()` before removing a player.", "",
              "|Option|Values and behavior|Default|", "|---|---|---|",
              "|atlasBase|Relative folder, `./atlas` or a published `./page-atlas`|Required|",
              "|mode|clip or stage|clip|",
              "|clip|Clip name, including a one-shot over a stage loop|idle if available|",
              "|facing|side or three_quarter|First facing|",
              "|scale|fit or a numeric profile scale|fit in clip mode, device scale in stage mode|",
              "|fitScale|Numeric profile scale used only in fit mode. Use 1 for cards.|Largest profile scale|",
              "|controls|full, minimal or none|full|",
              "|autoplay|Boolean|true|",
              "|background|arena, gray, light or check|arena|",
              "|flipX|Boolean|false|",
              "|speed|Positive number|1|", ""]
    (out / "sprites-card.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("number", type=int)
    parser.add_argument("--glance-only", action="store_true")
    parser.add_argument("--stills-only", action="store_true")
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    dest = out / "review"
    atlases = [Atlas(out, scale) for scale in (1, 2)]
    if args.glance_only:
        glance(atlases[0], args.number, dest)
        return
    single = (out/"single-scene.json").exists()
    if not single:
        with Image.open(args.sheet) as sheet:
            product(atlases, sheet.convert("RGB"), args.number, dest)
    for name in atlases[0].clips:
        strip(atlases[0], name, args.number, dest)
    if read(out / "export.json")["stage"] != "R":
        glance(atlases[0], args.number, dest)
        for name in atlases[1].clips:
            strip(atlases[1], name, args.number, dest)
    stats = {a.scale: quality(a, args.number, dest) for a in atlases}
    save(dest / f"quality-{args.number}.json", stats)
    loops(atlases[1], stats[2], args.number, dest)
    card(out, atlases, stats)
    if single:
        from coat_review import review
        review(out, args.previous, atlases, args.sheet.parent, stats, args.number, dest)
        jpg(sockets(atlases[1], 820), dest/f"sockets-{args.number}.jpg")
    if any(s["islands"] for views in stats.values() for items in views.values() for s in items.values()):
        raise ValueError("Inspect detached alpha in quality report")
    if not args.stills_only:
        animations(atlases[1], dest)


if __name__ == "__main__":
    main()
