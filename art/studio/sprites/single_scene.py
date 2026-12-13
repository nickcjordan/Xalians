"""Build the one-look preflight and check its timeline independently of Run C's mixed cache."""
import argparse
import json
from pathlib import Path

import numpy as np

from inbetweens import same_pose
from plan import FACINGS, samples
from transfer import digest, gate

MOUTHS = ("emote.happy", "emote.yawn", "emote.cheer")
FOLDS = ("ear", "elbow", "knee", "heel", "wrist", "neck", "pom", "chest", "tail", "fringe", "upperArm")
COUNTS = {"A": 576, "B": 988}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_contract(source, measure):
    rows = source["rows"]
    if (len(rows) != 15 or len({r["name"] for r in rows}) != 15
            or sorted(source.get("mouthException", [])) != sorted(MOUTHS)
            or not all(source.get(k) for k in ("bridgeSha256", "emit", "hornMask"))
            or source.get("floorClampHeight") != 0 or measure["scale"] != 4
            or measure["angles"] != {"side": [20, 5], "three_quarter": [45, 15]}):
        raise ValueError("Expected the bridged, clamped 15-clip scene with three mouth exceptions")
    for stage, count in COUNTS.items():
        if sum(len(samples(r, stage))*len(FACINGS) for r in rows) != count:
            raise ValueError("Unexpected clip rates")


def verify_plan(out, source, measure):
    plan = read(out/"single-scene.json")
    check_contract(source, measure)
    if not plan["rehearsal"] and not (source.get("eyeMask") and measure.get("eyeMask")):
        raise ValueError("Production requires visible eye coverage")
    if ((out/"alternate.json").exists() or plan["scene"] != source["sceneSha256"]
            or plan["measurement"] != digest(out/"measure.json")
            or plan["motion"] != digest(out/"motion.npz")):
        raise ValueError("The single-scene plan no longer matches its inputs")
    return plan


def margins(frame, measure):
    result = {}
    for j, view in enumerate(FACINGS):
        field = measure["facings"][view]
        x, y = field["origin"]
        w, h = field["canvas"]
        (l, b), (r, t) = np.array(frame["bounds"])[:, 2*j:2*j+2] * (400 * measure["scale"])
        result[view] = float(min(x+l, y-t, w-x-r, h-y+b))
    return result


def standard_poses(rows, frames):
    def peak(name, field):
        return name, max(range(len(frames[name])), key=lambda i: field(frames[name][i]))

    def event(name, marker):
        row, = [r for r in rows if r["name"] == name]
        beat, = [e["timeMs"] for e in row["events"] if e["name"] == marker]
        return name, round(beat * .024)

    home = np.array(frames["evade"][0]["sockets"]["head"])
    blink = max(range(0, len(frames["idle"]), 2), key=lambda i: frames["idle"][i]["controls"]["blink"])
    if frames["idle"][blink]["controls"]["blink"] < .99:
        raise ValueError("No packed closed blink")
    return [("idle", 0), ("idle", blink), peak("move", lambda f: f["floorMm"]["body"]),
            peak("evade", lambda f: np.linalg.norm(f["sockets"]["head"] - home)),
            ("faint", len(frames["faint"])-1),
            peak("act.heavy", lambda f: f["controls"]["fur_glow"]),
            peak("sig.empathic-steadying", lambda f: f["controls"]["fur_glow"]),
            event("sig.chromatic-horn-trance", "emit"), event("emote.yawn", "peak"),
            event("emote.cheer", "apex")]


def ear_poses(standard):
    """Additional outer-ear checks requested after the rehearsal."""
    checks = [("evade", 5), ("evade", 6), ("emote.cheer", 12), ("act.heavy", 15),
              ("act.heavy", 16), ("emote.yawn", 12), ("emote.yawn", 13), ("emote.yawn", 16)]
    return [key for key in checks if key not in standard]


def danger(row):
    return row["eye"] + row["mouth"][0] + row["lid"][0] + row["below"] + row["skinBelow"]


def severity(row):
    return (danger(row), sum(row[k][1] for k in FOLDS), sum(row[k][0] for k in FOLDS))


def challenge_poses(records, standard):
    """Include the worst facial hit and the worst distinct fold failures."""
    keys = [k for k in records if k not in standard]
    result = []
    for score in (danger, lambda p: p["ear"][1], lambda p: p["elbow"][1],
                  lambda p: sum(p[k][1] for k in FOLDS[2:])):
        worst = max(keys, key=lambda k: score(records[k]))
        if score(records[worst]) and worst not in result:
            result.append(worst)
    for k in sorted(keys, key=lambda k: severity(records[k])[1:], reverse=True):
        if len(result) == 5:
            break
        if k not in result:
            result.append(k)
    return result


def routing(out, rows, measure, stage):
    """Retain a single image on exact adjacent holds only."""
    result = {}
    with np.load(out/"motion.npz") as reference:
        for row in rows:
            name = row["name"]
            poses, bones = measure["frames"][name], reference[name]
            if len(poses) != len(bones) or len(poses) != row["frames24"]:
                raise ValueError("Incomplete timeline")
            route = result[name] = {}
            for i in samples(row, stage):
                actual = i
                if i % 2:
                    for j in (i-1, i+1):
                        if j < len(poses) and same_pose(poses, bones, i, j):
                            actual = j
                            break
                route[i] = out, actual
    return result


def save_plan(out, source, rehearsal, poses, trial):
    plan = dict(scene=source["sceneSha256"], measurement=digest(out/"measure.json"),
                motion=digest(out/"motion.npz"), rehearsal=rehearsal, poses=poses, trial=trial)
    path = out/"single-scene.json"
    if path.exists() and (out/"cache/settings.json").exists() and read(path) != json.loads(json.dumps(plan)):
        raise ValueError("The sweep and render plans differ. Inspect the cached inputs.")
    path.write_text(json.dumps(plan, indent=2))
    print(plan["poses"])


def report(out, rehearsal, plan_only=False):
    source, measure = read(out/"source.json"), read(out/"measure.json")
    check_contract(source, measure)
    gate(out, source, measure)
    if plan_only:
        if rehearsal:
            raise ValueError("Rehearsal poses need the complete sweep")
        standard = standard_poses(source["rows"], measure["frames"])
        for seq in measure["frames"].values():
            if any(min(margins(frame, measure).values()) < 8 for frame in seq):
                raise ValueError("Insufficient margin")
        return save_plan(out, source, False, standard+ear_poses(standard), [])
    data = read(out/"sweep.json")
    if data["key"] != [source["sceneSha256"], digest(Path(__file__).with_name("sweep.py")),
                       digest(out/"strand_probe.dll")]:
        raise ValueError("Stale sweep")
    frames = measure["frames"]
    checks = data["frames"]
    standard = standard_poses(source["rows"], frames)
    records = {}
    for name, seq in frames.items():
        for i, (f, probe) in enumerate(zip(seq, checks[name], strict=True)):
            probe["margins"] = margins(f, measure)
            records[name, i] = probe
    if len(records) != 572 or set(checks) != set(frames):
        raise ValueError("Incomplete sweep")
    ranked = sorted(records, key=lambda k: severity(records[k]), reverse=True)
    extra = challenge_poses(records, standard) if rehearsal else ear_poses(standard)
    trial = []
    if rehearsal:
        trial = [("evade", i) for i in (5, 10, 3, 4, 6)]
        trial.append(max((k for k in ranked if k[0] != "evade"), key=lambda k: severity(records[k])[1]))
        trial += [k for k in standard if severity(records[k])[1] > 0]
    title = "R" if rehearsal else "1"
    old = read(Path(__file__).with_name("hypnopet-field.json"))
    lines = [f"# Motion sweep {title}", "",
             "All 572 source poses, one-based frames. The 587 bridge samples include the loop and shot endpoints.",
             "Each fold reports contacts / fibers crossing twice. A buried tip counts as contact. "
             "Two intersections flag a possible pass-through, including ones hidden by the pile. "
             "The first seven tests follow the coat review. Chest checks forelimbs and face against bib. "
             "Tail checks non-tail fibers against tail. Fringe checks ear fibers against all non-ear skin. "
             "Upper arm checks high foreleg fibers against chest and shoulder, overlapping the bib check. "
             "Mouth and lids count any intersection. "
             "Eye uses segments against 38.25 mm spheres. Floor includes strand radii with 0.0001 mm tolerance. "
             "No interpolation between source samples.", ""]
    for view in FACINGS:
        def field(m):
            v = m["facings"][view]
            return " x ".join(str(k//4) for k in v["canvas"]) + " at " + str([k//4 for k in v["origin"]])
        key = min(records, key=lambda k: records[k]["margins"][view])
        gap = records[key]["margins"][view]
        lines.append(f"- {view} at 1x changed from {field(old)} to {field(measure)}. "
                     f"Minimum margin {gap:.2f} master px at {key[0]} F{key[1]+1}.")
        if gap < 8:
            raise ValueError(f"Insufficient margin at {key}")
    lines += ["", "Worst per clip, ranked by face or floor hits, then total double crossings, then contacts.",
              "", "|Clip|F|"+"|".join(FOLDS)+"|Eye|Lid|Oral|Below coat / skin|",
              "|---|" + "---:|"*(len(FOLDS)+5)]
    for name in frames:
        _, i = next(k for k in ranked if k[0] == name)
        p = records[name, i]
        counts = "|".join(f"{p[k][0]}/{p[k][1]}" for k in FOLDS)
        lines.append(f"|{name}|{i+1}|{counts}|{p['eye']}|{p['lid'][0]}|{p['mouth'][0]}|"
                     f"{p['below']}/{p['skinBelow']}|")
    lines += ["", "## Face and floor exceptions", ""]
    lines += [f"- {k} F{i+1} eye {p['eye']}, lids {p['lid'][0]}, mouth {p['mouth'][0]}, "
              f"under floor {p['below']} coat and {p['skinBelow']} skin."
              for (k, i), p in records.items() if danger(p)] or ["None."]
    lines += ["", f"Minimum eye clearance {min(p['eyeGap'] for p in records.values()):.4f} mm. "
              f"Minimum fiber edge {min(p['floor'] for p in records.values()):.5f} mm. "
              f"Minimum paw edge {min(p['paw'] for p in records.values()):.5f} mm.", "",
              "## Double crossings by frame", ""]
    for name, seq in checks.items():
        lines += [f"### {name}", ""]
        lines += [f"- F{i+1} " + ", ".join(f"{k} {p[k][1]}" for k in FOLDS if p[k][1])
                  for i, p in enumerate(seq) if severity(p)[1]] or ["None."]
        lines.append("")
    (out/f"sweep-{title}.md").write_text("\n".join(lines), encoding="utf-8")
    save_plan(out, source, rehearsal, standard+extra, trial)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--rehearsal", action="store_true")
    parser.add_argument("--plan-only", action="store_true", help="Render measured poses while the fold sweep runs")
    args = parser.parse_args()
    report(args.out.resolve(), args.rehearsal, args.plan_only)
