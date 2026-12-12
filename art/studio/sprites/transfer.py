"""Keep every frame of the delivered consumer check, including duplicate endpoints."""
import hashlib
import json


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(rows, results, measured=None):
    if {r["name"] for r in rows} != set(results):
        raise ValueError("Incomplete consumer check")
    for row in rows:
        name = row["name"]
        count = row["frames24"]
        if len(results[name]) != count + 1:
            raise ValueError(f"Missing consumer samples for {name}")
        if measured is not None and len(measured.get(name, [])) != count:
            raise ValueError(f"Missing independent samples for {name}")
        for index, sample in enumerate(results[name]):
            floor = sample["floorMm"]
            if not (sample["frame"] == index+1 and sample["passed"] and
                    0 <= sample["maxMatrixDelta"] <= 1e-6 and
                    0 <= sample["maxPropertyDelta"] <= 1e-6 and floor >= -1):
                raise ValueError(f"Transfer failed {name} F{index+1} {sample}")
            if measured and index < count:
                other = measured[name][index]
                z = other["floorMm"]["body"]
                if not (0 <= other["poseError"] <= 1e-6 and z >= -1 and abs(z - floor) <= 0.001):
                    raise ValueError(f"Independent motion or floor failure {name} F{index+1}")


def table(results, measured=None):
    lines = ["## Motion transfer", "",
             "Every 24 fps sample and the authored endpoint were checked against the supplied motion reference. "
             "The independent sweep covers each unique source index. All heights are in millimeters.", "",
             "|Clip|Samples|Max matrix error|Max control error|Min skin z|Independent min skin z|",
             "|---|---:|---:|---:|---:|---:|"]
    for name, seq in results.items():
        other = min(s["floorMm"]["body"] for s in measured[name]) if measured else None
        number = f"{other:.5f}" if other is not None else "-"
        lines.append(f"|{name}|{len(seq)}|{max(s['maxMatrixDelta'] for s in seq):.7g}|"
                     f"{max(s['maxPropertyDelta'] for s in seq):.7g}|"
                     f"{min(s['floorMm'] for s in seq):.5f}|{number}|")
    lines.extend(["", "|Clip|Frame|Max matrix error|Bone|Max control error|Skin z|Independent skin z|",
                  "|---|---:|---:|---|---:|---:|---:|"])
    for name, seq in results.items():
        for i, s in enumerate(seq):
            z = measured[name][i]["floorMm"]["body"] if measured and i < len(seq)-1 else None
            number = f"{z:.5f}" if z is not None else "-"
            bone = s["bone"] if s["maxMatrixDelta"] else "-"
            lines.append(f"|{name}|{i+1}|{s['maxMatrixDelta']:.7g}|{bone}|{s['maxPropertyDelta']:.7g}|"
                         f"{s['floorMm']:.5f}|{number}|")
    return "\n".join(lines) + "\n"


def verify_mouth(source, frames):
    exception = source["mouthException"]
    rows = {row["name"]: row for row in source["rows"]}
    exceptions = set(exception) if isinstance(exception, list) else {exception}
    if not exceptions or not exceptions.issubset(rows) or set(frames) != set(rows):
        raise ValueError("Missing mouth exception or incomplete sample set")
    for name, seq in frames.items():
        values = [f["controls"]["mouth"] for f in seq]
        if name not in exceptions:
            if any(not abs(v-1) <= 1e-6 for v in values):
                raise ValueError(f"Mouth opened outside {exception} in {name}")
            continue
        events = {e["name"]: e["timeMs"] for e in rows[name]["events"]}
        if (rows[name]["loop"] or not 0 <= events.get("open", -1) < events.get("close", -1)
                < rows[name]["durationMs"] or abs(values[0]-1) > 1e-6 or abs(values[-1]-1) > 1e-6
                or not any(v < .5 and events["open"] <= i*1000/24 < events["close"]
                           for i, v in enumerate(values))):
            raise ValueError(f"Check {name} opening, markers and return to closed home")


def gate(out, source, measure):
    if source.get("mouthException"):
        verify_mouth(source, measure["frames"])
    if source.get("bridgeSha256"):
        path = out / "consumer.json"
        if digest(path) != source["consumerSha256"] or digest(out / "scene.blend") != source["sceneSha256"]:
            raise ValueError("Scene or transfer check changed after assembly")
        results = json.loads(path.read_text())
        verify(source["rows"], results, measure["frames"])
        (out / "transfer.md").write_text(table(results, measure["frames"]), "utf-8")
    elif out.name == "final":
        raise ValueError("Missing final motion transfer check")
