"""Select an approved replacement scene without disturbing the original cache."""
from pathlib import Path

from job import mixed_look, read, same_device, signatures
from transfer import digest, gate, verify


YAWN = "emote.yawn"
APPROVED_LIP = "e6f09ead32e03749d42612d6230befe29a7b4c8ce0ed41af728b9eb930dbb7f1"


def roots(out, rows):
    result = {row["name"]:out for row in rows}
    if (out/"single-scene.json").exists() and (out/"alternate.json").exists():
        raise ValueError("Unexpected alternate in a single-scene run")
    if not (out/"alternate.json").exists():
        return result
    chosen = read(out/"alternate.json")
    if YAWN not in result or chosen not in ({YAWN:None}, {YAWN:"yawn"}):
        raise ValueError("Unrecognized alternate source")
    if chosen[YAWN] is None:
        del result[YAWN]
    else:
        result[YAWN] = out/"yawn"
    return result


def check_replacement(out, folder, source, measure):
    replacement = read(folder/"source.json")
    if replacement["lookSha256"] != APPROVED_LIP or Path(replacement["look"]).parent.name != "v4b":
        raise ValueError("Use the approved v4b yawn look")
    other = read(folder/"measure.json")
    row, = [r for r in source["rows"] if r["name"] == YAWN]
    if replacement["rows"] != [row] or any(replacement[k] != source[k] for k in (
            "bones", "motionSha256", "clipsSha256", "bridgeSha256", "referenceSha256",
            "floorClampHeight", "hornMask", "emit")):
        raise ValueError("Yawn motion contract changed")
    if read(folder/"halo.json") != read(out/"halo.json"):
        raise ValueError("Yawn finish settings differ")
    if any(other[k] != measure[k] for k in ("facings", "angles", "scale")):
        raise ValueError("Yawn field changed")
    if read(folder/"cache/settings.json") != signatures(folder, 0, 9):
        raise ValueError("Yawn is outside the nine-sample render contract")
    same_device(out, folder)
    if digest(folder/"consumer-full.json") != replacement["fullConsumerSha256"]:
        raise ValueError("Full yawn transfer report changed")
    verify(source["rows"], read(folder/"consumer-full.json"))
    gate(folder, replacement, other)
    return other, Path(replacement["look"]).parent.name


def routes(out, rows, stage, paths, measure):
    """Map timeline indices to original samples, keeping the approved mixed look explicit."""
    if stage == "B" and (out/"single-scene.json").exists():
        from single_scene import routing
        return routing(out, rows, measure, stage)
    if stage != "B" or not mixed_look(out):
        return {}
    from inbetweens import selection
    if paths.get(YAWN) != out/"yawn" or len(paths) != 15:
        raise ValueError("Require the complete Pass A before the Run C in-betweens")
    records = {k:{} for k in paths}
    for name, i, folder, index in selection(out, rows, measure):
        records[name][i] = (out/folder, index)
    return records


def check_additions(out):
    from inbetweens import check_scene
    folder = out/"full-rate"
    source = read(folder/"source.json")
    measure = read(folder/"measure.json")
    if read(folder/"cache/settings.json") != signatures(folder, 0, 9):
        raise ValueError("Full-rate cache is outside the approved render contract")
    same_device(out, folder)
    check_scene(folder, source, measure)
    gate(folder, source, measure)
    return folder, measure


def audit_files(out, paths, stable):
    files = []
    if (out/"single-scene.json").exists():
        files.extend([out/"single-scene.json", out/"sweep.json"])
    if (out/"alternate.json").exists():
        files.append(out/"alternate.json")
    for folder in sorted(set(paths.values())):
        if folder == out/"yawn":
            files.append(folder/"consumer-full.json")
        if stable or folder != out:
            files.extend(folder/name for name in ("source.json", "measure.json", "consumer.json",
                         "transfer.md", "cache/settings.json"))
        if stable:
            from stable_cache import verify as check_cache
            check_cache(folder)
            files.extend(folder/name for name in ("denoise.json","denoise-library.json","halo.json"))
    return {p.relative_to(out).as_posix(): digest(p) for p in files}
