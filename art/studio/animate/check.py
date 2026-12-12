"""Validate full-skin bake results, compose the metric table and verify decoded previews."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

import av
from PIL import Image, ImageSequence
import numpy as np

from animate.hypnopet_clips import CHEER, CLIPS, YAWN, manifest, sample
from animate.ear_motion import WAVES


def ear_metrics(reference,name,side):
    """Chord over arc length at peak tip speed, using the saved pose matrices."""
    bones = reference['bones'].tolist()
    indices = [bones.index(f'ear{i}_{side}') for i in range(1,5)]
    pose = reference[name][:,indices]
    # The fitted V39 terminal link has no child. Reconstruct its end
    # from its rest length along the posed local Y axis.
    length = np.linalg.norm([.007,.078,-.1695])
    tip = pose[:,-1,:3,3]+pose[:,-1,:3,1]*length
    chain = np.concatenate((pose[:,:,:3,3],tip[:,None]),axis=1)
    speed = np.linalg.norm(np.diff(chain,axis=0),axis=2)
    i = int(speed[:,-1].argmax())+1
    lag = i-1-int(speed[:,0].argmax())
    if CLIPS[name].loop:
        n = len(speed)
        lag = (lag+n//2)%n-n//2
    arc = np.linalg.norm(np.diff(chain[i],axis=0),axis=1).sum()
    ratio = np.linalg.norm(chain[i,-1]-chain[i,0])/arc
    return dict(frame=i+1,lag=lag,straightness=float(ratio))


def summarize(base,output,ear_follow=False,emotes=False):
    source = Path(__file__).resolve().parents[1]/'blockout/hypnopet/rig_sculpt.py'
    limits = runpy.run_path(str(source))['skeleton']()['limits']
    between = json.loads((base/'subframes.json').read_text())
    ground = json.loads((base/'ground.json').read_text())
    rows = {}
    table = ['|Clip|ms|Events (ms)|24 fps slip mm|Subframe probe mm|Low mm (display / between)|At limit|Worst pairs (frame)|Eye covered side / 3Q|',
             '|---|---:|---|---:|---:|---:|---|---|---|']
    home = json.loads((base/'idle/check.json').read_text())[0]['sha']
    for name,c in CLIPS.items():
        if emotes and name not in (YAWN,CHEER):
            continue
        path = base/name/'check.json'
        data = json.loads(path.read_text())
        assert len(data)==c.frames()+1
        if c.loop:
            assert data[0]['sha']==data[-1]['sha'],name
        else:
            assert data[0]['sha']==home,name
            if name!='faint':
                assert data[-1]['sha']==home,name
        low = min(d['min'] for d in data)
        slip = max(v[1] or 0 for d in data for v in d['feet'].values())
        assert ground[name][0]>=-1 and low>=-1 and slip<1 and between[name][0]<1,(name,low,slip,between[name])
        worst = max(data,key=lambda d:d['pairs'])
        if name in (YAWN,CHEER):
            assert min(low,ground[name][0])>=0,(name,low,ground[name])
        covered = [sum(d['eye'][j][0]>0 for d in data) for j in (0,1)]
        assert not any(covered),(name,covered)
        at_limit = set()
        for t in np.linspace(0,c.ms,8*c.frames()+1):
            p = sample(name,float(t),ear_follow=ear_follow)
            for bone,angles in p['angles'].items():
                joint = bone.split('_')[0]
                for key,value in zip('xyz',angles):
                    lo,hi = limits.get(joint,{}).get(key,[-180,180])
                    assert lo<=value<=hi,(name,t,bone,key,value)
                    if min(value-lo,hi-value)<.001:
                        at_limit.add(joint+'.'+key)
        movie = output/f'preview-{name}.mp4'
        with av.open(str(movie)) as mp4:
            stream = mp4.streams.video[0]
            stream.thread_count = 2
            assert (stream.width,stream.height,stream.average_rate)==(720,360,24)
            assert sum(1 for _ in mp4.decode(video=0))==c.frames()
        with Image.open(output/f'preview-{name}.gif') as gif:
            assert gif.size==(720,360) and gif.info['loop']==0
            total = sum(frame.info['duration'] for frame in ImageSequence.Iterator(gif))
            assert total==10*round(c.frames()*100/24),(name,total)
        joints = ', '.join(sorted(at_limit)) or 'none'
        events = ', '.join(f'{k} {ms}' for k,ms in c.events.items()) or 'none'
        table.append(f'|{name}|{c.ms}|{events}|{slip:.4f}|{between[name][0]:.4f}|{low:.3f} / {ground[name][0]:.3f}|'
                     f'{joints}|{worst["pairs"]} ({worst["frame"]})|{covered[0]} / {covered[1]}|')
        rows[name] = dict(ground=ground[name],covered=covered,slip=slip,low=low,between=between[name],joints=sorted(at_limit),
                          pairs=worst['pairs'],frame=worst['frame'],bounds=worst['bounds'],
                          checksSha256=hashlib.sha256(path.read_bytes()).hexdigest())
    assert json.loads(Path(__file__).with_name('clips.json').read_text())==manifest()
    if ear_follow:
        with np.load(base/'reference.npz',allow_pickle=False) as reference:
            for name in WAVES:
                if name not in rows:
                    continue
                ears = rows[name]['ears'] = {}
                for side in 'LR':
                    m = ears[side] = ear_metrics(reference,name,side)
                    assert m['lag'] in (2,3) and m['straightness']<=.93,(name,side,m)
    (output/'metrics.json').write_text(json.dumps(rows,indent=2))
    (output/'metrics.md').write_text('\n'.join(table)+'\n')
    print('\n'.join(table))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('base',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--ear-follow',action='store_true')
    parser.add_argument('--emotes',action='store_true',help='Check only the two clips added to v4')
    args = parser.parse_args()
    summarize(args.base,args.output,args.ear_follow,args.emotes)
