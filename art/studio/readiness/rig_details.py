"""Inspect a saved dense rig against its approved build and render tracked close-ups.

Run through runner.py blender with --build, --audit and --skeleton.
The native rest skin is the collision noise floor, including an approved blink.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import rig_test as rt
from readiness.blink_rig import head_motion, lid_target, set_blink
from recon.eyelids import triangle_radii


def world_vertices(obj):
    local, _ = rt.evaluated(obj)
    matrix = np.asarray(obj.matrix_world)
    return local@matrix[:3, :3].T+matrix[:3, 3]


def tree(vertices, polygons):
    return BVHTree.FromPolygons([tuple(p) for p in vertices], polygons)


def digest(array):
    return hashlib.sha256(np.asarray(array).tobytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--audit', type=Path, required=True)
    ap.add_argument('--skeleton', type=Path, required=True)
    ap.add_argument('--measure-only', action='store_true', help='verify the saved rig without rerendering close-ups')
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    spec = json.loads(a.skeleton.read_text())
    bpy.ops.wm.open_mainfile(filepath=str(a.build/'blockout.blend'))
    source = bpy.data.objects['skin']
    source_points = rt.mesh_arrays(source.data)
    polygons = [list(p.vertices) for p in source.data.polygons]
    source_topology = np.concatenate(polygons).astype(np.int32)
    source_separate = {}
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or obj == source:
            continue
        source_separate[obj.name] = {
            'local': rt.mesh_arrays(obj.data), 'matrix': np.asarray(obj.matrix_world).copy(),
            'polygons': [list(p.vertices) for p in obj.data.polygons],
            'lid': json.loads(obj['lidRig']) if obj.get('lidRig') else None}
        obj.data.calc_loop_triangles()
        triangles = np.empty(len(obj.data.loop_triangles)*3, np.int32)
        obj.data.loop_triangles.foreach_get('vertices', triangles)
        source_separate[obj.name]['triangles'] = triangles.reshape(-1, 3)
    eyes = {name: {'center': record['matrix'][:3, 3],
                   'radius': float(np.linalg.norm(record['local']@record['matrix'][:3, :3].T, axis=1).max())}
            for name, record in source_separate.items() if name.startswith('eye-')}
    source_tree = tree(source_points, polygons)
    baselines = {}
    clearance_baselines = {}
    for amount in [0., .5, 1.]:
        baseline = {}
        clearance_baselines[str(amount)] = {}
        for name, record in source_separate.items():
            local = (lid_target(record['local'], record['matrix'], record['lid'], amount)
                     if record['lid'] else record['local'])
            world = local@record['matrix'][:3, :3].T+record['matrix'][:3, 3]
            baseline[name] = set(source_tree.overlap(tree(world, record['polygons'])))
            if record['lid']:
                clearance_baselines[str(amount)][name] = {
                    eye: float(triangle_radii(world[record['triangles']], info['center']).min()-info['radius'])
                    for eye, info in eyes.items()}
        baselines[str(amount)] = baseline
    bpy.ops.wm.open_mainfile(filepath=str(a.audit/'rigged.blend'))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    bones = rt.mirrored(spec['bones'])
    raw = rt.mesh_arrays(body.data)
    topology = np.concatenate([list(p.vertices) for p in body.data.polygons]).astype(np.int32)
    report = {'sourceSkinExactlyEqual': np.array_equal(raw, source_points),
              'sourceTopologyExactlyEqual': np.array_equal(topology, source_topology),
              'sourceSkinSha256': digest(source_points), 'rigSkinSha256': digest(raw),
              'separateBasis': {}, 'nativeContactBaselines': {
                  amount: {name: len(pairs) for name, pairs in stage.items()} for amount, stage in baselines.items()},
              'nativeLidEyeClearanceMeters': clearance_baselines,
              'gates': {'contactCountMargin': 'max(8 pairs, ceil(1% of native rest count))',
                        'rigidFrameMarginMeters': .0001,
                        'rigidFrameCalibration': 'Per-object approved open-rest error plus 0.1 mm',
                        'calibration': 'Approved 654 raw rest skin at open, half and closed blink'}, 'poses': {}}
    for name, record in source_separate.items():
        obj = bpy.data.objects[name]
        report['separateBasis'][name] = {
            'exactlyEqual': np.array_equal(rt.mesh_arrays(obj.data), record['local']),
            'approvedLidMetadataEqual': (json.loads(obj['lidRig']) == record['lid']) if record['lid'] else True,
            'parentBone': obj.parent_bone,
            'basisSha256': digest(rt.mesh_arrays(obj.data))}
    camera = rt.setup_render()
    renders = a.audit/'details'; renders.mkdir(exist_ok=True)
    original_frame = dict(rt.FRAME)
    original_views = dict(rt.VIEWS)
    allposes = {'rest': [], **spec['poses'], 'look-half-blink': spec['poses']['look'],
                'head-turn-left-blink': spec['poses']['head-turn-left'],
                'head-turn-right-blink': spec['poses']['head-turn-right']}
    for name, steps in allposes.items():
        rt.pose(rig, bones, steps)
        amount = (.5 if name == 'look-half-blink' else 1. if name.endswith('-blink')
                  else spec.get('blinkAmounts', {}).get(name, 0.))
        set_blink(rig, amount)
        v, _ = rt.evaluated(body)
        skin_tree = tree(v, polygons)
        motion = np.asarray(head_motion(rig))
        inverse_motion = np.linalg.inv(motion)
        skin_in_head = v@inverse_motion[:3, :3].T+inverse_motion[:3, 3]
        skin_error = np.linalg.norm(skin_in_head-source_points, axis=1)
        contacts = {}
        for objname, record in source_separate.items():
            obj = bpy.data.objects[objname]
            actual = world_vertices(obj)
            native = baselines[str(float(amount))][objname]
            current = set(skin_tree.overlap(tree(actual, record['polygons'])))
            margin = max(8, int(np.ceil(len(native)*.01)))
            expected_local = (lid_target(record['local'], record['matrix'], record['lid'], amount)
                              if record['lid'] else record['local'])
            expected = expected_local@record['matrix'][:3, :3].T+record['matrix'][:3, 3]
            actual_in_head = actual@inverse_motion[:3, :3].T+inverse_motion[:3, 3]
            lid_error = np.linalg.norm(actual_in_head-expected, axis=1)
            contact_motion = [float(skin_error[polygons[i]].max()
                                    +lid_error[record['polygons'][j]].max()) for i, j in current-native]
            maximum_contact_motion = max(contact_motion, default=0.)
            expected = expected@motion[:3, :3].T+motion[:3, 3]
            floor = (report['poses'].get('rest', {}).get('contacts', {}).get(objname, {})
                     .get('novelContactMaximumDisplacementMeters', 0.))
            head_floor = (report['poses'].get('rest', {}).get('contacts', {}).get(objname, {})
                          .get('headAndBlinkMaximumErrorMeters', 0.))
            if name == 'rest':
                floor = maximum_contact_motion
                head_floor = float(lid_error.max())
            contacts[objname] = {'nativePairs': len(native), 'posedPairs': len(current),
                                 'newPairIdentities': len(current-native),
                                 'allowedPairCount': len(native)+margin,
                                 'countGatePass': len(current) <= len(native)+margin,
                                 'novelContactMaximumDisplacementMeters': maximum_contact_motion,
                                 'novelContactDisplacementLimitMeters': floor+.0001,
                                 'novelContactGatePass': maximum_contact_motion <= floor+.0001,
                                 'headAndBlinkMaximumErrorMeters': float(np.max(np.linalg.norm(actual-expected, axis=1))),
                                 'headAndBlinkErrorLimitMeters': head_floor+.0001,
                                 'headAndBlinkGatePass': float(lid_error.max()) <= head_floor+.0001,
                                 'novelContactBoundsInHeadFrame': [
                                     skin_in_head[np.unique(np.concatenate([polygons[i] for i, _ in current-native]))].min(0).tolist(),
                                     skin_in_head[np.unique(np.concatenate([polygons[i] for i, _ in current-native]))].max(0).tolist()]
                                     if current-native else None}
            if record['lid']:
                contacts[objname]['eyeClearance'] = {}
                for eyename, info in eyes.items():
                    center = motion[:3, :3]@info['center']+motion[:3, 3]
                    clearance = float(triangle_radii(actual[record['triangles']], center).min()-info['radius'])
                    native_clearance = clearance_baselines[str(float(amount))][objname][eyename]
                    contacts[objname]['eyeClearance'][eyename] = {
                        'minimumMeters': clearance, 'nativeMinimumMeters': native_clearance,
                        'limitMeters': native_clearance-.0001,
                        'gatePass': clearance >= native_clearance-.0001}
        report['poses'][name] = {'blink': amount, 'contacts': contacts}
        print(name, json.dumps(report['poses'][name]), flush=True)
        if a.measure_only:
            continue
        rt.FRAME.update(original_frame); rt.VIEWS.update(original_views)
        center = np.array([0., -.20, .437])
        rt.FRAME.update(center=(motion[:3, :3]@center+motion[:3, 3]).tolist(), scale=.285)
        for view in ['side', 'threequarter', 'front']:
            rt.VIEWS[view] = (motion[:3, :3]@np.asarray(original_views[view])).tolist()
            rt.render(camera, view, renders/f'face-{name}-{view}.png', 'SINGLE')
        if name in ['rest', 'extreme', 'look']:
            rt.FRAME.update(center=(motion[:3, :3]@np.array([0., -.085, .51])+motion[:3, 3]).tolist(), scale=.34)
            for view in ['front', 'back', 'side', 'threequarter']:
                rt.VIEWS[view] = (motion[:3, :3]@np.asarray(original_views[view])).tolist()
                rt.render(camera, view, renders/f'ear-{name}-{view}-clay.png', 'SINGLE')
                rt.render(camera, view, renders/f'ear-{name}-{view}.png', 'SINGLE', cavity=True)
        if name == 'extreme':
            rt.FRAME.update(center=[0., .185, .245], scale=.27)
            for view in ['back', 'rear-threequarter', 'side']:
                rt.VIEWS[view] = original_views[view]
                rt.render(camera, view, renders/f'hip-tail-{view}-clay.png', 'SINGLE')
                rt.render(camera, view, renders/f'hip-tail-{view}.png', 'SINGLE', cavity=True)
    (a.audit/'detail-verification.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
