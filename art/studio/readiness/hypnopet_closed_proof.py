"""Final closed-sheet measurements and renders from the delivered motion rig."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import hypnopet_face as face, rig_test as rt
from readiness.hypnopet_mouth_build import local_topology, render_closed
from readiness.mouth_chin_sheet import section, landmarks


def main():
    ap = argparse.ArgumentParser()
    for name in ['rig', 'skeleton', 'build', 'run', 'cameras', 'out']:
        ap.add_argument('--'+name, type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(a.skeleton.read_text()); bones = rt.mirrored(spec['bones'])
    bpy.ops.wm.open_mainfile(filepath=str(a.rig))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    face.apply(rig, bones)
    rest = rt.evaluated(body)[0]
    polygons = np.array([list(p.vertices) for p in body.data.polygons], np.int32)
    ids, local = local_topology(rest, polygons)
    triangles = np.concatenate([local[:, [0, 1, 2]], local[:, [0, 2, 3]]])
    source = np.load(a.build/'blockout.npz'); keys = list(source['partKeys']); labels = source['part_id'][ids]
    floor = rt.overlaps(rest[ids], local.tolist())
    report = {'rigSha256': hashlib.sha256(a.rig.read_bytes()).hexdigest(), 'states': {}}
    for name, controls in [('rest', {}), ('relaxed', {'mouth': 1.}),
                           ('tense', {'mouth': 1., 'mouthTension': 1.})]:
        face.apply(rig, bones, **controls)
        q = rt.evaluated(body)[0]
        seg, parts, crossing = section(q[ids], triangles, labels, keys.index('tongue'))
        item = landmarks(seg, crossing, keys.index('mouth'), keys.index('tongue'))
        item['newFacePairs'] = len(rt.overlaps(q[ids], local.tolist())-floor)
        item['frontWidthsMm'] = {}
        for region, depth, lo, hi in [('foreground-muzzle', -.235, .355, .400),
                                      ('front-cheek', -.200, .400, .440),
                                      ('broad-muzzle', -.200, .365, .400)]:
            mask = (q[:, 1] < depth) & (q[:, 2] >= lo) & (q[:, 2] < hi) & (abs(q[:, 0]) < .100)
            item['frontWidthsMm'][region] = float(np.ptp(q[mask, 0])*1000)
        report['states'][name] = item
        np.savez_compressed(a.out/(name+'-surface.npz'), points=q[ids], ids=ids, polygons=local,
                            labels=labels, segments=seg, parts=parts)
        print(name, item, flush=True)
    (a.out/'candidate.json').write_text(json.dumps(report, indent=2))
    render_closed(a.rig, a.cameras, a.out, bones, a.run/'jaw-only.npz')


if __name__ == '__main__':
    main()
