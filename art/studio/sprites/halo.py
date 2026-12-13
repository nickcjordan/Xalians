"""Composite an export-only halo from scene-linear, premultiplied Cycles emission."""
import math

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

from emission import read_emit, read_horn
from sparkle import eye_pixels


def validate(settings):
    if "denoise" in settings and settings["denoise"] != "Stable":
        raise ValueError("Unknown denoise setting")
    if "restDepth" in settings:
        rest = settings["restDepth"]
        if (settings.get("denoise") != "Stable" or "sparkleClamp" not in settings
                or not isinstance(rest, dict) or set(rest) != {"gold", "ivory"}
                or any(type(v) not in (int,float) or not 0 <= v <= 1.5 for v in rest.values())):
            raise ValueError("Expected Stable with controlled gold and ivory strengths")
    low, high = settings.get("saturationRange", [0, 1])
    if not 0 <= low < high <= 1 or not 0 <= settings.get("neutralShare", 1) <= 1:
        raise ValueError("Invalid emission saturation gate")
    if (type(settings["enabled"]) is not bool or len(settings["weights"]) != 2
            or not 0 <= settings.get("restAura", 0) <= 1
            or len(settings["sigmaMm"]) != 2 or not 0 <= settings["innerShare"] <= 1
            or not 0 < settings["maxAlpha"] <= 1 or not 0 < settings["fadeMm"] <= settings["reachMm"]
            or any(not math.isfinite(s) or s <= 0 for s in
                   [*settings["sigmaMm"], settings["alphaGain"], settings["reachMm"]])
            or any(not math.isfinite(w) or w < 0 for w in settings["weights"])):
        raise ValueError("Invalid halo settings")
    light = settings.get("coatLight")
    if light is not None and (set(light) != {"spill", "rim"} or
                              not all(0 <= value <= 1 for value in light.values())):
        raise ValueError("Invalid coat light")
    depth = settings.get("glowDepth", {})
    if not (0 <= depth.get("strength", 0) <= 1 and 0 <= depth.get("amber", 0) <= 32):
        raise ValueError("Invalid glow depth")
    soft = settings.get("innerBloom")
    if soft and not (0 <= soft["strength"] <= 1 and len(soft["sigmaMm"]) == len(soft["weights"]) == 2
                     and all(0 < s <= settings["reachMm"] for s in soft["sigmaMm"])
                     and all(w >= 0 for w in soft["weights"]) and math.isclose(sum(soft["weights"]), 1)):
        raise ValueError("Invalid inner bloom")
    horn = settings.get("hornBloom")
    if horn:
        core = horn.get("core")
        if core and not (0 < core["sigmaMm"] <= settings["reachMm"] and
                         0 < core["screen"] <= 1 and 0 < core["shoulder"] < 1):
            raise ValueError("Invalid horn core")
        validate(dict(horn, alphaGain=settings["alphaGain"], reachMm=settings["reachMm"],
                      fadeMm=settings["fadeMm"]))
    return settings


def gain(controls):
    return min(1.0, max(0.0, (controls["fur_glow"] - 1.0)/2, controls["horn_glow"]))


def window(n, width):
    x = np.arange(n, dtype=np.float32)
    t = np.minimum(1, np.minimum(x, n-1-x) / width)
    return t*t*(3-2*t)


def mean_emit(paths, size, weights=None):
    # Cycles already weighted the radiance by sample coverage. Multiplying by
    # the PNG alpha again would darken the outermost strands.
    rgb = np.zeros((size[1], size[0], 3), dtype=np.float32)
    weights = [1] * len(paths) if weights is None else weights
    for path, weight in zip(paths, weights, strict=True):
        if type(weight) is not int or weight < 1:
            raise ValueError("Expected positive sample weights")
        rgb += read_emit(path, size).astype(np.float32) * weight
    return rgb / sum(weights)


def gold_source(rgba, linear):
    """Soft key for bright, saturated yellow-orange fur in the beauty pass."""
    r, g, b, alpha = np.moveaxis(rgba.astype(np.float32) / 255, 2, 0)
    chroma = r - b
    hue = (g - b) / np.maximum(chroma, 1e-5)
    mask = np.clip((r-.52)/.19, 0, 1) * np.clip((chroma-.255)/.18, 0, 1)
    mask *= np.clip((hue-.27)/.15, 0, 1) * np.clip((.98-hue)/.12, 0, 1)
    return linear[rgba[:, :, :3]] * (mask * alpha)[:, :, None]


def blur(rgb, config, ppm, reach):
    bloom = np.zeros_like(rgb)
    for mm, weight in zip(config["sigmaMm"], config["weights"]):
        sigma = mm * ppm
        radius = min(reach, math.ceil(4*sigma))
        bloom += weight * gaussian_filter(rgb, sigma, axes=(0, 1), mode="constant", radius=radius)
    return bloom


def horn_light(paths, size, weights, box, rgb, settings, ppm, reach, gain):
    """Use only visible horn coverage and the emitted spectrum at that phase."""
    left, top, right, bottom = box
    coverage = np.zeros((bottom-top, right-left), dtype=np.float32)
    weights = [1]*len(paths) if weights is None else weights
    for path, weight in zip(paths, weights, strict=True):
        coverage += read_horn(path, size)[top:bottom, left:right].astype(np.float32) * weight
    coverage /= sum(weights)
    rows, cols = np.nonzero(coverage > 0)
    if not rows.size:
        return None
    # The mask is small. Limit convolution to its padded rectangle.
    area = np.s_[max(0, rows.min()-reach):rows.max()+reach+1, max(0, cols.min()-reach):cols.max()+reach+1]
    mask = coverage[area]
    source = rgb[area]
    samples = source[mask > .75] if mask.max() > .75 else source[mask > 0]
    hue = np.median(samples, axis=0)
    if hue.max() <= 0:
        return None
    hue = hue / hue.max()
    core = None
    if settings.get("core"):
        # Soften the emitted color across a few strands, retaining its local phase.
        smooth = gaussian_filter(source * mask[:, :, None], settings["core"]["sigmaMm"] * ppm,
                                 axes=(0, 1), mode="constant")
        core = smooth / np.maximum(smooth.max(2, keepdims=True), 1e-6)
    source *= 1-mask[:, :, None]
    radiance = gain * blur(mask, settings, ppm, reach)
    return area, mask, radiance[:, :, None] * hue, hue.tolist(), core


def horn_overlay(horn, settings, strength, alpha_gain, protected, box):
    """Keep the colored spill off the eyes and roll highlights off smoothly."""
    area, mask, light, hue, core = horn
    visible = np.ones_like(mask)
    left, top = box[0] + area[1].start, box[1] + area[0].start
    region = np.s_[top:top+mask.shape[0], left:left+mask.shape[1]]
    visible[eye_pixels(protected, region)] = 0
    outer = np.minimum(light.max(2)*alpha_gain, settings["maxAlpha"]*strength)
    spill = (visible * outer * settings["innerShare"])[:, :, None] * hue
    inside = mask[:, :, None] * strength
    lift = core * settings["core"]["screen"] * inside
    return outer, (1-mask[:, :, None])*spill + lift


def inner_bloom(rgba, rgb, inner, linear, settings, power, ppm, reach, protected, box, horn):
    """Exchange part of the direct coat light for scattered Emit in linear light."""
    spread = blur(rgb, settings, ppm, reach)
    r, g, b = np.moveaxis(rgba[:, :, :3].astype(np.float32), 2, 0)
    # A soft warm key keeps ivory, the nose and the dark mouth line separate.
    weight = np.clip((r-100)/70, 0, 1) * np.clip((r-b-10)/92, 0, 1)
    weight *= power * np.clip(spread[:, :, 0]/1.5, 0, 1)
    if horn:
        weight[horn[0]] *= 1-horn[1]
    if isinstance(protected, np.ndarray):
        weight[protected[box[1]:box[3], box[0]:box[2]]] = 0
    else:
        yy, xx = np.ogrid[:weight.shape[0], :weight.shape[1]]
        for x, y, radius in protected:
            distance = np.hypot(xx + box[0] - x, yy + box[1] - y)
            weight *= np.clip((distance-radius)/(4*ppm), 0, 1)

    # The linear film peaks above display white. Calibrate its exposure against
    # filtered gold quartiles. Retain bright tips in both direct and indirect light.
    strength = settings["strength"]
    scatter = weight * strength
    exposure = weight * min(1, strength/.2)
    spread[:, :, 1] *= 1 + .29 * np.clip((spread[:, :, 1]-1.32)/.65, 0, 1)
    for c, (gain, compensation) in enumerate(((.347, 0), (.26, .125), (.35, .07))):
        direct = linear[rgba[:, :, c]] + inner[:, :, c]
        indirect = gain * spread[:, :, c]
        if c == 1:
            indirect += .30 * np.clip((g-201)/54, 0, 1)
        inner[:, :, c] += scatter*(indirect-direct) - exposure*compensation*direct*(1-scatter)


def check_horn(name, controls, config, report):
    """Require emitted hue and visible core change at the trance peak."""
    if (name == "sig.chromatic-horn-trance" and config["enabled"]
            and config.get("hornBloom", {}).get("enabled") and controls["horn_glow"] >= .9):
        if not report or not report.get("hornHue"):
            raise ValueError("No visible horn emission at the trance peak")
        if config["hornBloom"].get("core") and not report.get("coreChanges"):
            raise ValueError("No visible horn core response at the trance peak")


def composite(image, paths, controls, scale, config, linear, weights=None, protected=()):
    g = gain(controls)
    rest = config.get("restAura", 0) * (1-g)
    if not config["enabled"] or not (g or rest):
        return image, None
    ppm = 0.4 * scale  # Pixels per millimeter
    reach = math.ceil(config["reachMm"] * ppm)
    width, height = image.size
    x, y, x2, y2 = image.getbbox()
    margins = [x, y, width-x2, height-y2]
    sides = [name for name, gap in zip(("left", "top", "right", "bottom"), margins) if gap < reach]
    box = max(0, x-reach), max(0, y-reach), min(width, x2+reach), min(height, y2+reach)
    left, top, right, bottom = box
    rgba = np.asarray(image.crop(box))
    peak_emit = 0
    horn = None
    horn_cfg = config.get("hornBloom", {})
    alpha = rgba[:, :, 3].astype(np.float32)/255
    if g:
        rgb = mean_emit(paths, image.size, weights)[top:bottom, left:right]
        rgb[rgba[:, :, 3] == 0] = 0
        peak_emit = float(rgb.max())
        if horn_cfg.get("enabled") and controls["horn_glow"] > 0:
            horn = horn_light(paths, image.size, weights, box, rgb, horn_cfg, ppm, reach,
                              min(1, controls["horn_glow"]))
        neutral = config.get("neutralShare", 1)
        if neutral < 1:
            # The eye cards and ivory also emit. Favor saturated light at the source.
            low, high = config.get("saturationRange", [0, 1])
            saturation = 1 - rgb.min(axis=2) / np.maximum(rgb.max(axis=2), 1e-6)
            mask = np.clip((saturation-low)/(high-low), 0, 1)
            rgb *= (neutral + (1-neutral) * mask)[:, :, None]
        bloom = g * blur(rgb, config, ppm, reach)
    else:
        bloom = np.zeros((bottom-top, right-left, 3), np.float32)
    inner = bloom * config["innerShare"]
    soft = config.get("innerBloom", {})
    power = min(1, max(0, (controls["fur_glow"] - 1)/1.7))
    if g and power and soft.get("strength", 0):
        inner_bloom(rgba, rgb, inner, linear, soft, power, ppm, reach, protected, box, horn)
    if rest:
        bloom += rest * blur(gold_source(rgba, linear), config, ppm, reach)
    overlay = horn and horn[4] is not None
    if overlay:
        area, mask, _, hue, _ = horn
        level = min(1, controls["horn_glow"])
        outer, screen = horn_overlay(horn, horn_cfg, level, config["alphaGain"], protected, box)
    elif horn:
        area, mask, light, hue, _ = horn
        cap = horn_cfg["maxAlpha"]/config["alphaGain"]
        light *= np.minimum(1, cap / np.maximum(1e-6, light.max(axis=2, keepdims=True)))
        bloom[area] += light
        inner[area] += light * horn_cfg["innerShare"] * (1-mask[:, :, None])
    if sides:
        fade = config["fadeMm"] * ppm
        factor = window(width, fade)[None, left:right, None] * window(height, fade)[top:bottom, None, None]
        bloom *= factor
        inner *= factor
        if overlay:
            outer *= factor[area][:, :, 0]
            screen *= factor[area]

    strength = np.maximum(bloom.max(axis=2), 0)
    outside = np.clip(strength * config["alphaGain"], 0, config["maxAlpha"])
    if overlay:
        # Over the existing fur glow, so the fur alpha limit never caps the horn.
        bloom[area] = bloom[area]*(1-outer[:, :, None]) + outer[:, :, None]*hue
        outside[area] += (1-outside[area])*outer
    combined = alpha + (1-alpha) * outside
    core_changes = 0
    result = np.empty_like(rgba)
    result[:, :, 3] = np.rint(255 * combined)
    for c in range(3):
        value = linear[rgba[:, :, c]] * alpha
        value += inner[:, :, c] * alpha
        if overlay:
            # Screen in linear light. A soft shoulder keeps bright bands distinct
            # even if a channel in the original beauty render was saturated.
            local = value[area] / np.maximum(alpha[area], 1e-10)
            before = local.copy()
            local += (1-local)*screen[:, :, c]
            knee = horn_cfg["core"]["shoulder"]
            excess = np.maximum(0, local-knee)
            roll = (1-knee) * -np.expm1(-excess/(1-knee))
            local += mask * level * (roll-excess)
            core_changes += int(np.count_nonzero((mask >= .5) & (np.abs(local-before) > .01)))
            value[area] = local*alpha[area]
        value += bloom[:, :, c] * (1-alpha)
        value = np.clip(value / np.maximum(combined, 1e-10), 0, 1)
        srgb = np.where(value <= .0031308, value * 12.92, 1.055 * value ** (1/2.4) - .055)
        result[:, :, c] = np.rint(srgb * 255)
    result[result[:, :, 3] == 0] = 0
    output = image.copy()
    output.paste(Image.fromarray(result), (left, top))
    return output, dict(gain=g, faded=sides, marginPx=margins,
                        peak=float(strength.max()), peakEmit=peak_emit, restAura=rest,
                        coreChanges=core_changes, hornHue=horn[3] if horn else None)

