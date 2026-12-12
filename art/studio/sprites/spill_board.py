"""Compare spill and hair-tip light on the nine-sample Run B masters."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image

from boards import INK, GOLD, MUTED, text, jpg, extent, on
from depth_board import STEADY, HEAVY, DARK, LIGHT
from export import combine, scaled
from job import read, save
from plan import FACINGS, layer_path
from sparkle import eye_regions
from spill import maps, paint


def source(out, m, key):
    name, i, view = key
    row = m["frames"][name][i]
    facing = m["facings"][view]
    power = row["controls"]["fur_glow"]
    with Image.open(out/"frames"/name/view/f"{i//2:04}.png") as im:
        image = im.convert("RGBA")
    paths = [layer_path(out/"cache",name,view,i,n) for n in [1,2]]
    coverage = combine(out/"cache",name,view,i,2,facing["canvas"],[3,6]).getchannel("A")
    eyes = eye_regions(row,facing,4,read(out/"halo.json")["sparkleClamp"])
    masks = maps(image,coverage,paths,[3,6],4,power,eyes)
    return image, masks


def medians(im, masks):
    if masks is None:
        return [None,None]
    data = np.asarray(im)[masks[0]][:,:,:3]
    return [np.rint(np.median(data[sel],axis=0)).astype(int).tolist() if sel.any() else None for sel in masks[1:3]]

WIDTH = 2320
CHOICES = {"A":(0,0), "B":(.5,0), "C":(1,0), "D":(1,1), "E":(1,.5)}
TITLES = {"A":"Production", "B":"Light spill", "C":"Strong spill",
          "D":"Strong spill + full rim", "E":"Strong spill + half rim"}
PICK = "E"


def caption(values):
    def rgb(row):
        return ", ".join(map(str,row)) if row else "no samples"
    return f"Ivory   {rgb(values[0])}       /       Gold tips   {rgb(values[1])}"


def compare(out, m, key, ref, info):
    name, index, view = key
    raw, masks = source(out,m,key)
    options = [("A","B"),("C","D"),("E","A"),("D","E")] if name == STEADY else [("A",PICK)]
    title = f"{name}    /    F{index+1}    /    {view}"
    stats, large, small = {}, {}, {}
    for letter in dict.fromkeys(s for pair in options for s in pair):
        image = paint(raw, masks, *CHOICES[letter])
        if image.getchannel("A").tobytes() != raw.getchannel("A").tobytes():
            raise ValueError("Changed coverage")
        stats[letter] = medians(image,masks)
        large[letter], small[letter] = scaled(image,2), scaled(image,4)
    info[title] = stats
    print(title,stats,flush=True)
    a,b = extent(large.values(),7),extent(small.values(),4)
    h = a[3]-a[1]
    per = h+110
    board = Image.new("RGB",(WIDTH,68+per*len(options)),INK)
    text(board,26,17,title,24,bold=True)
    text(board,WIDTH-26,17,"IVORY SPILL    /    9 samples    /    2x + 1x",21,GOLD,True,"rt")
    for row,pair in enumerate(options):
        light = row == 3
        y = 104+per*row
        pic = ref.copy()
        pic.thumbnail((554,h),Image.Resampling.LANCZOS)
        board.paste(pic,((594-pic.width)//2,y+(h-pic.height)//2))
        text(board,26,y-32,"Reference",18)
        text(board,26,y+h+12,"4x median RGB    /    ivory within 12 px    /    gold edge within 2 px",16,MUTED)
        for i,letter in enumerate(pair):
            x = 602 + 849*i
            note = f"{letter}     {TITLES[letter]}" + ("     /     light ground" if light else "")
            if letter==PICK:
                note += "     /     recommended"
            color = GOLD if letter==PICK else "#faf8f4"
            text(board,x,y-32,note,18,color,True)
            full, game = large[letter].crop(a),small[letter].crop(b)
            if full.width+game.width+10 > 849:
                raise ValueError("Comparison pair too wide")
            bg = LIGHT if light else DARK
            board.paste(on(full,bg),(x,y))
            board.paste(on(game,bg),(x+full.width+7,y+h-game.height))
            text(board,x,y+h+12,caption(stats[letter]),17,color)
    return board


def ramp(out, m, view, info):
    frames = []
    for i in (0,10,14,20):
        key = (STEADY,i,view)
        raw, masks = source(out,m,key)
        im = paint(raw,masks,*CHOICES[PICK])
        if not i and raw.tobytes() != im.tobytes():
            raise ValueError("Rest changed")
        level = m["frames"][STEADY][i]["controls"]["fur_glow"]
        stats = medians(im,masks)
        info[f"{view}-F{i+1}"] = stats
        frames.append((i+1,level,scaled(im,4),stats))
    box = extent([f[2] for f in frames],10)
    board = Image.new("RGB",(WIDTH,box[3]-box[1]+174),INK)
    text(board,26,15,f"Steadying    /    {view}    /    {PICK}    /    1x ramp",23,GOLD,True)
    for j,(n,level,im,stats) in enumerate(frames):
        x = 24+j*570
        sample = im.crop(box)
        text(board,x,64,f"F{n}     /     coat {level:.3f}",18,bold=True)
        board.paste(on(sample,DARK),(x,94))
        text(board,x,105+sample.height,caption(stats),16)
    text(board,26,board.height-33,"Rest uses the color of non-emitting ivory for the measurement only. Eye disks and visible horn are excluded. All distances use 1x pixels.",16,MUTED)
    return board


def build(out, reference):
    m = read(out/"measure.json")
    export = read(out/"export.json")
    if export["stage"]!="A" or set(export["passes"].values())!={2} or not export["halo"].get("glowDepth"):
        raise ValueError("Use Run B product 3 as the baseline")
    with Image.open(reference) as im:
        ref = im.convert("RGB")
    panels, info = {}, {}
    keys = [(STEADY,20,v) for v in FACINGS]
    for name in (HEAVY, "act.light"):
        seq = m["frames"][name]
        peak = max(range(0,len(seq),2),key=lambda i:seq[i]["controls"]["fur_glow"])
        keys.append((name,peak,FACINGS[1]))
    for key in keys:
        panels[f"{key[0]}-{key[-1]}"] = compare(out,m,key,ref,info)
    for view in FACINGS:
        panels[f"ramp-{view}"] = ramp(out,m,view,info)
    folder = out/"review"/"glow-spill-1"
    sheet = Image.new("RGB",(WIDTH,sum(im.height for im in panels.values())),INK)
    y = 0
    for label, panel in panels.items():
        jpg(panel,folder/(label+".jpg"))
        sheet.paste(panel,(0,y))
        y += panel.height
    jpg(sheet,folder.with_suffix(".jpg"))
    save(folder.with_suffix(".json"),dict(pick=PICK,variants=CHOICES,medianRGB=info))
    print(sheet.size,flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("reference",type=Path)
    args = parser.parse_args()
    build(args.out,args.reference)

