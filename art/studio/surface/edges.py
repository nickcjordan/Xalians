"""Check the actual 2x product by region including clipped channels and silhouettes."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.coat import ZONES
from surface.metrics import decoded
from surface.sprites import downsample


def inspect(out, master, view):
    ids = decoded(out / f"id-{view}.png")[::2, ::2].max(2)
    product, alpha = downsample(master, 2)
    pixels = np.array(product)
    rgb = pixels[:, :, :3]
    opaque = pixels[:, :, 3] == 255
    dist = distance_transform_edt(pixels[:, :, 3] >= 128)
    border = (dist > 0) & (dist <= 2)

    def median(selection):
        if not selection.any():
            return []
        return np.rint(np.median(rgb[selection], axis=0)).astype(int).tolist()

    result = {}
    for j, k in enumerate(ZONES + ("lids", "eyes")):
        region = ids == j
        inside = region & opaque
        if not inside.any():
            continue
        result[k] = {
            "count": int(inside.sum()),
            "clip": round(float(np.mean(rgb[inside].max(1) == 255)) * 100, 3),
            "median": median(inside),
            "border": int((border & region).sum()),
            "edge": median(border & region),
        }
    return result, alpha


if __name__ == "__main__":
    out, report = map(Path, sys.argv[1:3])
    data = {}
    for view in ("side", "three_quarter"):
        data[view], _ = inspect(out, Image.open(out / f"cost4-{view}.png"), view)
        for k, record in data[view].items():
            if record["clip"] >= 4 or k in (
                "mask",
                "muzzle",
                "bib",
                "sock",
                "tail_tip",
                "tail_root",
                "sole",
                "hind_foot",
            ):
                print(view, k, record)
    report.write_text(json.dumps(data, indent=2))
