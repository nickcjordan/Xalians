"""Compare lower-band gold and ivory against the approved drawings."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

from boards import INK, GOLD, on, jpg, extent, text
from depth_board import DARK, LIGHT, STEADY, HEAVY
from export import combine, finish, scaled
from job import read, save
from plan import layer_path, FACINGS
from rest import shade_map, apply_rest
from sparkle import eye_regions


def bands(image):
    a = np.asarray(image)
    rgb = a[a[:,:,3]>200,:3].astype("f")
    hi,lo = rgb.max(1),rgb.min(1)
    red,green,blue = rgb.T
    hue = 60*(green-blue)/np.maximum(1,hi-lo)
    s = (hi-lo)/np.maximum(1,hi)
    result = {}
    for label,key in [("gold",(red==hi)&(hue>=18)&(hue<=52)&(s>.30)), ("ivory",(s<.24)&(hi>158.1))]:
        colors = rgb[key]
        light = colors @ np.array([.299,.587,.114], dtype="f")
        ordered = colors[np.argsort(light)]
        means = [np.rint(v.mean(0)).astype(int).tolist() for v in np.array_split(ordered,5)]
        result[label] = means
        if label == "gold":
            result["dark"] = np.rint(ordered[:len(ordered)//20].mean(0)).astype(int).tolist()
    return result


def original(out,m,cfg,name,v,i):
    row = m["frames"][name][i]
    info = m["facings"][v]
    power = row["controls"]["fur_glow"]
    frame = combine(out/"cache",name,v,i,1,info["canvas"])
    if cfg.get("denoise"):
        from stable_cache import cached
        cached(out,layer_path(out/"cache",name,v,i,1),True)
    image = finish(frame,m,name,v,i,out/"cache",[9],cfg)[0]
    path = layer_path(out/"cache",name,v,i,1)
    eyes = eye_regions(row,info,4,cfg["sparkleClamp"])
    return image,shade_map(image,path,4,power,eyes)


def caption(seq):
    return "      ".join("/".join(str(c) for c in val) for val in seq)


def drawing(path):
    with Image.open(path) as im:
        image = im.convert("RGB")
    data = np.asarray(image)
    ys,xs = np.where(data.min(2)<218)
    return image.crop((max(0,min(xs)-7),max(0,min(ys)-7),max(xs)+8,max(ys)+8))


def glow(out,m,cfg,name,i,v):
    key = f"{name}-{v}-F{i+1}"
    power = m["frames"][name][i]["controls"]["fur_glow"]
    before,fields = original(out,m,cfg,name,v,i)
    after = apply_rest(before,fields,1,1)
    equal = before.tobytes()==after.tobytes()
    if name == STEADY and not equal:
        raise ValueError("Peak changed")
    views = [scaled(im,f) for im in (before,after) for f in (2,4)]
    h = 0
    for j in (0,1):
        box = extent(views[j::2],6)
        for k in (j,j+2):
            views[k] = views[k].crop(box)
            h = max(h,views[k].height)
    w = views[0].width+views[1].width+18
    panel = Image.new("RGB",(2*w+46,h+107),INK)
    fade = 1-min(1,max(0,(power-1)/1.69))
    text(panel,16,14,f"{name}    /    F{i+1}    /    {v}    /    coat {power:.4f}    /    rest weight {fade:.3f}",21,bold=True)
    for j in (0,1):
        x = 16+(w+12)*j
        text(panel,x,49,("Stable + E","Stable + E + full rest depth")[j],17,GOLD,True)
        panel.paste(on(views[j*2],DARK),(x,80))
        panel.paste(on(views[j*2+1],DARK),(x+views[0].width+8,80+h-views[1].height))
    return key,panel,dict(level=power,weight=fade,identical=equal)


def build(out,refs,mid):
    cfg = read(out/"halo.json")
    cfg.pop("restDepth",None)
    m = read(out/"measure.json")
    source = {v:original(out,m,cfg,"idle",v,0) for v in FACINGS}
    reference = [drawing(refs/("sheet-view-"+s+".png")) for s in ("front","side")]
    panels,stats = {},{}
    for label, gold, ivory in (("Off",0,0),("Half",.5,1),("Full",1,1),("One and a half",1.5,1)):
        tiles = []
        rows = {}
        for v in reversed(FACINGS):
            im,f = source[v]
            new = apply_rest(im,f,gold,ivory)
            if new.getchannel("A").tobytes()!=im.getchannel("A").tobytes():
                raise ValueError("Coverage changed")
            if new.tobytes()!=apply_rest(im,f,gold,ivory).tobytes():
                raise ValueError("Unstable rest color")
            large = scaled(new,2)
            small = scaled(new,4)
            rows[v] = bands(large)
            tiles.append((large.crop(extent([large],5)),small.crop(extent([small],5))))
        stats[label] = rows
        print(label,rows["three_quarter"],flush=True)
        h = max(t[0].height for t in tiles)
        w = 2656
        board = Image.new("RGB",(w,h+234),INK)
        text(board,18,14,f"{label}     /     gold {gold:g}     /     ivory {ivory:g}     /     Stable",23,GOLD,True)
        text(board,w-18,17,"Idle   /   F1   /   9 samples   /   2x and 1x native",19,anchor="rt")
        x = 16
        views = [("3Q   /   2x",on(tiles[0][0],DARK)),("Side   /   2x",on(tiles[1][0],DARK)),
                 ("3Q   /   1x",on(tiles[0][1],DARK)),("Side   /   1x",on(tiles[1][1],DARK)),
                 ("3Q   /   2x   /   light",on(tiles[0][0],LIGHT))]
        free = w-sum(tile.width+7 for _,tile in views)-50
        for name,pic in zip(("Sheet   /   front","Sheet   /   side"),reference):
            im = pic.copy()
            im.thumbnail((free//2,h),Image.Resampling.LANCZOS)
            views.append((name,im))
        for name,tile in views:
            text(board,x,53,name,16,bold=True)
            board.paste(tile,(x,79+h-tile.height))
            x += tile.width+7
        for j,v in enumerate(reversed(FACINGS)):
            x,y = 18+1320*j,h+97
            info = rows[v]
            text(board,x,y,v+"    /    2x mean RGB    /    dark to light",18,bold=True)
            text(board,x,y+32,"Gold       "+caption(info["gold"])+"       /       low 5%    "+caption([info["dark"]]),18,GOLD)
            text(board,x,y+62,"Ivory       "+caption(info["ivory"]),18)
        text(board,18,h+199,"Five luma bands    /    gold H 18 to 52, S > 0.30    /    ivory S < 0.24, V > 0.62    /    alpha > 200    /    no background",16)
        panels[label.replace(" ","-")] = board
    for n,i in ((HEAVY,16),mid,(STEADY,20)):
        for v in (FACINGS if n==STEADY else ["three_quarter"]):
            key,board,values = glow(out,m,cfg,n,i,v)
            panels[key] = board
            stats[key] = values
            print(key,values,flush=True)
    base = out/"review/rest-depth-1"
    sheet = Image.new("RGB",(2656,sum(t.height for t in panels.values())),INK)
    y = 0
    for name, panel in panels.items():
        jpg(panel,base/f"{name}.jpg")
        sheet.paste(panel,((sheet.width-panel.width)//2,y))
        y += panel.height
    save(base.with_suffix(".json"),stats)
    jpg(sheet,base.with_suffix(".jpg"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("refs",type=Path)
    p.add_argument("--early",action="store_true")
    args = p.parse_args()
    build(args.out,args.refs,("act.light",10) if args.early else (HEAVY,14))
