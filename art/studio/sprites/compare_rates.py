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
from transfer import digest


def spikes(steps, seam=None):
    """Return zero-based arrival indices. Loop seams supply both missing neighbors."""
    ring = [seam, *steps]
    result = []
    for i, value in enumerate(ring):
        left, right = ring[i-1], ring[(i+1) % len(ring)]
        if None not in (value, left, right) and value > 2 * max(left, right):
            result.append(dict(index=i, left=round(left, 4), step=round(value, 4), right=round(right, 4)))
    return result


def check_pair(before, after, name, authored, same_rate=False):
    a, b = before.clips[name], after.clips[name]
    if any(a[k] != b[k] for k in ("durationMs", "markers", "loop", "travel")):
        raise ValueError(f"Timeline changed for {name}")
    fps = 12 if name in ("idle", "held") else 24
    prior = fps if same_rate else 12
    if (a["fps"] != prior or b["fps"] != fps or b["durationMs"] != authored["durationMs"]
            or b["frameCount"] != len(range(0, authored["frames24"], 24//fps))
            or a["frameCount"] != len(range(0, authored["frames24"], 24//prior))):
        raise ValueError(f"Sample count mismatch for {name}")


def depth_change(old_cell, cell, glow):
    """Report an RGB change only where the depth pass could have run."""
    if old_cell.size != cell.size or old_cell.mode != "RGBA" or cell.mode != "RGBA":
        raise ValueError("Mismatched depth comparison")
    if old_cell.tobytes() == cell.tobytes():
        return False
    if glow <= 1 or old_cell.getchannel("A").tobytes() != cell.getchannel("A").tobytes():
        raise ValueError("Depth repeat changed a protected pixel")
    return True


def mouth_board(out, atlas, name, view, poses, dest, number):
    frames = [(i, pose) for i, pose in enumerate(poses) if pose["controls"]["mouth"] < .62]
    if not frames or atlas.clips[name]["fps"] != 24:
        raise ValueError(f"Expected full-rate open frames in {name}")
    cols = 4
    rows = (len(frames)+cols-1)//cols
    sheet = Image.new("RGB", (36+cols*564, 96+rows*372), INK)
    label = f"{atlas.title}    /    {number}" if atlas.single else f"S{number}"
    text(sheet, 22, 16, f"HYPNOPET    /    {name}    /    {view}    /    {label}", 24, bold=True)
    text(sheet, 22, 55, "Packed 2x at 400%    /    mouth below 0.62    /    24 fps", 18, GOLD, True)
    facing = read(out/"measure.json")["facings"][view]
    for j, (i, pose) in enumerate(frames):
        x, y = (round(c/2) for c in project(pose["sockets"]["carry"], facing, 4))
        crop = atlas.cell(name, view, i).crop((x-43, y-39, x+95, y+45))
        left, top = 22+564*(j%cols), 91+372*(j//cols)
        text(sheet, left, top, f"F{i+1}    /    {round(i*1000/24)} ms    /    {pose['controls']['mouth']:.3f}", 16)
        sheet.paste(on(crop, atlas.dark).resize((552,336), Image.Resampling.NEAREST), (left, top+24))
    jpg(sheet, dest/f"mouth-{name}-{view}-{number}.jpg")


def compare(out, previous, number, depth_only=False, face_repair=False):
    dest = out/"review"
    measure = read(out/"measure.json")
    poses = measure["frames"]
    rows = {r["name"]:r for r in read(out/"source.json")["rows"]}
    report = read(out/"export.json")
    sources = report["frameSources"]
    single = "singleLook" in report or face_repair
    regroom = single and "matteReference" in read(out/"single-scene.json") and not depth_only
    if regroom:
        prior = read(previous/"export.json")
        if (digest(previous/"export.json") != read(out/"single-scene.json")["matteReference"]
                or sources != prior["frameSources"] or report["halo"] != prior["halo"]
                or report["closedMasters"] != prior["closedMasters"]):
            raise ValueError("Reference, holds, finish or blink coverage changed")
    if face_repair:
        from repair_views import repair_schedule, matte_modes
        from repair_export import overrides
        _, replacements, masters = repair_schedule(out/"repair")
        modes = matte_modes(out/"repair")
        prior = read(previous/"export.json")
        if (prior["frameSources"] != sources or prior["halo"] != report["halo"]
                or prior.get("singleLook") != report.get("baseLook")
                or report["repairMasters"] != overrides(masters)
                or report["closedMasters"] != overrides([m for m in masters if modes[m][0] == "closed"])):
            raise ValueError("Unexpected repair provenance")
    if depth_only:
        from export import check_depth_inputs
        prior = read(previous/"export.json")
        check_depth_inputs(prior, report["halo"], report["finishInputs"])
        if not single or prior["frameSources"] != sources:
            raise ValueError("Depth repeat changed the source mapping")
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
        above = 0
        coverage_changes = 0
        eligible = []
        same = []
        for name, clip in after.clips.items():
            check_pair(before, after, name, rows[name], depth_only or face_repair or regroom)
            if (depth_only or face_repair) and before.clips[name] != clip:
                raise ValueError(f"Full-rate metadata changed for {name}")
            stride = clip["fps"]//12
            for view in FACINGS:
                if regroom and (before.clips[name]["facings"][view]["sockets"]
                                != clip["facings"][view]["sockets"]):
                    raise ValueError(f"Changed sockets for {name} {view}")
                first = last = None
                steps = []
                for i in range(clip["frameCount"]):
                    cell = after.cell(name, view, i)
                    if regroom:
                        if before.cell(name, view, i).tobytes() == cell.tobytes():
                            raise ValueError(f"Unchanged sprite at {scale}x {name}/{view}/{i}")
                        updated += 1
                    elif face_repair:
                        original = before.cell(name, view, i)
                        source_index = i*24//clip["fps"]
                        affected = (name, view, source_index) in replacements
                        above += int(affected)
                        if original.tobytes() != cell.tobytes():
                            if not affected:
                                raise ValueError(f"Unexpected repair at {scale}x {name}/{view}/F{source_index+1}")
                            coverage_changes += int(original.getchannel("A").tobytes() != cell.getchannel("A").tobytes())
                            updated += 1
                        else:
                            unchanged += 1
                    elif depth_only:
                        glow = poses[name][i*24//clip["fps"]]["controls"]["fur_glow"]
                        above += int(glow > 1)
                        changed = depth_change(before.cell(name, view, i), cell, glow)
                        updated += int(changed)
                        unchanged += int(not changed)
                    elif i % stride == 0:
                        old_cell = before.cell(name, view, i//stride)
                        change = ImageChops.difference(old_cell, cell)
                        pose = poses[name][i*24//clip["fps"]]
                        repair = not single and name in OPEN and pose["controls"]["mouth"] < .62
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
                            steps.append(difference(last, cell, after.dark))
                        last = cell
                if scale != 2:
                    continue
                seam = difference(last, first, after.dark) if clip["loop"] else None
                flags = spikes(steps, seam)
                a, b = baseline[view][name], current[view][name]
                if (round(max(steps),4), round(median(steps),4)) != (b["largestStep"], b["medianStep"]):
                    raise ValueError("Step measurements disagree")
                details[name+"/"+view] = dict(before=a, after=b, flags=flags,
                                               steps=[round(v,4) for v in steps])
                hits = ", ".join(f"F{s['index']+1}" for s in flags) or "-"
                table.append(f"|{name}|{view}|{clip['fps']}|{a['medianStep']}|{a['largestStep']}|"
                             f"{b['medianStep']}|{b['largestStep']}|{hits}|")
                if name in OPEN or (single and name == "emote.yawn"):
                    mouth_board(out, after, name, view, poses[name], dest, number)
        if regroom:
            if updated != 988:
                raise ValueError("Incomplete coat comparison")
            retained += ["", f"{scale}x compared all {updated} views with release 8. "
                         "All changed. Timing, sockets, holds, lid states and finish match."]
            after.page.cache_clear()
            continue
        if face_repair:
            if unchanged+updated != 988 or above != 171:
                raise ValueError("Incomplete face comparison")
            summary = (f"{scale}x compared all 988 cells against product 3. All {988-above} retained cells "
                       f"are byte-identical. {updated} of {above} replacements changed pixels. "
                       f"{coverage_changes} replacements changed alpha.")
            retained += ["", summary]
            print(summary, flush=True)
            after.page.cache_clear()
            continue
        if depth_only:
            if unchanged+updated != 988 or not above:
                raise ValueError("Incomplete depth comparison")
            summary = (f"{scale}x compared all 988 cells with the preceding full-rate product. "
                       f"All {988-above} cells at or below unit fur glow are byte-identical. "
                       f"{updated} of {above} above unit glow changed RGB. All alpha values are exact.")
            retained += ["", summary]
            print(summary, flush=True)
            after.page.cache_clear()
            continue
        if len(eligible) != (0 if single else 52) or unchanged+updated != 576:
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--depth-only", action="store_true")
    mode.add_argument("--face-repair", action="store_true")
    args = parser.parse_args()
    compare(args.out, args.previous, args.number, args.depth_only, args.face_repair)

