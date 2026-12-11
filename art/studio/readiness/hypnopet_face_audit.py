"""Reopened-rig control grid using rig4's unmodified raw polygon BVH test."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import rig_test as rt
from readiness import hypnopet_face as face
from readiness.hypnopet_mouth_build import local_topology


def main():
    ap = argparse.ArgumentParser()
    for name in ['rig', 'source', 'skeleton', 'out']:
        ap.add_argument('--'+name, type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    spec = json.loads(a.skeleton.read_text())
    bones = rt.mirrored(spec['bones'])
    bpy.ops.wm.open_mainfile(filepath=str(a.source))
    before_body, before_rig = bpy.data.objects['body'], bpy.data.objects['rig']
    rt.pose(before_rig, bones, [])
    bound = rt.evaluated(before_body)[0]
    raw = rt.mesh_arrays(before_body.data)
    weights = rt.weight_matrix(before_body, [b['name'] for b in bones])
    polygons = np.array([list(p.vertices) for p in before_body.data.polygons], np.int32)
    bpy.ops.wm.open_mainfile(filepath=str(a.rig))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    face.apply(rig, bones)
    rest = rt.evaluated(body)[0]
    ids, local = local_topology(rest, polygons)
    poly = local.tolist()
    floor = rt.overlaps(rest[ids], poly)
    outside = np.ones(len(rest), bool); outside[ids] = False
    report = {'rigSha256': hashlib.sha256(a.rig.read_bytes()).hexdigest(),
              'sourceSha256': hashlib.sha256(a.source.read_bytes()).hexdigest(),
              'bitwiseBoundRest': np.array_equal(rest, bound),
              'rawSkinExact': np.array_equal(raw, rt.mesh_arrays(body.data)),
              'weightsExact': np.array_equal(weights, rt.weight_matrix(body, [b['name'] for b in bones])),
              'method': 'Unmodified rig_test.overlaps on original quads, no epsilon or contact exemptions.',
              'region': 'All mouth-moving faces plus static halo; verify all outside vertices exactly fixed.',
              'faceVertices': len(ids), 'samples': {}, 'failures': []}
    for mouth in np.linspace(-1., 1., 21):
        for tension in [0., .5, 1.]:
            for blink in [0., 1.]:
                face.apply(rig, bones, mouth=float(mouth), mouthTension=tension, blink=blink)
                q = rt.evaluated(body)[0]
                pairs = rt.overlaps(q[ids], poly)-floor
                key = f'{mouth:.1f}/{tension:.1f}/{blink:.1f}'
                error = float(np.max(abs(q[outside]-rest[outside])))
                row = {'newFacePairs': len(pairs), 'outsideMaximumError': error}
                if pairs:
                    pts = q[ids][local[np.array(sorted(pairs)).ravel()]]
                    row['pairBounds'] = [pts.min((0, 1)).tolist(), pts.max((0, 1)).tolist()]
                report['samples'][key] = row
                if pairs or error:
                    report['failures'].append(key)
                print(key, len(pairs), error, flush=True)
        # Preserve partial evidence if a later sample or process fails.
        a.out.write_text(json.dumps(report, indent=2))
    report['passes'] = (report['bitwiseBoundRest'] and report['rawSkinExact']
                        and report['weightsExact'] and not report['failures'])
    a.out.write_text(json.dumps(report, indent=2))
    print('GRID COMPLETE', report['passes'], len(report['failures']), flush=True)


if __name__ == '__main__':
    main()
