"""Frame sampling, orthographic geometry and pose coverage. Cache indices start at zero."""
import math

import numpy as np

SOCKETS = ("ground", "head", "eye_l", "eye_r", "emitter", "status", "carry")
FACINGS = ("side", "three_quarter")
GLOW_POSES = {"sig.empathic-steadying": [9, 15, 20, 29],
              "sig.chromatic-horn-trance": [19, 23, 27], "act.heavy": [15], "act.light": [9],
              "idle": [0]}
REHEARSAL = ("idle", "hurt", "act.light")
MOUTHS = ("emote.happy", "emote.yawn", "emote.cheer")


def lid_state(visible, name, view, controls):
    if not visible:
        return "closed"
    if view == "side" and name in MOUTHS and controls["mouth"] < 1:
        return "lining"
    return "normal"


def samples(row, stage):
    name = row["name"]
    n = row["frames24"]
    if stage == "R":
        if name not in REHEARSAL:
            return []
        if name == "idle":
            n = min(n, 24)
    if stage not in ("R", "A", "B"):
        raise ValueError(stage)
    stride = 1 if stage == "B" and name not in ("idle", "held") else 2
    return list(range(0, n, stride))


PREFLIGHT = (("idle", 0), ("sig.empathic-steadying", 20), ("act.heavy", 16))


def preflight(measure):
    """Start with the six comparison views. Then test the tightest even pose per field."""
    for name, index in PREFLIGHT:
        for view in FACINGS:
            yield name, view, index
    for name in ("faint", "displaced", "emote.happy", "held"):
        for j, view in enumerate(FACINGS):
            field = measure["facings"][view]
            x, y = field["origin"]
            w, h = field["canvas"]
            def gap(i):
                bounds = measure["frames"][name][i]["bounds"]
                (l, b), (r, t) = np.array(bounds)[:, 2*j:2*j+2] * (400 * measure["scale"])
                return min(x+l, y-t, w-x-r, h-y+b)
            yield name, view, min(range(0, len(measure["frames"][name]), 2), key=gap)


def emote_keys(rows, yawn_only=False):
    clips = {r["name"]: r for r in rows}
    for name, beat in (("emote.yawn", "peak"), ("emote.cheer", "apex")):
        if yawn_only and name != "emote.yawn":
            continue
        row = clips[name]
        time, = [e["timeMs"] for e in row["events"] if e["name"] == beat]
        index = round(time * .024)
        if not 0 <= index < row["frames24"]:
            raise ValueError("Emote marker outside clip")
        for view in FACINGS:
            yield name, view, index


def jobs(rows, stage, poses):
    if stage in ("emotes", "yawn"):
        yield from emote_keys(rows, stage == "yawn")
        return
    if stage == "glow":
        lengths = {row["name"]: row["frames24"] for row in rows}
        for name, indices in GLOW_POSES.items():
            for index in indices:
                if index >= lengths[name]:
                    raise ValueError("Short glow clip")
                for facing in FACINGS:
                    yield name, facing, index
        return
    for row in rows:
        name = row["name"]
        ids = poses[name] if stage == "motion" else samples(row, stage)
        for index in ids:
            for facing in FACINGS:
                yield name, facing, index


def layer_samples(settings, index, count):
    """Map quality steps to physical layers. One odd-index layer covers both steps."""
    base = settings["samples"]
    if not settings.get("splitSamples"):
        return [base] * count
    if base != 3 or count < 1:
        raise ValueError("Split sampling uses a 3-sample base")
    if index % 2:
        return [9] + [base] * max(0, count-2)
    return [3, 6][:count] + [base] * max(0, count-2)


def layer_path(cache, name, facing, index, layer):
    return cache / name / facing / f"{index:04}" / f"{layer:03}.png"


def seed(layer):
    # Common random numbers across poses avoid changing the noise on still regions.
    if layer < 1:
        raise ValueError("Quality passes start at 1")
    return (654 + 104729 * (layer - 1)) % 2147483647


def axes(azimuth, elevation):
    # Camera basis in world space. Positive azimuth turns +X toward -Y.
    a, e = map(math.radians, (azimuth, elevation))
    right = [math.sin(a), math.cos(a), 0]
    back = [math.cos(a)*math.cos(e), -math.sin(a)*math.cos(e), math.sin(e)]
    return np.array([right, np.cross(back, right), back])


def canvas(bounds, azimuth, elevation, scale):
    """Union of projected geometry in meters, with four percent breathing room per edge."""
    rect = np.asarray(bounds).reshape(-1, 2, 2)
    low, high = rect[:, 0].min(0), rect[:, 1].max(0)
    margin = (high - low) * 0.04
    low, high = low - margin, high + margin
    # Round out on the 1x grid. 2x and 4x have exactly the same field.
    low = np.floor(low * 200).astype(int) * 2
    high = np.ceil(high * 200).astype(int) * 2
    return dict(canvas=((high - low) * scale).tolist(), origin=[int(-low[0]*scale), int(high[1]*scale)],
                azimuthDeg=azimuth, elevationDeg=elevation, faces="left")


def fixed_field(template, angles, scale, bounds):
    """Check conservatively that a new look fits the frozen cameras."""
    if template["scale"] != scale or template["angles"] != angles:
        raise ValueError("Camera mismatch in field template")
    for j, view in enumerate(FACINGS):
        field = template["facings"][view]
        w, h = field["canvas"]
        x, y = field["origin"]
        lo = bounds[:, 0, 2*j:2*j+2].min(0) * 400 * scale
        hi = bounds[:, 1, 2*j:2*j+2].max(0) * 400 * scale
        if min(x+lo[0], y-hi[1], w-x-hi[0], h-y+lo[1]) < scale:
            raise ValueError(f"Geometry exceeds fixed field in {view}")
    return template["facings"]


def project(position, facing, scale):
    right, up, _ = axes(facing["azimuthDeg"], facing["elevationDeg"])
    xy = np.array([np.dot(position, right), -np.dot(position, up)])
    return (facing["origin"] + 400 * scale * xy).round(5).tolist()


def extremes(features, count=4):
    """Choose a large excursion and successively cover distinct parts of the pose envelope."""
    data = np.array(features)
    if len(data) <= count:
        return list(range(len(data)))
    first = int(np.argmax(np.linalg.norm(data - data[0], axis=1)))
    picked = [first]
    while len(picked) < count:
        distance = np.linalg.norm(data[:, None] - data[picked], axis=2).min(1)
        gap = np.abs(np.arange(len(data))[:, None] - np.array(picked)).min(1)
        distance *= np.minimum(gap / max(1, len(data) / 8), 1)
        distance[gap == 0] = -1
        picked.append(int(np.argmax(distance)))
    return sorted(picked)


def include_floor(frames, selected):
    selected = set(selected)
    keep = set()
    for surface in frames[0]["floorMm"]:
        low = min(range(len(frames)), key=lambda i: frames[i]["floorMm"][surface])
        if frames[low]["floorMm"][surface] < 0:
            if low not in selected and selected - keep:
                selected.remove(min(selected - keep, key=lambda i: (abs(i - low), i)))
                selected.add(low)
            keep.add(low)
    return sorted(selected)
