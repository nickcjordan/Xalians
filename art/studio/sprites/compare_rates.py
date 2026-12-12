"""Compare the packed timelines, including joins, exact holds and every open emote frame."""

import argparse
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops

from boards import on, text, jpg, INK, GOLD
from inbetweens import OPEN
from job import read, save
from plan import FACINGS, project
from playback import Atlas, difference


def spikes(steps, seam=None):
    """Return zero-based arrival indices. Loop seams supply both missing neighbors."""
    ring = [seam, *steps]
    result = []
    for i, value in enumerate(ring):
        left, right = ring[i-1], ring[(i+1) % len(ring)]
        if None not in (value, left, right) and value > 2 * max(left, right):
            result.append(dict(index=i, left=round(left, 4), step=round(value, 4), right=round(right, 4)))
    return result


def check_pair(before, after, name, authored):
    a, b = before.clips[name], after.clips[name]
    if any(a[k] != b[k] for k in ("durationMs", "markers", "loop", "travel")):
        raise ValueError(f"Timeline changed for {name}")
    fps = 12 if name in ("idle", "held") else 24
    if (a["fps"] != 12 or b["fps"] != fps or b["durationMs"] != authored["durationMs"]
            or b["frameCount"] != len(range(0, authored["frames24"], 24//fps))
            or a["frameCount"] != len(range(0, authored["frames24"], 2))):
        raise ValueError(f"Sample count mismatch for {name}")


def mouth_board(out, atlas, name, view, poses, dest, number):
    frames = [(i, pose) for i, pose in enumerate(poses) if pose["controls"]["mouth"] < .62]
    if not frames or atlas.clips[name]["fps"] != 24:
        raise ValueError(f"Expected full-rate open frames in {name}")
    cols = 4
    rows = (len(frames)+cols-1)//cols
    sheet = Image.new("RGB", (36+cols*564, 96+rows*372), INK)
    text(sheet, 22, 16, f"HYPNOPET    /    {name}    /    {view}    /    S{number}", 24, bold=True)
    text(sheet, 22, 55, "Packed 2x at 400%    /    mouth below 0.62    /    24 fps", 18, GOLD, True)
    facing = read(out/"measure.json")["facings"][view]
    for j, (i, pose) in enumerate(frames):
        x, y = (round(c/2) for c in project(pose["sockets"]["carry"], facing, 4))
        crop = atlas.cell(name, view, i).crop((x-43, y-39, x+95, y+45))
        left, top = 22+564*(j%cols), 91+372*(j//cols)
        text(sheet, left, top, f"F{i+1}    /    {round(i*1000/24)} ms    /    {pose['controls']['mouth']:.3f}", 16)
        sheet.paste(on(crop).resize((552,336), Image.Resampling.NEAREST), (left, top+24))
    jpg(sheet, dest/f"mouth-{name}-{view}-{number}.jpg")


def compare(out, previous, number):
    dest = out/"review"
    measure = read(out/"measure.json")
    poses = measure["frames"]
    rows = {r["name"]:r for r in read(out/"source.json")["rows"]}
    sources = read(out/"export.json")["frameSources"]
    old = read(previous/"product.json")["reviewRound"]
    baseline = read(previous/f"review/quality-{old}.json")["2"]
    current = read(dest/f"quality-{number}.json")["2"]
    details = {}
    table = ["# Motion at 2x", "",
             "Each value is a mean absolute RGB difference on the dark ground in 8-bit levels. "
             "The median and maximum exclude the seam. A flag marks a step greater than twice "
             "both adjacent steps, including across loop boundaries. F numbers start at one and "
             "identify the arrival frame. Review flags against the poses before judging a pop.", "",
             "|Clip|View|FPS|Prior median|Prior max|Now median|Now max|Flags|",
             "|---|---|---:|---:|---:|---:|---:|---|"]
    retained = []
    for scale in (1, 2):
        before, after = Atlas(previous, scale), Atlas(out, scale)
        if set(before.clips) != set(after.clips) or before.views != after.views:
            raise ValueError("Clips or camera fields changed")
        unchanged = updated = 0
        eligible = []
        same = []
        for name, clip in after.clips.items():
            check_pair(before, after, name, rows[name])
            stride = clip["fps"]//12
            for view in FACINGS:
                first = last = None
                steps = []
                for i in range(clip["frameCount"]):
                    cell = after.cell(name, view, i)
                    if i % stride == 0:
                        old_cell = before.cell(name, view, i//stride)
                        change = ImageChops.difference(old_cell, cell)
                        pose = poses[name][i*24//clip["fps"]]
                        repair = name in OPEN and pose["controls"]["mouth"] < .62
                        bbox = change.getbbox(alpha_only=False)
                        if repair:
                            label = f"{name}/{view}/F{i+1}"
                            eligible.append(label)
                            if sources[name][i] != ["full-rate", i]:
                                raise ValueError(f"Missing v4b sample for {label}")
                            if not bbox:
                                same.append(label)
                        if bbox:
                            if not repair or change.getchannel("A").getbbox():
                                raise ValueError(f"Unexpected Pass A change at {scale}x {name}/{view}/{i}")
                            point = project(pose["sockets"]["carry"], measure["facings"][view], 4)
                            x, y = (round(c*scale/4) for c in point)
                            l, t, r, b = bbox
                            # Permit one level of filtering residual in a two-pixel border.
                            outer = (x-32*scale, y-32*scale, x+56*scale, y+45*scale)
                            change.paste((0,0,0,0), outer)
                            if (l < outer[0]-2 or t < outer[1]-2 or r > outer[2]+2 or b > outer[3]+2
                                    or any(high > 1 for low, high in change.getextrema())):
                                raise ValueError(f"Change outside the mouth for {label} at {scale}x: {bbox}")
                            updated += 1
                        else:
                            unchanged += 1
                    if scale == 2:
                        if first is None:
                            first = cell
                        else:
                            steps.append(difference(last, cell))
                        last = cell
                if scale != 2:
                    continue
                seam = difference(last, first) if clip["loop"] else None
                flags = spikes(steps, seam)
                a, b = baseline[view][name], current[view][name]
                if (round(max(steps),4), round(median(steps),4)) != (b["largestStep"], b["medianStep"]):
                    raise ValueError("Step measurements disagree")
                details[name+"/"+view] = dict(before=a, after=b, flags=flags,
                                               steps=[round(v,4) for v in steps])
                hits = ", ".join(f"F{s['index']+1}" for s in flags) or "-"
                table.append(f"|{name}|{view}|{clip['fps']}|{a['medianStep']}|{a['largestStep']}|"
                             f"{b['medianStep']}|{b['largestStep']}|{hits}|")
                if name in OPEN:
                    mouth_board(out, after, name, view, poses[name], dest, number)
        if len(eligible) != 52 or unchanged+updated != 576:
            raise ValueError("Incomplete Pass A repair comparison")
        if same:
            retained += ["", "Open v4b samples identical after filtering at "
                         f"{scale}x include " + ", ".join(same) + "."]
        retained += ["", f"{scale}x retained {unchanged} exact Pass A cells. {updated} open-mouth cells changed color. "
                  "All previous alpha values are exact."]
        print(f"{scale}x Pass A retained {unchanged}, open mouth updates {updated}", flush=True)
        after.page.cache_clear()
    save(dest/f"steps-{number}.json", details)
    (dest/f"steps-{number}.md").write_text("\n".join(table+retained+[""]), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("number", type=int)
    args = parser.parse_args()
    compare(args.out, args.previous, args.number)

