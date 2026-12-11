"""Reopened mouth5 rigs: raw mouth4 BVH, binding, and outer-width checks."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import hypnopet_face as face, rig_test as rt
from readiness.hypnopet_mouth_build import local_topology


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--selected', type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    spec = json.loads((a.run.parent/'rig4/skeleton-kept.json').read_text())
    bones = rt.mirrored(spec['bones']); names = [b['name'] for b in bones]
    source = a.run.parent/'mouth4/audit-14/rigged.blend'
    bpy.ops.wm.open_mainfile(filepath=str(source))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    face.apply(rig, bones)
    bound = rt.evaluated(body)[0]; raw = rt.mesh_arrays(body.data)
    weights = rt.weight_matrix(body, names)
    polygons = np.array([list(p.vertices) for p in body.data.polygons], np.int32)
    all_edges = np.array([list(e.vertices) for e in body.data.edges], np.int32)
    face.apply(rig, bones, mouth=1., mouthTension=1.)
    tense = rt.evaluated(body)[0]
    ids, local = local_topology(bound, polygons)
    floor = rt.overlaps(bound[ids], local.tolist())
    outside = np.ones(len(bound), bool); outside[ids] = False
    family = weights[:, [names.index(n) for n in
                        ['head', 'skull', 'occiput', 'neck', 'jaw', 'tongue1', 'tongue2']]].sum(1)
    region = ((family > .70) & (bound[:, 1] < -.075)
              & (bound[:, 2] > .30) & (bound[:, 2] < .45))
    edges = all_edges[region[all_edges].any(1)]
    levels = [.355+i*.005 for i in range(17)]

    def widths(q):
        va, vb = q[edges[:, 0]], q[edges[:, 1]]
        wa, wb = family[edges[:, 0]], family[edges[:, 1]]
        lo, hi = np.minimum(va[:, 2], vb[:, 2]), np.maximum(va[:, 2], vb[:, 2])
        result = []
        for z in levels:
            cross_ids = np.flatnonzero((lo <= z) & (hi > z))
            u, v = va[cross_ids], vb[cross_ids]
            t = (z-u[:, 2])/(v[:, 2]-u[:, 2])
            cross = u+(v-u)*t[:, None]
            chosen = cross[(cross[:, 1] < -.075)
                           & (wa[cross_ids]+(wb[cross_ids]-wa[cross_ids])*t > .75)]
            result.append(float(np.ptp(chosen[:, 0])*1000))
        return np.array(result)

    baseline = widths(bound)
    for option, number in json.loads(a.selected.read_text()).items():
        out = a.run/f'audit-{number}'
        path = out/'rigged.blend'
        bpy.ops.wm.open_mainfile(filepath=str(path))
        body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
        face.apply(rig, bones)
        rest = rt.evaluated(body)[0]
        report = {'option': option, 'rigSha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                  'method': 'Mouth4 raw original-quad BVH, posed minus bound rest, no epsilon or contact exemptions. '
                            'Outer front width: original-edge crossings on 17 planes, head-family ownership > .75, '
                            'y < -.075, no foreground crop or lateral clipping, identical to mouth4.',
                  'boundRestPairs': len(floor), 'bitwiseBoundRest': np.array_equal(rest, bound),
                  'rawSkinExact': np.array_equal(raw, rt.mesh_arrays(body.data)),
                  'weightsExact': np.array_equal(weights, rt.weight_matrix(body, names)),
                  'topologyExact': np.array_equal(polygons, np.array([list(p.vertices) for p in body.data.polygons])),
                  'levelsZ': levels, 'restWidthsMm': baseline.tolist(), 'samples': {},
                  'maximumWidthGainMm': 0., 'failures': []}
        for mouth in np.linspace(0., 1., 11):
            for tension in [0., .5, 1.]:
                face.apply(rig, bones, mouth=float(mouth), mouthTension=tension)
                q = rt.evaluated(body)[0]
                pairs = rt.overlaps(q[ids], local.tolist())-floor
                error = float(abs(q[outside]-bound[outside]).max())
                w = widths(q); gain = float((w-baseline).max())
                key = f'{mouth:.1f}/{tension:.1f}'
                report['samples'][key] = {'newFacePairs': len(pairs), 'outsideMaximumError': error,
                                          'widthsMm': w.tolist(), 'maximumWidthGainMm': gain}
                if mouth == 1. and tension == 1.:
                    report['tenseMaximumErrorMeters'] = float(abs(q-tense).max())
                if pairs:
                    pts = q[ids][local[np.array(sorted(pairs)).ravel()]]
                    report['samples'][key]['pairBounds'] = [pts.min((0, 1)).tolist(), pts.max((0, 1)).tolist()]
                    report['samples'][key]['pairs'] = sorted(pairs)
                report['maximumWidthGainMm'] = max(report['maximumWidthGainMm'], gain)
                if pairs or error or gain > 0.:
                    report['failures'].append(key)
                (out/'option-audit.json').write_text(json.dumps(report, indent=2))
                print(option, key, len(pairs), gain, flush=True)
        report['passes'] = (not report['failures'] and report['bitwiseBoundRest']
                            and report['rawSkinExact'] and report['weightsExact'] and report['topologyExact'])
        (out/'option-audit.json').write_text(json.dumps(report, indent=2))
        print('OPTION AUDIT COMPLETE', option, report['passes'], flush=True)


if __name__ == '__main__':
    main()
