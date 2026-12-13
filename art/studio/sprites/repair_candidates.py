"""Map the lid and glow review to source, atlas and shared master frames."""
from pathlib import Path
import argparse

from job import read
from single_scene import routing, verify_plan


def ranges(ids):
    runs = []
    for n in sorted(set(ids)):
        if runs and n == runs[-1][1]+1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(str(l) if l == r else f"{l}-{r}" for l, r in runs) or "none"


def classify(frame):
    blink = frame["controls"]["blink"]
    glow = frame["controls"]["fur_glow"]
    return blink >= 1, .5 <= blink < 1, glow > 2


def build(out):
    m, source = read(out/"measure.json"), read(out/"source.json")
    verify_plan(out, source, m)
    routes = [routing(out, source["rows"], m, stage) for stage in ("A", "B")]
    lines = ["# Hypnopet repair candidates", "",
             "Run D, look v5, clips v5. Both facings use the same frame numbers. The frames below are for later review. "
             "Source frames are one-based at 24 fps. Fully closed uses blink at 1. Mostly closed includes every "
             "other blink of at least 0.5, a conservative bound. High glow uses fur_glow strictly above 2.0. "
             "The tests use the unrounded evaluated controls. Ranges include both ends.", "",
             "|Clip|Fully closed|Mostly closed|High glow|Both lid and glow|",
             "|---|---|---|---|---|"]
    timeline = ["|Clip|All source candidates|Product 1 frames|Product 2 frames|Master source frames|",
                "|---|---|---|---|---|"]
    counts = [0]*8
    detail = ["|Clip|Source F|Blink|Fur glow|Product 1 F|Product 2 F|Master F|",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for name, seq in m["frames"].items():
        groups = [set() for _ in range(4)]
        mapped = [{i: j for j, i in enumerate(route[name], 1)} for route in routes]
        selected = [set() for _ in range(4)]
        for i, frame in enumerate(seq):
            full, mostly, glow = classify(frame)
            if not (full or mostly or glow):
                continue
            for ids, keep in zip(groups, (full, mostly, glow, (full or mostly) and glow)):
                if keep:
                    ids.add(i+1)
            a, b = [mapping.get(i) for mapping in mapped]
            master = routes[1][name][i][1]+1 if b else None
            if a and routes[0][name][i][1]+1 != master:
                raise ValueError("Inconsistent source for shared frames")
            for ids, key in zip(selected, (i+1, a, b, master)):
                if key is not None:
                    ids.add(key)
            controls = frame["controls"]
            detail.append(f"|{name}|{i+1}|{controls['blink']:.6f}|{controls['fur_glow']:.6f}|"
                          f"{a or '-'}|{b or '-'}|{master or '-'}|")
        lines.append("|"+name+"|"+"|".join(map(ranges, groups))+"|")
        timeline.append("|"+name+"|"+"|".join(map(ranges, selected))+"|")
        counts = [n+len(group) for n, group in zip(counts, groups+selected)]
    full, mostly, glow, both, union, first, second, raw = counts
    assert full+mostly+glow-both == union
    lines += ["", f"{full} fully closed, {mostly} mostly closed and {glow} high glow. "
              f"{both} meet both tests, giving {union} distinct source poses.", "",
              "## Affected output", "",
              "Product frame numbers are one-based within each clip at its packed rate. "
              "Product 1 uses 12 fps. Product 2 keeps idle and held at 12 fps and all others at 24 fps. "
              "Master F is the one-based source of the cached image after exact holds are shared. "
              "Subtract one to locate the zero-based cache directory. A dash means the pose is unsampled.", "",
              *timeline, "", f"Across both facings, {first*2} product 1 views and {second*2} product 2 views "
              f"depend on {raw*2} distinct production masters. The two products share masters.", "",
              "The side cheek sliver at cheer F13 and the flat brown far hind leg in three-quarter "
              "are separate visual findings. These two control tests cannot identify them.", "",
              "## Individual frames", "", *detail]
    (out/"repair-candidates.md").write_text("\n".join(lines)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    build(parser.parse_args().out.resolve())
