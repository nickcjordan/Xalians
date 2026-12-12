"""Compare the yawn at full opening with the accepted export settings on both looks."""
import argparse
from pathlib import Path

from PIL import Image
import numpy as np

from boards import INK, GOLD, on, text, extent, jpg
from emotes import clearance
from export import combine, finish, scaled
from job import read, save
from plan import emote_keys, project
from preflight import check
from sources import check_replacement
from stable_cache import populate


def compare(out):
    before, after = out/"emotes", out/"yawn"
    source, old = read(before/"source.json"), read(before/"measure.json")
    new, look = check_replacement(before, after, source, old)
    cfg = read(out/"halo.json")
    if cfg != read(before/"halo.json"):
        raise ValueError("Apply the same settings to all three outputs")
    if cfg.get("denoise"):
        for folder in (before, after):
            populate(folder, False)
    keys = list(emote_keys(source["rows"], True))
    gaps = check(after, new, keys)
    dest = out/"review/preflight-yawn-2"
    panels = []
    report = {}
    for name, view, i in keys:
        info = new["facings"][view]
        frames = []
        for folder,m in [(before,old),(after,new)]:
            raw = combine(folder/"cache",name,view,i,1,info["canvas"])
            frames.append(finish(raw,m,name,view,i,folder/"cache",[9],cfg)[0])
        k = f"{name}/{view}/{i+1}"
        count = int(np.count_nonzero(np.any(np.asarray(frames[0]) != np.asarray(frames[1]),axis=-1)))
        geom = clearance(new,name,view)
        report[k] = dict(changedPixels=count, margin=gaps[k], geometry=geom)
        print(k, report[k], flush=True)
        large, small = [], []
        for dest_list, factor in [(large,2),(small,4)]:
            images = [scaled(im,factor) for im in frames]
            crop = extent(images,7)
            dest_list.extend(im.crop(crop) for im in images)
        point = new["frames"][name][i]["sockets"]["carry"]
        x,y = (round(v) for v in project(point,info,4))
        box = (x-112,y-110,x+200,y+165)
        w = max(large[0].width+small[0].width+10, 630)
        h = large[0].height
        board = Image.new("RGB",(2*w+52,h+710),INK)
        text(board,16,14,f"Yawn    /    F{i+1}    /    {view}    /    1125 ms",22,bold=True)
        text(board,board.width-16,16,"2x + 1x native    /    9 samples    /    Stable + Full",18,GOLD,True,"rt")
        for j,label in enumerate(("Original v4", "Replacement "+look)):
            left = 16+j*(w+20)
            text(board,left,51,label,19,GOLD,True)
            bg = (27,34,51)
            board.paste(on(large[j],bg),(left,82))
            board.paste(on(small[j],bg),(left+large[j].width+8,82+h-small[j].height))
            text(board,left,99+h,"Mouth    /    2x master crop",18,bold=True)
            close = on(frames[j].crop(box),bg)
            board.paste(close.resize((624,550), Image.Resampling.NEAREST),(left,130+h))
        text(board,16,h+685,f"Raw alpha clearance   {gaps[k]} px    /    Minimum geometry clearance   {geom['pixels']} px    /    4x",16,GOLD)
        jpg(board,dest/(view+".jpg"))
        panels.append(board)
    sheet = Image.new("RGB",(max(p.width for p in panels),sum(p.height for p in panels)),INK)
    top = 0
    for panel in panels:
        sheet.paste(panel,((sheet.width-panel.width)//2,top))
        top += panel.height
    jpg(sheet,dest.with_suffix(".jpg"))
    save(dest.with_suffix(".json"), report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    compare(p.parse_args().out.resolve())
