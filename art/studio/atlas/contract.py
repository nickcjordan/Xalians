"""Shared wire checks and conversions for the atlas command line tools."""
from functools import cache
import json
import math
from pathlib import Path
import re

import numpy as np
from PIL import Image

EMPTY = [-1, 0, 0, 0, 0, 0, 0]
FORMATS = ("webp-lossless", "webp", "png")
LOOPS = {"idle", "move", "guard", "held"}
REQUIRED = LOOPS | {"hurt", "evade", "displaced", "faint", "act.light", "act.heavy"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(pairs) == len(result), f"{path}: duplicate property")
        return result
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


@cache
def schema(name):
    return read(Path(__file__).with_name("schema") / (name + ".schema.json"))


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


TYPES = {"object": lambda v: isinstance(v, dict), "array": lambda v: isinstance(v, list),
         "string": lambda v: isinstance(v, str), "number": number, "integer": lambda v: type(v) is int,
         "boolean": lambda v: type(v) is bool, "null": lambda v: v is None}


def check(value, rule, defs, path):
    """Interpret the subset of JSON Schema used by the two bundled, trusted schemas."""
    if "$ref" in rule:
        rule = defs[rule["$ref"].split("/")[-1]]
    if "const" in rule:
        require(value == rule["const"], f"{path}: expected {rule['const']}")
        return
    kinds = rule["type"]
    require(any(TYPES[k](value) for k in ([kinds] if isinstance(kinds, str) else kinds)),
            f"{path}: expected {kinds}")
    if isinstance(value, dict):
        require(len(value) >= rule.get("minProperties", 0), f"{path}: empty map")
        for key in rule.get("required", []):
            require(key in value, f"{path}: missing {key}")
        for key, child in value.items():
            if "propertyNames" in rule:
                check(key, rule["propertyNames"], defs, path)
            sub = rule.get("properties", {}).get(key, rule["additionalProperties"])
            require(sub, f"{path}: unexpected {key}")
            check(child, sub, defs, f"{path}.{key}")
    elif isinstance(value, list):
        require(rule["minItems"] <= len(value) <= rule.get("maxItems", math.inf),
                f"{path}: incorrect array length")
        for index, child in enumerate(value):
            check(child, rule["items"], defs, f"{path}[{index}]")
        if rule.get("uniqueItems"):
            require(len(set(value)) == len(value), f"{path}: duplicates")
    elif isinstance(value, str):
        require(len(value) >= rule.get("minLength", 0) and
                ("pattern" not in rule or re.fullmatch(rule["pattern"], value)),
                f"{path}: invalid string {value!r}")
    elif number(value):
        require(value >= rule.get("minimum", -math.inf) and
                value > rule.get("exclusiveMinimum", -math.inf), f"{path}: out of range")


def check_manifest(data, source=False):
    spec = schema("frames-v1" if source else "atlas-v2")
    check(data, spec, spec["$defs"], "manifest")
    require("ground" in data["sockets"], "missing ground socket")
    for name, clip in data["clips"].items():
        count, duration, rate = (clip[key] for key in ("frameCount", "durationMs", "fps"))
        require(abs(duration * rate / 1000 - count) <= 1 + 1e-9, f"{name}: durationMs vs fps")
        if name in REQUIRED:
            require(clip["loop"] == (name in LOOPS), f"{name}: wrong loop flag")
        for marker in clip["events" if source else "markers"]:
            require(marker["timeMs"] < duration, f"{name}: marker outside clip")
        travel = clip.get("travel")
        if travel:
            require(travel["fromMs"] < travel["toMs"] <= duration, f"{name}: travel window")
        views = clip["sockets" if source else "facings"]
        require(views.keys() == data["facings"].keys(), f"{name}: facing mismatch")
        for facing, view in views.items():
            where = f"{name}/{facing}"
            if not source:
                require(len(view["frames"]) == count, f"{where}: wrong frame count")
            tracks = view if source else view["sockets"]
            missing = set(data["sockets"]) ^ tracks.keys()
            require(not missing, f"{where}: socket mismatch {missing}")
            for key, points in tracks.items():
                require(len(points) == count, f"{where}/{key}: wrong socket count")
                if not source:
                    require(all(round(v, 1) == v for pair in points for v in pair),
                            f"{where}/{key}: socket precision")
            ground = data["facings"][facing]["origin"] if source else [0, 0]
            require(all(point == ground for point in tracks["ground"]), f"{where}: ground moved")


def frames_manifest(root):
    data = read(root / "frames.json")
    check_manifest(data, source=True)
    for name, clip in data["clips"].items():
        expected = {f"{i:04}.png" for i in range(clip["frameCount"])}
        for facing in data["facings"]:
            folder = root / name / facing
            actual = {p.name for p in folder.glob("*.png")}
            require(actual == expected, f"{folder}: unexpected or missing {sorted(actual ^ expected)[:3]}")
    return data


def stride(clip, rate):
    require(number(rate) and rate > 0 and (clip["fps"] / rate).is_integer(),
            f"fps {rate} must divide {clip['fps']}")
    return int(clip["fps"] / rate)


def geometry(info, factor):
    require(all(v % factor == 0 for v in info["canvas"]), "canvas must divide evenly")
    return {**{k: info[k] for k in ("azimuthDeg", "elevationDeg", "faces")},
            "origin": [v/factor for v in info["origin"]],
            "cell": [v//factor for v in info["canvas"]]}


def offsets(tracks, origin, factor, step):
    return {key: [[round((v-o)/factor, 1) for v, o in zip(point, origin)]
                  for point in points[::step]] for key, points in tracks.items()}


def open_frame(path, canvas):
    with path.open("rb") as stream:
        header = stream.read(26)
        require(header[24:26] == b"\x08\x06", f"{path}: expected 8-bit RGBA PNG")
        with Image.open(stream, formats=["PNG"]) as im:
            require(list(im.size) == canvas and im.mode == "RGBA" and not im.is_animated,
                    f"{path}: wrong canvas or mode")
            return im.copy()


_srgb = np.arange(256, dtype=np.float32) / 255
LINEAR = np.where(_srgb <= .04045, _srgb / 12.92, ((_srgb + .055) / 1.055) ** 2.4)


def scaled(im, factor):
    """Straight sRGB in and out. Canonical transparent black for zero coverage."""
    if factor == 1:
        result = im.copy()
        result.paste((0, 0, 0, 0), (0, 0, *im.size), im.getchannel("A").point(lambda a: 0 if a else 255))
        return result
    size = (im.width//factor, im.height//factor)

    def mean(values):
        return np.asarray(Image.fromarray(values).resize(size, Image.Resampling.BOX))

    rgba = np.asarray(im)
    alpha = rgba[:, :, 3].astype(np.float32)
    coverage = mean(alpha)
    out = np.zeros((*coverage.shape, 4), np.uint8)
    out[:, :, 3] = np.floor(coverage + .5)
    for i in range(3):
        weighted = mean(LINEAR[rgba[:, :, i]] * alpha)
        linear = np.divide(weighted, coverage, out=np.zeros_like(weighted), where=coverage > 0)
        encoded = np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4) - .055)
        out[:, :, i] = np.rint(encoded * 255)
    out[out[:, :, 3] == 0] = 0
    return Image.fromarray(out)
