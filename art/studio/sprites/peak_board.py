"""Compare the approved glow before and after the Stable master cache."""
import argparse
from pathlib import Path

from PIL import Image

from boards import INK, GOLD, on, text, extent, jpg
from depth_board import DARK, LIGHT, STEADY
from export import finish, combine, scaled
from glow_compare import gold_stats
from job import read, save
from plan import FACINGS, layer_path
from stable_cache import cached


def build(out):
    panels, stats = [], {}
    m, cfg = read(out/"measure.json"), read(out/"halo.json")
    cfg.pop("denoise", None)
    cfg.pop("restDepth", None)
    path = out/"review/stable-peak"
    for v in FACINGS:
        cached(out,layer_path(out/"cache",STEADY,v,20,1),True)
        raw = combine(out/"cache",STEADY,v,20,1,m["facings"][v]["canvas"])
        images = [finish(raw.copy(),m,STEADY,v,20,out/"cache",[9],s)[0] for s in (cfg,dict(cfg,denoise="Stable"))]
        if images[0].getchannel("A").tobytes()!=images[1].getchannel("A").tobytes():
            raise ValueError("Stable changed glow coverage")
        cells = [scaled(image,2) for image in images]
        stats[v] = [gold_stats(image) for image in cells]
        print(v,stats[v],flush=True)
        box = extent(cells,9)
        w,h = box[2]-box[0], box[3]-box[1]
        board = Image.new("RGB", (4*w+72, h+90),INK)
        text(board,16,16,f"Steadying   /   F21   /   {v}   /   2x   /   9 samples   /   production E glow",22,bold=True)
        for j in range(4):
            x = 16+j*(w+12)
            board.paste(on(cells[j%2].crop(box),DARK if j<2 else LIGHT),(x,74))
            text(board,x,47,("Previous" if j%2==0 else "Stable before sparkle and glow"),17,GOLD,True)
        jpg(board,path/(v+".jpg"))
        panels.append(board)
    sheet = Image.new("RGB",(max(p.width for p in panels),sum(p.height for p in panels)),INK)
    for j,panel in enumerate(panels):
        sheet.paste(panel,((sheet.width-panel.width)//2, j*panels[0].height))
    jpg(sheet,path.with_suffix(".jpg"))
    save(path.with_suffix(".json"),stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    build(p.parse_args().out)

