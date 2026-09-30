"""Validate a complete view pack, replay its processing, and measure geometry."""
import argparse
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from PIL import Image
from common import VIEWS, binary, bounds, digest, iou, overlay, read_json, write_json
from mask import derive
from register import register
from validate import file_path, inventory_digest, validate


def reflected(a, front_axis, back_axis):
    """Reflect about declared body axes, including translation between canvases."""
    indices=np.rint(front_axis+back_axis-np.arange(a.shape[1])).astype(int)
    valid=(indices>=0)&(indices<a.shape[1])
    out=np.zeros_like(a);out[:,valid]=a[:,indices[valid]]
    return out


def check_pack(manifest_path, output):
    manifest_path=Path(manifest_path).resolve();base=manifest_path.parent
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    m=read_json(manifest_path); checks=[]; files={}
    def add(name,ok,details,blocked=False):
        checks.append({'name':name,'status':'blocked' if blocked else 'pass' if ok else 'fail','details':details})
    def review(name,r): add(name,r['status']=='pass',r,r['status']=='blocked')
    def bind(path):
        path=Path(path).resolve();files[str(path)]=digest(path);return path
    errors,inv,ann=validate(m,base)
    add('manifest',not errors,errors)
    if not errors:
        def path(record): return bind(file_path(base,record))
        # Include every declared source and generation artifact in report freshness checks.
        def bind_records(v):
            if isinstance(v,dict):
                if set(v)=={'path','sha256'}: path(v)
                else:
                    for item in v.values(): bind_records(item)
            elif isinstance(v,list):
                for item in v: bind_records(item)
        bind_records(m);bind_records(inv);bind_records(ann)
        for tool in Path(__file__).parent.glob('*.py'): bind(tool)
        for schema in Path(__file__).parent.glob('*.schema.json'): bind(schema)
        ref=binary(path(inv['referenceOccupancy']));rf=binary(path(inv['referenceFeatures']))
        size=(m['canvas']['height'],m['canvas']['width'])
        if ref.shape!=size or rf.shape!=size: add('referenceCanvas',False,{'expected':size,'actual':ref.shape})
        else:
            h=m['canvas']['figureHeight']
            add('targetHeight',0<h<=m['canvas']['groundRow']+1<=size[0],{'target':h,'ground':m['canvas']['groundRow']})
            review('sourceInventoryReview',inv['review'])
            review('sourceFeatureCoverage',ann['sourceCoverageReview'])
            review('backProjectionReview',ann['backProjectionReview'])
            with tempfile.TemporaryDirectory() as tmp:
                tmp=Path(tmp)
                settings=inv['referenceSettings']
                derive(path(inv['referenceImage']),tmp/'reference',settings['mode'],settings['background'],settings['feature'],settings['surfaceBoxes'])
                add('referenceMaskDerivation',np.array_equal(ref,binary(tmp/'reference.occupancy.png')) and
                    np.array_equal(rf,binary(tmp/'reference.mask.png')),'Replayed source mask derivation')
                masks={};features={};heights=[];grounds=[];views={v['name']:v for v in m['views']}
                for name,v in views.items():
                    try:
                        a=binary(path(v['occupancy']));f=binary(path(v['mask']));im=Image.open(path(v['image'])).convert('RGBA')
                        if a.shape!=size or f.shape!=size or im.size!=(size[1],size[0]): raise ValueError('Canvas mismatch')
                        l,t,r,b=bounds(a)
                        if min(l,t)<1 or r>=size[1]-1 or b>=size[0]-1: raise ValueError('Clipped view')
                        if np.any(f & ~a): raise ValueError('Feature mask extends beyond occupancy')
                        masks[name]=a;features[name]=f;heights.append(b-t+1);grounds.append(b)
                        add(name+':pixels',True,{'bounds':[l,t,r,b],'height':b-t+1,'ground':b})
                        settings=v['maskSettings'];prefix=tmp/name
                        derive(path(v['rawImage']),prefix,settings['mode'],settings['background'],settings['feature'],settings['surfaceBoxes'])
                        geo=read_json(path(v['geometry']))
                        replay=register(path(v['rawImage']),str(prefix)+'.occupancy.png',str(prefix)+'.mask.png',tmp/(name+'-registered'),
                                        size=size[0],height=m['canvas']['figureHeight'],ground=m['canvas']['groundRow'])
                        for suffix,expected in [('.png',np.asarray(im)),('.occupancy.png',a),('.mask.png',f)]:
                            p=str(tmp/(name+'-registered'))+suffix
                            actual=np.asarray(Image.open(p).convert('RGBA')) if suffix=='.png' else binary(p)
                            add(name+':derive'+suffix,np.array_equal(actual,expected),'Replayed uniform scale/translation and mask derivation')
                        add(name+':transform',all(geo.get(k)==replay[k] for k in ('scale','translation','sourceBounds','bounds','figureHeight','groundRow','sourceSha256')),replay)
                        for gate,rview in v['reviews'].items(): review(name+':'+gate,rview)
                        for part,item in v['parts'].items():
                            if item['visibility']=='visible':
                                x,y=map(lambda z:int(round(z)),item['point'])
                                add(name+':part:'+part,0<=y<size[0] and 0<=x<size[1] and bool(a[y,x]),item)
                    except (ValueError,OSError,KeyError) as e: add(name+':processing',False,str(e))
                if 'front' in masks:
                    score=iou(ref,masks['front']);overlay(ref,masks['front'],output/'front-overlay.png');bind(output/'front-overlay.png')
                    add('front:occupancyIoU',True,{'measured':score,'diagnosticOnly':True})
                    keep=np.ones(size,dtype=bool)
                    excluded=set(inv['eyeException']['featureIds']) if inv['eyeException'] else set()
                    for f in inv['features']:
                        if f['id'] in excluded:
                            x0,y0,x1,y1=f['box'];keep[y0:y1,x0:x1]=False
                    score=iou(rf&keep,features['front']&keep)
                    add('front:featureIoU',True,{'measured':score,'raw':iou(rf,features['front']),'diagnosticOnly':True,'excludedEyeIds':sorted(excluded)})
                    overlay(rf,features['front'],output/'front-features-overlay.png');bind(output/'front-features-overlay.png')
                    found={f['id']:f for f in ann['frontFeatures']}
                    for f in inv['features']:
                        distance=float(np.linalg.norm(np.array(f['point'])-found[f['id']]['point']))
                        add('feature:'+f['id'],True,{'distance':distance,'diagnosticOnly':True,'notes':found[f['id']]['notes']})
                if len(masks)==6:
                    add('heightSpread',max(heights)-min(heights)<=.01*h,{'spread':max(heights)-min(heights),'maximum':.01*h})
                    add('groundRows',all(abs(y-m['canvas']['groundRow'])<=1 for y in grounds),{'rows':grounds,'target':m['canvas']['groundRow']})
                    mirrored=reflected(masks['front'],views['front']['bodyAxisX'],views['back']['bodyAxisX'])
                    score=iou(mirrored,masks['back']);overlay(mirrored,masks['back'],output/'back-overlay.png');bind(output/'back-overlay.png')
                    add('back:bodyAxisIoU',score>=.95,{'measured':score,'minimum':.95,'axes':[views[n]['bodyAxisX'] for n in ('front','back')]})
                    for key in inv['requiredLandmarks']:
                        rows=[v['landmarks'][key]['row'] for v in views.values() if v['landmarks'][key]['visibility']=='visible']
                        add('landmark:'+key,bool(rows) and max(rows)-min(rows)<=.015*h,{'rows':rows,'maximum':.015*h})
                        widths=[]
                        for n in ('front','back'):
                            lm=views[n]['landmarks'][key]
                            if lm['visibility']=='visible':
                                row=masks[n][int(round(lm['row']))];xs=np.flatnonzero(row)
                                widths.append(int(xs[-1]-xs[0]+1) if len(xs) else 0)
                        if len(widths)==2: add('width:'+key,abs(widths[0]-widths[1])<=.02*h,{'widths':widths,'maximum':.02*h})
    result={'schemaVersion':1,'status':'fail' if any(c['status']=='fail' for c in checks) else
            'blocked' if any(c['status']=='blocked' for c in checks) else 'pass',
            'date':datetime.now(timezone.utc).isoformat(),'manifest':str(manifest_path),
            'manifestDigest':inventory_digest(m),'files':files,'checks':checks,'approval':None}
    write_json(output/'report.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest');p.add_argument('output')
    args=p.parse_args();r=check_pack(args.manifest,args.output)
    print(r['status']);raise SystemExit(0 if r['status']=='pass' else 1)
