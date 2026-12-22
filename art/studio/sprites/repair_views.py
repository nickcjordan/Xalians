"""Select only the look v6 face changes on the measured run D timeline."""
from collections import Counter

from emission import read_eye

from job import read
from plan import FACINGS, layer_path, lid_state
from single_scene import MOUTHS, check_contract, routing, verify_plan

BASE = "0deb37910dbe6af42a803e0f20c9879fe349de33f940aa7982602493150e4763"
REPAIR = "c9f0a4d51f2d14722ff11bd4250b5466a333036a8455a927d43c80cc092419a4"


def overrides(masters):
    """List zero-based source indices by clip and facing, after exact hold mapping."""
    result = {}
    for name, view, index in masters:
        result.setdefault(name, {}).setdefault(view, []).append(index)
    return result


def active(name, view, controls):
    return controls["blink"] >= .5 or (view == "side" and name in MOUTHS and controls["mouth"] < 1)


def schedule(frames, routes):
    """Return source, delivered and distinct render triples, all zero based."""
    source, delivered, masters = [], {}, {}
    for name, seq in frames.items():
        for i, pose in enumerate(seq):
            for view in FACINGS:
                if not active(name, view, pose["controls"]):
                    continue
                key = name, view, i
                source.append(key)
                if i in routes[name]:
                    actual = routes[name][i][1]
                    if not active(name, view, seq[actual]["controls"]):
                        raise ValueError("Replacement points at an unmodified pose")
                    master = name, view, actual
                    delivered[key] = master
                    masters[master] = None
    return source, delivered, list(masters)


def candidate_schedule(out):
    parent = out.parent
    base, current = (read(p/"source.json") for p in (parent, out))
    original, measured = (read(p/"measure.json") for p in (parent, out))
    verify_plan(parent, base, original)
    check_contract(current, measured)
    if (out.name != "repair" or base["lookSha256"] != BASE or current["lookSha256"] != REPAIR
            or not current.get("eyeMask") or not measured.get("eyeMask")):
        raise ValueError("Expected the approved v6 face repair of the v5 production scene")
    for key in ("rows", "clipsSha256", "referenceSha256", "motionSha256", "bridgeSha256", "bones"):
        if base[key] != current[key]:
            raise ValueError(f"Different repair input {key}")
    for key in ("facings", "angles", "scale", "frames"):
        if original[key] != measured[key]:
            raise ValueError(f"Different repair measurement {key}")
    table = routing(parent, base["rows"], original, "B")
    parts = schedule(original["frames"], table)
    if tuple(map(len, parts)) != (265, 255, 249):
        raise ValueError("Unexpected v6 repair coverage")
    return parts


def face_mode(count, name, view, controls):
    """Use the cast-shadow fix only when the original camera saw no eye."""
    state = lid_state(count, name, view, controls)
    return "keep" if state == "normal" else state


def matte_modes(out):
    original = read(out.parent/"measure.json")
    result = {}
    for key in candidate_schedule(out)[2]:
        k, v, i = key
        path = layer_path(out.parent/"cache", k, v, i, 1)
        size = original["facings"][v]["canvas"]
        count = int(read_eye(path, size).sum())
        mode = face_mode(count, k, v, original["frames"][k][i]["controls"])
        result[key] = (mode, count)
    if Counter(mode for mode, _ in result.values()) != {"closed": 89, "lining": 76, "keep": 84}:
        raise ValueError("Unexpected coverage in the original eye pass")
    return result


def repair_schedule(out):
    source, live, _ = candidate_schedule(out)
    modes = matte_modes(out)
    selected = {k: v for k, v in live.items() if modes[v][0] != "keep"}
    masters = list(dict.fromkeys(selected.values()))
    if (len(selected), len(masters)) != (171, 165):
        raise ValueError("Unexpected active face repair count")
    return source, selected, masters
