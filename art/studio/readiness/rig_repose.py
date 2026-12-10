"""Audit a pose-only revision on an exact saved binding, without solving weights.

Requires identical skeleton settings except poses. Run through runner.py blender.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import rig_test as rt
from readiness.blink_rig import set_blink


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baseline', type=Path, required=True)
    ap.add_argument('--baseline-skeleton', type=Path, required=True)
    ap.add_argument('--skeleton', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    spec = json.loads(a.skeleton.read_text())
    before = json.loads(a.baseline_skeleton.read_text())
    if {k: v for k, v in spec.items() if k != 'poses'} != {k: v for k, v in before.items() if k != 'poses'}:
        raise ValueError('Pose-only audit requires identical binding settings')
    a.out.mkdir(exist_ok=True, parents=True)
    renders = a.out/'renders'; renders.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(a.baseline/'rigged.blend'))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    bones = rt.mirrored(spec['bones'])
    polygons = [list(p.vertices) for p in body.data.polygons]
    metrics = copy.deepcopy(json.loads((a.baseline/'metrics.json').read_text()))
    metrics.update(skeleton=str(a.skeleton), skeletonSha256=hashlib.sha256(a.skeleton.read_bytes()).hexdigest(),
                   poseOnlyBaseline=str(a.baseline), poseOnlyBaselineSha256=hashlib.sha256(
                       (a.baseline/'rigged.blend').read_bytes()).hexdigest())
    metrics['label'] = a.out.name+' pose revision'
    metrics['bindingToolSha256'] = metrics.pop('toolSha256')
    metrics['poseToolSha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    metrics['bindingMinutes'] = metrics.pop('minutes')
    camera = rt.setup_render()
    rt.pose(rig, bones, []); set_blink(rig, 0.)
    rest, area = rt.evaluated(body)
    floor = rt.overlaps(rest, polygons)
    metrics['restIntersectingPairs'] = len(floor)
    metrics['poseOnlyVerification'] = {}
    for name, steps in {'rest': [], **spec['poses']}.items():
        rt.pose(rig, bones, steps); set_blink(rig, spec.get('blinkAmounts', {}).get(name, 0.))
        points, posed_area = rt.evaluated(body)
        pairs = rt.overlaps(points, polygons)-floor
        ratio = posed_area/np.maximum(area, 1e-12)
        result = metrics['poses'][name]
        result.update(newIntersectingPairs=len(pairs), limitViolations=rt.check_limits(spec, steps),
                      crushedShare=float(area[ratio < rt.CRUSH].sum()/area.sum()),
                      stretchedShare=float(area[ratio > rt.STRETCH].sum()/area.sum()),
                      p95AreaChange=float(np.percentile(np.abs(np.log2(np.maximum(ratio, 1e-6))), 95)))
        # Do not carry pose-dependent baseline diagnostics into the revised pose.
        if steps != before['poses'].get(name, []):
            for key in ['intersectionBounds', 'intersectingFacesByChain', 'distortedByChain',
                        'separateHeadChecks', 'plantedContactMaxErrorMeters', 'plantedContactVerticalDriftMeters',
                        'orbitalSkinHeadFrameErrorMeters', 'lowestZ', 'lowestChain']:
                result.pop(key, None)
        digest = hashlib.sha256(points.tobytes()).hexdigest()
        rt.pose(rig, bones, before['poses'].get(name, []))
        original, _ = rt.evaluated(body)
        identical = np.array_equal(points, original)
        rt.pose(rig, bones, steps)
        metrics['poseOnlyVerification'][name] = {'evaluatedSha256': digest,
                                                'sameSteps': steps == before['poses'].get(name, []),
                                                'sameEvaluatedSkin': identical}
        print(name, len(pairs), flush=True)
        for view in ['side', 'threequarter', 'front', 'back']:
            rt.render(camera, view, renders/f'{name}-{view}.png', 'SINGLE')
    rt.pose(rig, bones, []); set_blink(rig, 0.)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'rigged.blend'))
    (a.out/'metrics.json').write_text(json.dumps(metrics, indent=2)+'\n')


if __name__ == '__main__':
    main()
