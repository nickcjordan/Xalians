"""Compose two-camera full-skin review sheets and H.264 previews from bake.py --draw."""
import argparse
import json
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFont
import numpy as np

from animate.hypnopet_clips import CHEER, CLIPS, HAPPY, SPRITE_VIEWS, YAWN


INK = '#182d40'
GRAY = '#556777'
TEAL = '#007369'
BG = '#f4f6f8'
W = 2400
COLORS = ['#087f89','#d05530','#7157ae','#a47418']


def label(draw,x,y,text,size=18,color=INK,bold=False):
    font = ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf',size)
    draw.text((x,y),text,font=font,fill=color)


def pair(folder,i,w):
    rgb = np.fromfile(folder/f'{i}.rgb',np.uint8).reshape((2,840,840,3))
    return [Image.fromarray(view).resize((w,w),Image.Resampling.LANCZOS) for view in rgb]


def plots(draw,rows,y):
    def chart(x,top,title,lines,minimum,maximum):
        label(draw,x,top,title,18,INK,True)
        top += 29
        for i in range(3):
            draw.line((x,top+40*i,x+722,top+40*i),fill='#d5dce1')
        for j,line in enumerate(lines):
            last = None
            for i,v in enumerate(line):
                pt = None if v is None else (x+i*722/(len(line)-1),top+80*(maximum-v)/(maximum-minimum))
                if last and pt:
                    draw.line((*last,*pt),fill=COLORS[j],width=3)
                last = pt
    feet = list(rows[0]['feet'])
    for i,k in enumerate(feet):
        label(draw,28+i*112,y,k,17,COLORS[i],True)
    label(draw,545,y,'Slip measures the planted sole patch in world space. Gaps indicate swing.',17,GRAY)
    y += 32
    lift = [r['lift'] for r in rows]
    lo,hi = int(min(lift))-1,int(max(lift))+1
    chart(28,y,f'Pelvis lift  /  {lo} to {hi} mm',[lift],lo,hi)
    for j,title in enumerate(['Sole height','Slip']):
        series = [[r['feet'][k][j] for r in rows] for k in feet]
        peak = max(v or 0 for line in series for v in line)
        scale = max(.01 if j else 5,peak)
        chart(823+790*j,y,f'{title}  /  peak {peak:.4f} mm',series,0,scale)
    for x,title,keys,limits in [(28,'Mouth   -1 to 1',['mouth'],(-1,1)),(823,'Blink   0 to 1',['blink'],(0,1)),
                               (1613,'Glow   0 to 3',['fur_glow','horn_glow','horn_phase'],(0,3))]:
        chart(x,y+131,title,[[r['controls'][key] for r in rows] for key in keys],*limits)
    for j,key in enumerate(['fur','horn','phase']):
        label(draw,1860+j*109,y+131,key,17,COLORS[j],True)


EXTREMES = {
    HAPPY: (0,9,18,32),
    YAWN: (0,27,36,45), CHEER: (5,12,17,19),
    'idle': (0,39,62,100), 'move': (2,5,8,11), 'hurt': (0,2,5,10),
    'guard': (0,6,11,18), 'evade': (2,5,10,14), 'displaced': (1,5,10,13),
    'held': (0,15,18,25), 'faint': (0,26,20,23), 'act.light': (0,6,9,13),
    'act.heavy': (0,11,15,20), 'sig.empathic-steadying': (0,14,21,33),
    'sig.chromatic-horn-trance': (0,23,30,35)}


def ranges(rows):
    result = {}
    for key in rows[0]['points']:
        coords = np.array([r['points'][key] for r in rows])*400
        result[key] = []
        for az,el in SPRITE_VIEWS:
            a,e = np.radians([az,el])
            right = [np.sin(a),np.cos(a),0]
            up = [-np.cos(a)*np.sin(e),np.sin(a)*np.sin(e),np.cos(e)]
            xy = coords@np.array([right,up]).T
            result[key].append(np.linalg.norm(xy[:,None]-xy[None,:],axis=2).max())
    return result


def details(image,folder,rows,y):
    d = ImageDraw.Draw(image)
    indices = EXTREMES.get(folder.name,tuple(np.linspace(0,len(rows)-1,4,dtype=int)))
    for j,index in enumerate(indices):
        label(d,480*j+14,y,f'{round(rows[index]["t"])} ms',22,TEAL,True)
        for k,im in enumerate(pair(folder,index,480)):
            image.paste(im,(480*j,y+35+480*k))
    label(d,1934,y,'Overlay   '+str(round(rows[indices[0]]['t']))+'  /  '+
          str(round(rows[indices[1]]['t']))+' ms',21,INK,True)
    for k,(a,b) in enumerate(zip(pair(folder,indices[0],480),pair(folder,indices[1],480))):
        def wash(im,color):
            m = np.clip((244-np.asarray(im,dtype=float).mean(2))/118,0,1)
            return 255-m[:,:,None]*(255-np.array(color))
        overlay = wash(a,[24,126,190])*wash(b,[235,141,26])/255
        image.paste(Image.fromarray(overlay.astype('B')),(1920,y+35+480*k))
    y += 1005
    label(d,23,y,'Maximum distance between samples in pixels at 400 px/m',20,INK,True)
    for i,view in enumerate(['Landmark','Side','Three-quarter']):
        label(d,22,y+34+i*29,view,18,GRAY)
    for j,(key,pixels) in enumerate(ranges(rows).items()):
        x = 230+j*227
        label(d,x,y+34,key,18,TEAL,True)
        for i,value in enumerate(pixels):
            label(d,x,y+63+i*29,f'{value:.1f}',18)
    label(d,2050,y+34,'Near eye covered (frames)',18,TEAL,True)
    for i in (0,1):
        count = sum(r['eye'][i][0]>0 for r in rows)
        label(d,2050,y+63+i*29,str(count),18)
    if folder.name=='idle':
        label(d,20,y+137,'Blink    /    24 fps',20,INK,True)
        for j,index in enumerate(range(20,28)):
            image.paste(pair(folder,index,300)[1],(300*j,y+168))


def faces(folder,row,w):
    """Follow the muzzle in the two orthographic projections used by Clay."""
    result = []
    nose = np.array(row['points']['nose'])
    for view,(az,el) in zip(pair(folder,row['frame']-1,840),SPRITE_VIEWS):
        a,e = np.radians([az,el])
        right = [np.sin(a),np.cos(a),0]
        up = [-np.cos(a)*np.sin(e),np.sin(a)*np.sin(e),np.cos(e)]
        x = 420+840/.936*(nose@right)+ (42 if az==45 else 70)
        y = 420+840/.936*(.375-nose@up)+12
        left,top = (max(0,min(564,round(c)-138)) for c in (x,y))
        result.append(view.crop((left,top,left+276,top+276)).resize((w,w),Image.Resampling.LANCZOS))
    return result


def expressions(image,folder,rows,y,indices):
    draw = ImageDraw.Draw(image)
    w = min(400,W//len(indices))
    for j,i in enumerate(indices):
        row = rows[i]
        x = (W-w*len(indices))//2+j*w
        cue = ('Home','Open','Widest pant','Close')[j] if folder.name==HAPPY else f'F{i+1}'
        label(draw,x+10,y,f'{cue}   /   {round(row["t"])} ms',22,TEAL,True)
        label(draw,x+10,y+30,f'Mouth {row["controls"]["mouth"]:.3f}     Blink {row["controls"]["blink"]:.2f}',18)
        for v,img in enumerate(faces(folder,row,w)):
            image.paste(img,(x,y+58+v*w))


def seams(base,out,rev,names):
    """Compare evaluated pose matrices and controls with idle frame one."""
    image = Image.new('RGB',(W,135+len(names)*250),'white')
    draw = ImageDraw.Draw(image)
    label(draw,20,8,'HYPNOPET    /    Action boundaries',30,INK,True)
    label(draw,21,52,'Maximum absolute differences from home across all bone matrix elements and keyed controls. '
          'Move, guard and held loop in their own poses. Faint stays down.',21,GRAY)
    for j,title in enumerate(('Home    /    idle F1','First frame','Last frame    /    closing boundary')):
        label(draw,j*800+18,93,title,23,INK,True)
    with np.load(base/'reference.npz',allow_pickle=False) as ref:
        home = json.loads((base/'idle/check.json').read_text())[0]
        for i,name in enumerate(names):
            y = 135+250*i
            rows = json.loads((base/name/'check.json').read_text())
            label(draw,18,y,name,22,TEAL,True)
            for j,(clip,row) in enumerate((('idle',home),(name,rows[0]),(name,rows[-1]))):
                x = 800*j
                k = row['frame']-1
                if j:
                    bone,control = (np.abs(ref[clip+s][k]-ref['idle'+s][0]).max() for s in ('','_controls'))
                    label(draw,x+18,y,f'F{k+1}     /     Bone {bone:.7g}     /     Control {control:.7g}',21,INK,True)
                whole = pair(base/clip,k,200)
                face = faces(base/clip,row,200)
                for col,img in enumerate((whole[0],face[0],whole[1],face[1])):
                    image.paste(img,(x+200*col,y+34))
                if j:
                    draw.line((x,y,x,y+234),fill='#becbd2',width=2)
    image.save(out/f'seams-{rev}.jpg',quality=95,subsampling=0)


def emote_boards(base,out,rev,landing=False):
    """Compare the three one-shots at one scale, then inspect their event poses."""
    views = 'Side 20 / 5     +     Three-quarter 45 / 15     |     Full skin, CPU clay     |     Time in ms'
    w = 374
    count = 8 if landing else 6
    cell = W//count if landing else w
    bottom = 88+3*(2*w+55)
    board = Image.new('RGB',(count*cell,bottom+(465 if landing else 0)),'white')
    pen = ImageDraw.Draw(board)
    label(pen,16,10,'HYPNOPET    /    Emotes at game size',30,INK,True)
    timing = 'Eight equal intervals, sampled at onset' if landing else 'Six equal intervals, sampled at their centers'
    label(pen,16,52,views+'     |     '+timing,20,GRAY)
    for j,name in enumerate((HAPPY,YAWN,CHEER)):
        folder = base/name
        rows = json.loads((folder/'check.json').read_text())
        c = CLIPS[name]
        y = 88+j*(2*w+55)
        for i in range(count):
            k = i*c.frames()//count if landing else int((i+.5)*c.frames()/count+.5)
            label(pen,i*cell+12,y+6,f'{name}    /    {round(rows[k]["t"])}',23,TEAL,True)
            for v,img in enumerate(pair(folder,k,w)):
                # Keep one fixed field per view, including the trailing tips in flight.
                inset = (54,66)[v] if landing else 0
                board.paste(img.crop((inset,0,inset+cell,w)),(cell*i,y+40+v*w))
        if name==HAPPY:
            continue
        if landing:
            for col,k in ([(0,27)] if name==YAWN else [(2,18),(4,19)]):
                for v,img in enumerate(faces(folder,rows[k],400)):
                    x = 400*(col+v)
                    view = 'Side' if v==0 else 'Three-quarter'
                    label(pen,x+10,bottom+3,f'{name}   /   {round(rows[k]["t"])} ms   /   {view}',19,TEAL,True)
                    controls = rows[k]['controls']
                    label(pen,x+10,bottom+30,f'Mouth {controls["mouth"]:.3f}    Blink {controls["blink"]:.2f}',17)
                    board.paste(img,(x,bottom+55))
        if name==YAWN:
            keys = (0,9,20,27,36,45,51,60)
            crops = ((0,'Home'),(9,'Opening starts'),(20,'Smile crossing'),(27,'Peak'),(45,'Close'))
        else:
            keys = (0,5,7,12,17,19,25,30)
            crops = ((0,'Home'),(5,'Opening starts'),(7,'Takeoff'),(12,'Apex'),(17,'Land'))
        image = Image.new('RGB',(W,2060),'white')
        draw = ImageDraw.Draw(image)
        label(draw,18,8,'HYPNOPET    /    '+name,30,INK,True)
        label(draw,710,12,f'{c.ms} ms    /    {c.frames()} frames at 24 fps    /    One shot    /    In place',23)
        label(draw,18,49,views,20,GRAY)
        for i,k in enumerate(keys):
            for v,img in enumerate(pair(folder,k,300)):
                image.paste(img,(300*i,86+300*v))
            events = [key for key,t in c.events.items() if round(t*c.frames()/c.ms)==k]
            label(draw,300*i+10,694,f'{round(rows[k]["t"])} ms   '+ ' '.join(events),21,TEAL if events else GRAY,True)
        for i,(k,title) in enumerate(crops):
            row = rows[k]
            label(draw,480*i+12,747,f'{title}    /    {round(row["t"])} ms',24,TEAL,True)
            mouth = round(row['controls']['mouth'],3) or 0
            label(draw,480*i+12,781,f'Mouth {mouth:.3f}     Blink {row["controls"]["blink"]:.2f}',19)
            for v,img in enumerate(faces(folder,row,480)):
                image.paste(img,(480*i,810+v*480))
        plots(draw,rows,1775)
        image.save(out/f'sheet-{name}-{rev}.jpg',quality=95,subsampling=0)
    board.save(out/f'glance-{rev}.jpg',quality=95,subsampling=0)
    seams(base,out,rev,[YAWN,CHEER])


def sheet(folder,out,rev,video,gif):
    name = folder.name
    clip = CLIPS[name]
    rows = json.loads((folder/'check.json').read_text())
    n = clip.frames()
    assert len(rows)==n+1
    columns = {'move':13,HAPPY:11}.get(name,12)
    stride = 1 if name in ('move',HAPPY) else 2
    frames = list(range(0,n if clip.loop else n+1,stride))
    if not clip.loop and frames[-1]!=n:
        frames.append(n)
    blocks = (len(frames)+columns-1)//columns
    w = min(250,W//min(columns,len(frames)))
    step = w*2+38
    closeups = {'idle':(0,23,40,60,84,101),'move':(0,5,10),HAPPY:(0,6,9,36)}.get(name)
    height = 100+step*blocks+313+1140+(350 if name=='idle' else 0)
    image = Image.new('RGB',(W,height+(880 if closeups else 0)),'white')
    draw = ImageDraw.Draw(image)
    label(draw,25,10,'HYPNOPET    /    '+name,31,INK,True)
    label(draw,840,13,f'{clip.ms} ms    /    {n} frames at 24 fps    /    '+('loop' if clip.loop else 'one shot')+
          f'    /    {clip.travel} mm travel',22)
    if name=='evade':
        label(draw,1784,13,'Peak offset +40 X, +130 Y mm',21,TEAL,True)
    label(draw,26,55,'Full skin     /     CPU clay and amber eye preview     /     Side 20 deg, 5 deg above     /     Front turn 45 deg, 15 deg above     /     Time in ms',19,GRAY)
    for j,i in enumerate(frames):
        x = (j%columns)*w
        y = 90+(j//columns)*step
        for v,img in enumerate(pair(folder,i,w)):
            image.paste(img,(x,y+v*w))
        events = [k if ms==round(rows[i]['t']) else f'{k} {ms}' for k,ms in clip.events.items()
                  if min(frames,key=lambda f:abs(rows[f]['t']-ms))==i]
        if name==HAPPY and i in (9,17,25,32):
            events.append('blink' if i==32 else 'pant')
        label(draw,x+6,y+2*w+4,str(round(rows[i]['t']))+'  '+' '.join(events),17,
              TEAL if events else GRAY,bool(events))
        if events:
            draw.rectangle((x,y,x+w-1,y+2*w),outline=TEAL,width=3)
    plots(draw,rows,95+step*blocks)
    details(image,folder,rows,100+step*blocks+313)
    if closeups:
        expressions(image,folder,rows,height,closeups)
    image.save(out/f'sheet-{name}-{rev}.jpg',quality=92,subsampling=0)
    if gif:
        # GIF time is in centiseconds. Round the accumulated time to avoid drift.
        images = [Image.fromarray(np.hstack(pair(folder,i,360))).quantize(
            colors=256,dither=Image.Dither.NONE) for i in range(n)]
        timing = [10*round(i*100/24) for i in range(n+1)]
        images[0].save(out/f'preview-{name}.gif',save_all=True,append_images=images[1:],
                       duration=list(np.diff(timing).tolist()),loop=0,disposal=2,optimize=False)
    if video:
        with av.open(str(out/f'preview-{name}.mp4'),'w') as movie:
            stream = movie.add_stream('libx264',rate=24)
            stream.thread_count = 2
            stream.width,stream.height,stream.pix_fmt = 720,360,'yuv420p'
            stream.options = {'crf':'15','preset':'fast'}
            for i in range(n):
                pixels = np.hstack(pair(folder,i,360))
                frame = av.VideoFrame.from_ndarray(pixels,format='rgb24')
                movie.mux(stream.encode(frame))
            movie.mux(stream.encode())


def poses(base,out,rev,names):
    image = Image.new('RGB',(1920,62+((len(names)+1)//2)*526),'white')
    draw = ImageDraw.Draw(image)
    label(draw,18,9,'HYPNOPET    /    Key poses     +     Full skin, CPU clay and amber eyes',26,INK,True)
    for i,name in enumerate(names):
        clip = CLIPS[name]
        index = round(clip.key*clip.frames()/clip.ms)
        x,y = (i%2)*960,62+(i//2)*526
        label(draw,x+15,y,f'{name}     /     {round(index*clip.ms/clip.frames())} ms',23,TEAL,True)
        for j,im in enumerate(pair(base/name,index,480)):
            image.paste(im,(x+j*480,y+37))
    image.save(out/f'poses-{rev}.jpg',quality=95,subsampling=0)


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('base',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('revision')
    ap.add_argument('names',nargs='*')
    ap.add_argument('--gif',action='store_true')
    ap.add_argument('--video',action='store_true')
    ap.add_argument('--poses-only',action='store_true')
    ap.add_argument('--seams',action='store_true')
    ap.add_argument('--emotes',action='store_true')
    ap.add_argument('--landing',action='store_true',help='Include landing close-ups on the eight-column emote board')
    args = ap.parse_args()
    names = args.names or list(CLIPS)
    if args.emotes:
        emote_boards(args.base,args.out,args.revision,args.landing)
        raise SystemExit
    poses(args.base,args.out,args.revision,names)
    if args.seams:
        seams(args.base,args.out,args.revision,names)
    if not args.poses_only:
        for name in names:
            sheet(args.base/name,args.out,args.revision,args.video,args.gif)
            print(name,flush=True)
