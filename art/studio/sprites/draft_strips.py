"""Build temporary 1x strips only from complete, Stable-cached clips during rendering."""
import argparse
from pathlib import Path

from boards import PAGE_DARK
from export import combine, finish, scaled
from job import read
from plan import FACINGS, layer_path, samples
from review import strip
from single_scene import routing
from stable_cache import verify
from transfer import digest


class Draft:
    scale = 1
    single = True
    dark = PAGE_DARK

    def __init__(self, out, stage):
        self.out = out
        self.title = "Run E" if "matteReference" in read(out/"single-scene.json") else "Run D"
        self.measure = read(out/"measure.json")
        self.config = read(out/"halo.json")
        self.clips = {}
        rows = read(out/"source.json")["rows"]
        self.paths = routing(out, rows, self.measure, stage)
        for r in rows:
            key = r["name"]
            ids = samples(r, stage)
            self.clips[key] = dict(fps=24 if stage == "B" and key not in ("idle", "held") else 12,
                                   frameCount=len(ids), durationMs=r["durationMs"], markers=r["events"])

    def ready(self, name):
        for folder, i in self.paths[name].values():
            for view in FACINGS:
                if not layer_path(folder/"stable", name, view, i, 1).with_suffix(".json").exists():
                    return False
        return True

    def cell(self, name, view, index):
        src = index*(24//self.clips[name]["fps"])
        folder, i = self.paths[name][src]
        size = self.measure["facings"][view]["canvas"]
        raw = combine(folder/"cache", name, view, i, 1, size)
        frame, _, _ = finish(raw, self.measure, name, view, i, folder/"cache", [9], self.config)
        return scaled(frame, 4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("stage", choices=["A", "B"])
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    verify(args.out)
    draft = Draft(args.out, args.stage)
    folder = args.out/"drafts"/digest(args.out/"halo.json")[:12]
    folder.mkdir(parents=True, exist_ok=True)
    number = 1 if args.stage == "A" else 2
    for name in draft.clips:
        target = folder/f"strip-{name}-{number}.jpg"
        if (args.refresh or not target.exists()) and draft.ready(name):
            strip(draft, name, number, folder)
            print(target, flush=True)
