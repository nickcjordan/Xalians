"""Build and validate the lossless deliverable and measure a separate temporary WebP trial."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from export import publish
from job import read, save
from plan import FACINGS
from transfer import digest

ATLAS = Path(__file__).resolve().parents[1] / "atlas"
PROFILE = dict(name="studio-hd", scales=[1, 2], facings=list(FACINGS), clips="all",
               sheetFormat="webp-lossless", maxSheetPx=4096)


def run(script, *args, allow_quality_failure=False):
    result = subprocess.run([sys.executable, str(ATLAS / script), *map(str, args)],
                            capture_output=True, text=True)
    print(result.stdout + result.stderr, flush=True)
    if result.returncode:
        reasons = result.stderr.removeprefix("FAIL\n").strip().splitlines()
        if not (allow_quality_failure and reasons and
                all(re.fullmatch(r"[12]x: PSNR [0-9.]+ dB, worst alpha difference 0", s) for s in reasons)):
            raise RuntimeError(f"{script} failed")
    return result.stdout + result.stderr


def scores(log):
    scores = re.findall(r"^\s*([12])x\s+\d+\s+[\d.]+\s+\d+\s+\d+\s+[\d.]+%\s+([\d.]+|inf)\s+0\s+",
                        log, re.MULTILINE)
    if len(scores) != 2:
        raise ValueError("Missing quality measurements")
    return dict(scores)


def match_timeline(source, manifest):
    if set(source) != set(manifest):
        raise ValueError("Lossless clip set differs from the export")
    for name, clip in source.items():
        if any(clip[key] != manifest[name][key] for key in ("frameCount", "fps", "durationMs", "loop")):
            raise ValueError(f"Lossless timing differs from the export for {name}")


def provenance(out):
    """Tie the validated lossless pages to this export and full-rate timeline."""
    folder = out / "atlas"
    log = out / "review/studio-hd-validation.txt"
    if not log.read_text(encoding="utf-8").strip().endswith("PASS"):
        raise ValueError("Lossless atlas did not pass validation")
    inputs = [out / "export.json", out / "frames/frames.json", folder / "profile.json", log]
    for name, expected in read(out/"export.json").get("finishInputs", {}).items():
        if digest(out/name) != expected:
            raise ValueError("Finish settings changed after export")
        inputs.append(out/name)
    clips = read(out / "frames/frames.json")["clips"]
    for scale in (1, 2):
        path = folder / f"{scale}x/atlas.json"
        manifest = read(path)
        match_timeline(clips, manifest["clips"])
        inputs.append(path)
        for page in manifest["pages"]:
            if digest(path.parent / page["file"]) != page["sha256"]:
                raise ValueError("Lossless page changed after validation")
    return {p.relative_to(out).as_posix(): digest(p) for p in inputs}


def verified(out):
    hashes = provenance(out)
    if hashes != read(out / "review/lossless-inputs.json"):
        raise ValueError("Lossless validation is stale. Repack before continuing.")
    return hashes


def viewer(out):
    run("viewer/build_embed.py", out)
    (out / "index.html").write_text("""<!doctype html>
<html lang="en" data-theme="dark">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hypnopet | Studio HD</title>
<link rel="stylesheet" href="viewer-embed.css">
<style>
body{background:#101824;color:#faf8f4;font:16px system-ui;margin:0 auto;padding:20px;max-width:1450px}
header{display:flex;align-items:baseline;gap:20px;margin:0 0 18px}
h1{font-size:24px;margin:0} small{letter-spacing:.1em;color:#ffcc70}
main{--viewer-height:clamp(400px,70vh,950px)}
</style>
<header><h1>Hypnopet</h1><small>STUDIO HD &nbsp; / &nbsp; MOTION REVIEW</small></header>
<main></main>
<script src="viewer-embed.js"></script>
<script>
const host = document.querySelector('main');
XaliansAtlasViewer.mount(host, {atlasBase:'./atlas', controls:'full'})
  .catch(error => { host.textContent = error.message; });
</script>
</html>
""", encoding="utf-8")


def pack(out, workers=2, quick=False):
    folder = out / "review"
    folder.mkdir(exist_ok=True)
    options = ["--jobs", workers]
    validate = ["--frames", out / "frames", *options]
    if read(out / "export.json")["stage"] == "R":
        validate.append("--allow-missing")
    for lossy in ((False,) if quick else (False, True)):
        name = "q90" if lossy else "studio-hd"
        profile = out / f"{name}.json"
        save(profile, dict(PROFILE, sheetFormat="webp", quality=90) if lossy else PROFILE)
        with TemporaryDirectory(dir=out) as tmp:
            target = Path(tmp) / "atlas"
            log = run("pack.py", out / "frames", target, "--profile", profile, *options)
            report = read(out/"export.json")
            if report.get("halo", {}).get("denoise"):
                path = target/"profile.json"
                profile = dict(read(path), spriteFinish=report["halo"], lookByClip=report.get("lookByClip", {}))
                if report.get("frameSources"):
                    profile["frameSources"] = report["frameSources"]
                    profile["lookBySource"] = ({".": report["singleLook"]} if "singleLook" in report else
                                               {".": "v4", "yawn": "v4b", "full-rate": "v4b"})
                if "repairMasters" in report:
                    profile["lookBySource"] = {".": report["baseLook"], "repair": "v6"}
                    profile["repairMasters"] = report["repairMasters"]
                    profile["closedMasters"] = report["closedMasters"]
                if "liningMasters" in report:
                    profile["closedMasters"] = report["closedMasters"]
                    profile["liningMasters"] = report["liningMasters"]
                save(path, profile)
            log += run("validate.py", target, *validate, allow_quality_failure=lossy)
            (folder / f"{name}-validation.txt").write_text(log, encoding="utf-8")
            if not lossy:
                publish(target, out / "atlas", "profile.json")
                save(folder / "lossless-inputs.json", provenance(out))
                viewer(out)
                runtime = Path(__file__).resolve().with_name("check_runtime.mjs")
                checks = subprocess.check_output(["node", str(runtime), str(out)], text=True)
                (folder / "runtime-check.json").write_text(checks, encoding="utf-8")
            else:
                original = read(out / "atlas/profile.json")["totalBytes"]
                sizes = read(target / "profile.json")["totalBytes"]
                save(folder / "q90.json",
                     {s: dict(bytes=sizes[s], saved=original[s]-sizes[s], psnrDb=score) for s, score in scores(log).items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--quick", action="store_true")
    a = p.parse_args()
    pack(a.out.resolve(), a.jobs, a.quick)
