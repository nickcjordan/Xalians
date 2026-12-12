"""Area-filter in linear light. Preserve grid registration and remove detached subpixel noise."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, label


def downsample(master, scale, sigma=None, *, allow_expanded=False):
    if sigma is None:
        sigma = 1.22 if scale == 2 else 0.6
    if master.mode != "RGBA" or not (
        master.size == (1280, 1280)
        or (allow_expanded and master.width == master.height and master.width >= 1280)
    ):
        raise ValueError("Expected a transparent 4x master")
    bounds = master.getbbox()
    if (
        not bounds
        or min(*bounds[:2], master.width - bounds[2], master.height - bounds[3]) <= 0
    ):
        raise ValueError("Empty or clipped sprite")
    result = reconstruct(master, 4 // scale, sigma)
    return connected(result)


def reconstruct(master, d=1, sigma=1.22):
    """Uniform linear reconstruction for square review crops and sprite masters."""
    if master.mode != "RGBA" or master.width != master.height or master.width % d:
        raise ValueError("Expected square RGBA with whole blocks")
    n = master.width // d
    rgba = np.array(master, dtype="f") / 255
    rgb = rgba[:, :, :3]
    linear = np.where(rgb > 0.04045, ((rgb + 0.055) / 1.055) ** 2.4, rgb / 12.92)
    rgba[:, :, :3] = linear * rgba[:, :, 3:]
    if sigma:
        # An optional separable reconstruction footprint in master pixels.
        rgba = gaussian_filter(rgba, sigma=(sigma, sigma, 0), truncate=3)
    pixels = rgba.reshape(n, d, n, d, 4).mean((1, 3))
    alpha = pixels[:, :, 3:]
    straight = pixels[:, :, :3] / np.maximum(alpha, 1.0e-9)
    pixels[:, :, :3] = np.where(
        straight > 0.0031308, 1.055 * straight ** (1 / 2.4) - 0.055, 12.92 * straight
    )
    result = np.clip(np.rint(pixels * 255), 0, 255).astype(np.uint8)
    return result


def connected(result):
    labels, count = label(result[:, :, 3] > 0, structure=np.ones((3, 3)))
    sizes = np.bincount(labels.ravel())
    keep = np.argmax(sizes[1:]) + 1
    reject = (labels != keep) & (labels > 0)
    stat = {
        "raw_islands": count - 1,
        "pixels": int(reject.sum()),
        "largest": int(np.max(np.delete(sizes, [0, keep]), initial=0)),
    }
    if stat["largest"] > 32:
        raise ValueError("A separate shape needs inspection")
    result[reject] = 0
    stat["output_islands"] = (
        label(result[:, :, 3] > 0, structure=np.ones((3, 3)))[1] - 1
    )
    return Image.fromarray(result), stat


def filter_masters(
    source, destination, prefix="cost4-", views=("side", "three_quarter")
):
    destination.mkdir(parents=True, exist_ok=True)
    stats = {}
    for view in views:
        with Image.open(source / (prefix + view + ".png")) as master:
            for scale in (1, 2):
                im, stats[f"{view}-{scale}x"] = downsample(master, scale)
                im.save(destination / f"{view}-{scale}x.png")
            master.save(destination / f"{view}-4x.png")
    (destination / "alpha.json").write_text(json.dumps(stats, indent=2))
    return stats


if __name__ == "__main__":
    filter_masters(*map(Path, sys.argv[1:3]), *sys.argv[3:])
