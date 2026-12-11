"""Full raw body BVH audit of breathing and every authored action keyframe."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import hypnopet_actions as acts
from readiness import hypnopet_face as face
from readiness import rig_test as rt


def main():
    ap = argparse.ArgumentParser()
    for key in ['rig', 'skeleton', 'out']:
        ap.add_argument('--'+key, type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    spec = json.loads(a.skeleton.read_text()); bones = rt.mirrored(spec['bones'])
    bpy.ops.wm.open_mainfile(filepath=str(a.rig))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    polygons = [list(p.vertices) for p in body.data.polygons]
    face.apply(rig, bones)
    rest = rt.evaluated(body)[0]
    start = time.monotonic()
    floor = rt.overlaps(rest, polygons)
    report = {'rigSha256': hashlib.sha256(a.rig.read_bytes()).hexdigest(),
              'method': 'Unmodified rig4 rig_test.overlaps on all original skin quads; subtract bound rest; no epsilon or exemptions.',
              'boundRestPairs': len(floor), 'baselineSeconds': time.monotonic()-start,
              'bodyPoses': {}, 'breath': {}, 'actions': {}, 'failures': []}
    cache = {}

    def measure(steps, controls):
        face.apply(rig, bones, steps, **controls)
        q = rt.evaluated(body)[0]
        digest = hashlib.sha256(q.tobytes()).hexdigest()
        if digest not in cache:
            t0 = time.monotonic()
            pairs = rt.overlaps(q, polygons)-floor
            row = {'newPairs': len(pairs), 'seconds': time.monotonic()-t0}
            if pairs:
                verts = np.array([polygons[i] for pair in pairs for i in pair], np.int32)
                points = q[verts]
                row['pairBounds'] = [points.min((0, 1)).tolist(), points.max((0, 1)).tolist()]
                row['pairs'] = sorted(pairs)
            cache[digest] = row
        row = dict(cache[digest])
        row['evaluatedSha256'] = digest
        row['controls'] = controls
        row['steps'] = steps
        row['limitViolations'] = rt.check_limits(spec, steps)
        return row

    print('FULL REST', len(floor), report['baselineSeconds'], flush=True)
    for name, original in {'rest': [], **spec['poses']}.items():
        controls = dict(mouth=1., mouthTension=1. if name in ['crouch', 'extreme'] else 0., blink=0., breath=0.)
        steps = [s for s in original if s[0] not in ['jaw', 'tongue1', 'tongue2']]
        if name == 'rest':
            controls['mouth'] = 0.
        if name == 'mouth-open':
            controls['mouth'] = -1.
        if name == 'look-blink':
            controls['blink'] = 1.
        row = measure(steps, controls)
        cap = 115 if name == 'extreme' else 1 if name == 'stride' else 0
        row['cap'] = cap
        report['bodyPoses'][name] = row
        if row['newPairs'] > cap or row['limitViolations']:
            report['failures'].append('body/'+name)
        print('BODY', name, row['newPairs'], row['seconds'], flush=True)
        a.out.write_text(json.dumps(report, indent=2))
    for phase in np.linspace(0., 1., 11):
        for mouth in [0., 1.]:
            row = measure([], dict(mouth=mouth, mouthTension=0., blink=0., breath=float(phase)))
            row['jawDegrees'] = float(np.degrees(rig.pose.bones['jaw'].rotation_axis_angle[0]))
            key = f'{phase:.1f}/mouth{mouth:.0f}'
            report['breath'][key] = row
            if row['newPairs'] or (mouth == 1. and abs(row['jawDegrees']) > 1e-6):
                report['failures'].append('breath/'+key)
            print('BREATH', key, row['newPairs'], row['seconds'], flush=True)
        a.out.write_text(json.dumps(report, indent=2))
    for action in acts.DEFINITIONS:
        variants = [False, True] if action == 'run' else [False]
        for alternative in variants:
            label = action+('-open-option' if alternative else '')
            report['actions'][label] = {}
            for t in acts.key_times(action):
                controls = acts.sample(action, t, run_open=alternative)
                steps = acts.body_steps(action, t, spec['poses'])
                row = measure(steps, controls)
                pose = acts.DEFINITIONS[action][1]
                cap = 115 if pose == 'extreme' else 1 if pose == 'stride' else 0
                row['cap'] = cap
                key = f'{t:.9f}'
                report['actions'][label][key] = row
                if row['newPairs'] > cap or row['limitViolations']:
                    report['failures'].append('action/'+label+'/'+key)
                print('ACTION', label, key, row['newPairs'], row['seconds'], flush=True)
                a.out.write_text(json.dumps(report, indent=2))
    report['passes'] = not report['failures'] and not floor
    report['uniqueSurfacesAudited'] = len(cache)
    report['seconds'] = time.monotonic()-start
    a.out.write_text(json.dumps(report, indent=2))
    print('ACTION AUDIT COMPLETE', report['passes'], report['failures'], flush=True)


if __name__ == '__main__':
    main()
