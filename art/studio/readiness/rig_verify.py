"""Reopen a delivered rig and reproduce the recorded raw body collision counts."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import rig_test as rt
from readiness.blink_rig import set_blink


def array_hash(value):
    return hashlib.sha256(np.asarray(value).tobytes()).hexdigest()


def binding_hashes(body, rig, names):
    """Fingerprint raw geometry, weights and separate approved construction."""
    return {'skin': array_hash(rt.mesh_arrays(body.data)),
            'topology': array_hash(np.asarray([list(p.vertices) for p in body.data.polygons], np.int32)),
            'weights': array_hash(rt.weight_matrix(body, names)),
            'boneRestFrames': array_hash([np.asarray(rig.data.bones[name].matrix_local) for name in names]),
            'separate': {o.name: {'basis': array_hash(rt.mesh_arrays(o.data)),
                                  'lidRig': o.get('lidRig'), 'parentBone': o.parent_bone}
                         for o in bpy.data.objects if o.type == 'MESH' and o != body}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--audit', type=Path, required=True)
    ap.add_argument('--skeleton', type=Path, required=True)
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--contacts', type=Path, help='additional explicit stance chains per pose')
    ap.add_argument('--binding-baseline', type=Path, help='compare exact construction and unaffected posed skin')
    ap.add_argument('--baseline-skeleton', type=Path)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    spec = json.loads(a.skeleton.read_text())
    recorded = json.loads((a.audit/'metrics.json').read_text())
    baseline_hashes, baseline_poses = None, {}
    if a.binding_baseline:
        if not a.baseline_skeleton:
            raise ValueError('--binding-baseline requires --baseline-skeleton')
        before = json.loads(a.baseline_skeleton.read_text())
        baseline_bones = rt.mirrored(before['bones'])
        bpy.ops.wm.open_mainfile(filepath=str(a.binding_baseline/'rigged.blend'))
        body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
        baseline_hashes = binding_hashes(body, rig, [b['name'] for b in baseline_bones])
        for name, steps in {'rest': [], **before['poses']}.items():
            if steps == spec['poses'].get(name, []):
                rt.pose(rig, baseline_bones, steps)
                set_blink(rig, before.get('blinkAmounts', {}).get(name, 0.))
                baseline_poses[name] = array_hash(rt.evaluated(body)[0])
    bpy.ops.wm.open_mainfile(filepath=str(a.build/'blockout.blend'))
    original = bpy.data.objects['skin']
    original_points = rt.mesh_arrays(original.data)
    original_polygons = np.asarray([list(p.vertices) for p in original.data.polygons], np.int32)
    bpy.ops.wm.open_mainfile(filepath=str(a.audit/'rigged.blend'))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    bones = rt.mirrored(spec['bones'])
    polygons = [list(p.vertices) for p in body.data.polygons]
    names = [b['name'] for b in bones]
    chains = [rt.chain_of(b) for b in bones]
    chain_names = sorted(set(chains))
    weights = rt.weight_matrix(body, names)
    chain_weights = np.stack([weights[:, [i for i, c in enumerate(chains) if c == chain]].sum(1)
                              for chain in chain_names], axis=1)
    contacts = dict(spec.get('stanceContacts', {}))
    if a.contacts:
        contacts.update(json.loads(a.contacts.read_text()))
    report = {'riggedSha256': hashlib.sha256((a.audit/'rigged.blend').read_bytes()).hexdigest(),
              'skeletonSha256': hashlib.sha256(a.skeleton.read_bytes()).hexdigest(),
              'skinExactlyEqual': np.array_equal(rt.mesh_arrays(body.data), original_points),
              'topologyExactlyEqual': np.array_equal(np.asarray(polygons, np.int32), original_polygons),
              'poses': {}, 'jointCoordinateMaximumErrorMeters': 0.}
    if baseline_hashes is not None:
        current_hashes = binding_hashes(body, rig, names)
        report['bindingBaseline'] = {'path': str(a.binding_baseline), 'baseline': baseline_hashes,
                                     'current': current_hashes, 'exactlyEqual': current_hashes == baseline_hashes,
                                     'unchangedPoseSkin': {}}
    for bone in bones:
        actual = rig.data.bones[bone['name']]
        error = max(np.linalg.norm(np.array(actual.head_local)-bone['head']),
                    np.linalg.norm(np.array(actual.tail_local)-bone['tail']))
        report['jointCoordinateMaximumErrorMeters'] = max(report['jointCoordinateMaximumErrorMeters'], float(error))
    rt.pose(rig, bones, []); set_blink(rig, 0.)
    rest_points = rt.evaluated(body)[0]
    baseline = rt.overlaps(rest_points, polygons)
    contact_masks = rt.contact_masks(rest_points, chain_weights, chain_names, contacts)
    report['boundRestPairs'] = len(baseline)
    report['boundRestMatches'] = len(baseline) == recorded['restIntersectingPairs']
    for name, steps in {'rest': [], **spec['poses']}.items():
        rt.pose(rig, bones, steps); set_blink(rig, spec.get('blinkAmounts', {}).get(name, 0.))
        points = rt.evaluated(body)[0]
        if name in baseline_poses:
            report['bindingBaseline']['unchangedPoseSkin'][name] = {
                'baselineSha256': baseline_poses[name], 'currentSha256': array_hash(points),
                'exactlyEqual': baseline_poses[name] == array_hash(points)}
        pairs = rt.overlaps(points, polygons)-baseline
        limits = rt.check_limits(spec, steps)
        stance_masks = {c: contact_masks[c] for c in contacts.get(name, []) if c in contact_masks}
        planted = rt.planted_surface(rest_points, points, stance_masks, spec.get('stanceOffsets', {}).get(name, {}))
        report['poses'][name] = {'newPairs': len(pairs), 'recordedNewPairs': recorded['poses'][name]['newIntersectingPairs'],
                                 'countMatches': len(pairs) == recorded['poses'][name]['newIntersectingPairs'],
                                 'limitViolations': limits, 'plantedContactMaxErrorMeters': planted,
                                 'plantedContactSamples': {c: int(mask.sum()) for c, mask in stance_masks.items()}}
        print(name, json.dumps(report['poses'][name]), flush=True)
    report['reproduces'] = (report['skinExactlyEqual'] and report['topologyExactlyEqual']
                            and report['jointCoordinateMaximumErrorMeters'] < 1e-7 and report['boundRestMatches']
                            and all(p['countMatches'] and not p['limitViolations']
                                    and all(v <= .001 for v in p['plantedContactMaxErrorMeters'].values())
                                    for p in report['poses'].values()))
    if baseline_hashes is not None:
        report['reproduces'] = (report['reproduces'] and report['bindingBaseline']['exactlyEqual']
                                and all(p['exactlyEqual'] for p in report['bindingBaseline']['unchangedPoseSkin'].values()))
    (a.audit/'saved-rig-verification.json').write_text(json.dumps(report, indent=2))
    if not report['reproduces']:
        raise ValueError('The delivered rig did not reproduce the recorded result')


if __name__ == '__main__':
    main()
