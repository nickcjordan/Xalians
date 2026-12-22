"""After S3, N1 and N2: compare CPU and GPU masters against the seed-to-seed noise floor, at master and at
delivered size (4x box on premultiplied pixels). Prints the table and writes floor.json in the working folder.
Paths are the gpu1 trial's; NumPy and Pillow only, no Blender."""
import json, sys, itertools
from pathlib import Path
import numpy as np
from PIL import Image
R = Path("C:/dev/art-data/studio-lean/runs/gpu1"); E = Path("C:/dev/art-data/studio/blockout/hypnopet/sprites/v1/run-e/cache")
def load(p):
    a = np.asarray(Image.open(p).convert("RGBA"), dtype=np.float64)
    a[..., :3] *= a[..., 3:4] / 255.0           # premultiplied, so a box filter is fair
    return a
def small(a):
    h, w, c = a.shape; return a[:h//4*4, :w//4*4].reshape(h//4, 4, w//4, 4, c).mean((1, 3))
def diff(a, b):
    cov = (a[..., 3] > 0) | (b[..., 3] > 0); d = (b - a)[cov]
    return dict(mad=[round(x, 2) for x in np.abs(d).mean(0)], signed=[round(x, 3) for x in d.mean(0)], over3=round(float((np.abs(d[:, :3]).max(1) > 3).mean()) * 100, 1), covered=int(cov.sum()))
v = "idle/side/0000"
imgs = dict(C1=load(E / v / "001.png"), C2=load(R / "N2/frames" / v / "002.png"), G1=load(R / "S3/frames" / v / "001.png"), G2=load(R / "N1/frames" / v / "002.png"))
print("size", imgs["C1"].shape)
out = dict(floor={})
for scale, f in (("master", lambda a: a), ("delivered", small)):
    for a, b in itertools.combinations(imgs, 2):
        d = diff(f(imgs[a]), f(imgs[b])); out["floor"][f"{scale} {a}-{b}"] = d
        print(scale, a, b, d)
views = json.loads((R / "views-all.json").read_text())
rows = [json.loads(l) for l in (R / "S3/frames/times.jsonl").read_text().splitlines()]
allv = []
for view, row in zip(views, rows):
    rel = Path(view["clip"]) / view["facing"] / f"{view['index']:04}" / "001.png"
    c, g = load(E / rel), load(R / "S3/frames" / rel)
    m, s = diff(c, g), diff(small(c), small(g))
    allv.append(dict(label=view["label"], facing=view["facing"], cpuSeconds=view["cpuSeconds"], gpuSeconds=row["seconds"], gpuPath=row["log"]["pathTracing"],
                     cpuEye=view.get("cpuEyePixels"), gpuEye=row.get("eyePixels"), lid=row.get("lidState"), master=m, delivered=s))
out["views"] = allv
import statistics as st
print("delivered mad RGB mean over views", [round(st.mean(r["delivered"]["mad"][i] for r in allv), 2) for i in range(4)])
print("delivered signed mean over views", [round(st.mean(r["delivered"]["signed"][i] for r in allv), 3) for i in range(4)])
print("master signed mean over views", [round(st.mean(r["master"]["signed"][i] for r in allv), 3) for i in range(4)])
print("delivered over3 pct range", min(r["delivered"]["over3"] for r in allv), max(r["delivered"]["over3"] for r in allv))
print("eye", [(r["label"], r["facing"][:2], r["cpuEye"], r["gpuEye"]) for r in allv])
print("cpu mean", round(st.mean(r["cpuSeconds"] for r in allv), 2), "gpu mean", round(st.mean(r["gpuSeconds"] for r in allv), 2), "gpu path", round(st.mean(r["gpuPath"] for r in allv), 2))
Path("floor.json").write_text(json.dumps(out, indent=1))
