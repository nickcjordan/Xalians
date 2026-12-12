"""Compare traced sheet silhouettes with rendered alpha at 1 px per mm."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import (
    binary_closing,
    binary_dilation,
    binary_erosion,
    distance_transform_edt,
)
from scipy.ndimage import label as components

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from surface.boards import PAPER, label

VIEWS = {"front": (1328, 17, 569), "profile": (1187, 29, 178), "back": (1205, 21, 626)}
WINDOWS = {
    "front": {
        "ear": (142, 540, 302, 90),
        "ear tips": (145, 188, 280, 66),
        "cheek gap": (54, 311, 135, 278),
        "shoulder": (51, 278, 116, 247),
        "legs": (6, 155, 90, 61),
        "forefeet": (5, 60, 95, 0),
    },
    "profile": {
        "brow": (-276, 485, -207, 387),
        "muzzle": (-305, 394, -230, 363),
        "chin": (-264, 349, -204, 270),
        "ruff": (-217, 288, -109, 143),
        "saddle": (31, 358, 126, 264),
        "puff": (167, 327, 290, 193),
        "haunch": (162, 211, 270, 131),
        "forefeet": (-236, 65, -43, 0),
        "hind feet": (-5, 92, 267, 0),
    },
    "back": {
        "crown": (38, 581, 147, 482),
        "ear": (155, 497, 315, 115),
        "nape": (41, 339, 115, 260),
        "haunch": (85, 265, 157, 144),
        "rump": (0, 176, 54, 72),
        "hind feet": (32, 93, 197, 0),
    },
}


def trace(path):
    c = np.asarray(Image.open(path).convert("RGB"))
    mask = binary_closing((np.ptp(c, axis=2) > 12) | (c.max(2) < 220), iterations=3)
    # White paint inside the horn, eyes and bib also passes the background threshold.
    # Keep exterior paper and the two enclosed ear-to-body windows in each elevation.
    ids, _ = components(~mask)
    samples = {"front": [(767, 380), (767, 760)], "back": [(681, 455), (681, 795)]}
    paper = [ids[0, 0]] + [
        ids[y, x] for y, x in samples.get(path.stem.split("-")[-1], [])
    ]
    assert 0 not in paper
    return ~np.isin(ids, paper)


def outline(out, refs, run, num):
    rows = []
    board = Image.new("RGB", (2400, 1030), PAPER)
    label(
        board,
        24,
        8,
        "SILHOUETTE    /    gold is the sheet     +     blue is the coat     /     1 px per mm       /       positive if coat covers the sheet contour, negative if it falls short",
        25,
    )
    for j, (view, (floor, apex, center)) in enumerate(VIEWS.items()):
        key = "side" if view == "profile" else view
        mask = trace(refs / f"sheet-view-{key}.png")
        px = (floor - apex) / 650
        anchor = 127 if key == "side" else 400
        ref = np.array(
            Image.fromarray(mask).transform(
                (800, 800),
                Image.Transform.AFFINE,
                (px, 0, center - anchor * px, 0, px, floor - 720 * px),
            )
        )
        coat = (
            np.asarray(
                Image.open(out / (view + ".png"))
                .convert("RGBA")
                .resize((800, 800), Image.Resampling.LANCZOS)
            )[:, :, 3]
            > 127
        )
        coat = binary_closing(coat, iterations=2)
        edge = ref & ~binary_erosion(ref)
        actual = coat & ~binary_erosion(coat)
        signed = distance_transform_edt(coat) - distance_transform_edt(~coat)
        rgb = np.full((800, 800, 3), 255, dtype=np.uint8)
        rgb[ref] = [253, 245, 232]
        rgb[coat & ~ref] = [222, 241, 248]
        rgb[binary_dilation(edge)] = [206, 126, 30]
        rgb[binary_dilation(actual)] = [18, 100, 152]
        board.paste(Image.fromarray(rgb), (j * 800, 42))
        label(
            board,
            j * 800 + 29,
            842,
            ("LEVEL PROFILE" if view == "profile" else key.upper())
            + "    /    median gap, mm",
            21,
        )
        for i, (part, (l, t, r, b)) in enumerate(WINDOWS[view].items()):
            region = np.s_[720 - t : 720 - b, 400 + l : 400 + r]
            delta = signed[region][edge[region]]
            if not len(delta):
                continue
            med = float(np.median(delta))
            label(
                board,
                j * 800 + 28 + 250 * (i % 3),
                886 + 36 * (i // 3),
                f"{part}    {med:+.1f}",
                19,
            )
            rows.append(
                f"|{key}|{part}|{med:+.1f}|{np.median(abs(delta)):.1f}|{len(delta)}|"
            )
    board.save(run / f"outline-{num}.jpg", quality=94, subsampling=0)
    (run / "outline.md").write_text(
        "# Furred outline\n\nRegister each sheet by 650 mm horn to floor, midline in front and rear, nose in profile. Side means level profile, independent of the product side camera. Camera projection is fixed at one pixel per mm. At the sheet outline in each visible window, measure signed distance to the nearest rendered alpha contour. Positive means the sheet boundary is inside the coat. These distances include the effect of mouth posture. The sheet shows an open smile, so the chin distance against the closed home pose includes the jaw movement. A positive side puff value includes the offset between the two rump positions. Front cheek and shoulder and back haunch windows sample the gap beside the ear. A filled gap can produce a large distance to the next opening. Windows include anatomy and silhouette shifts, so these are guides for grooming.\n\n|View|Region|Median mm|Median absolute mm|Samples|\n|---|---|---:|---:|---:|\n"
        + "\n".join(rows)
        + "\n"
    )


if __name__ == "__main__":
    outline(*map(Path, sys.argv[1:4]), sys.argv[4])
