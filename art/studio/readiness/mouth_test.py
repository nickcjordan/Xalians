"""Install, exercise, measure and render a dense jaw corrective and rigid blink.

Facial proof uses transferred whole-body rig weights. Static distant surface
cannot create a new pair; intersections are measured on the complete moving
region with a larger static halo, using rig_test.overlaps and its area limits.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'blockout/hypnopet'))
from readiness.rig_test import build_armature, evaluated, mesh_arrays, weights
from readiness.rig_test import pose
from readiness.mouth_rig import install
from readiness.mouth_metrics import measure
from recon.eyelids import triangle_radii, rotate_lid
from readiness.mouth_visibility import visible_tongue
from rig_sculpt import skeleton


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--closed-scene', type=Path, required=True)
    ap.add_argument('--config', type=Path, required=True)
    ap.add_argument('--lid-config', type=Path, required=True)
    ap.add_argument('--weights-from', type=Path, required=True)
    ap.add_argument('--cameras', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--samples', type=int, default=24)
    ap.add_argument('--sweep-steps', type=int, default=20)
    ap.add_argument('--skip-render', action='store_true')
    ap.add_argument('--no-pose-scenes', action='store_true', help='Keep metrics, surface arrays and final rig only')
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    config = json.loads(a.config.read_text())
    spec = skeleton()
    provenance = np.load(a.build/'blockout.npz')
    p = provenance['vertices'].astype(float)
    bpy.ops.wm.open_mainfile(filepath=str(a.build/'blockout.blend'))
    body = bpy.data.objects['skin']
    if not np.array_equal(mesh_arrays(body.data).astype(np.float32), p.astype(np.float32)):
        raise ValueError('The dense build and source labels disagree')
    with bpy.data.libraries.load(str(a.closed_scene)) as (src, dst):
        dst.meshes = ['skin']
    target_mesh = dst.meshes[0]
    if target_mesh.get('mouthSourceVerticesSha256') != hashlib.sha256(p.astype(np.float32).tobytes()).hexdigest():
        raise ValueError('The corrective belongs to a different source vertex ordering; regenerate it')
    source_edge = np.empty(len(body.data.edges)*2, np.int32)
    body.data.edges.foreach_get('vertices', source_edge)
    if target_mesh.get('mouthSourceEdgesSha256') != hashlib.sha256(source_edge.tobytes()).hexdigest():
        raise ValueError('The corrective belongs to a different source topology; regenerate it')
    if target_mesh.get('mouthConfigSha256') != hashlib.sha256(a.config.read_bytes()).hexdigest():
        raise ValueError('The corrective belongs to a different mouth recipe; regenerate it')
    closed = mesh_arrays(target_mesh)
    bpy.data.meshes.remove(target_mesh)
    if closed.shape != p.shape:
        raise ValueError('The corrective must use the standby build topology')
    rig, bones, _ = build_armature(spec, None)
    body.name = 'body'
    wmode = weights(body, rig, a.weights_from)
    for modifier in body.modifiers:
        if modifier.type == 'ARMATURE':
            modifier.use_deform_preserve_volume = True
    for name in ['eye-left', 'eye-right']:
        obj = bpy.data.objects[name]
        matrix = obj.matrix_world.copy()
        obj.parent, obj.parent_type, obj.parent_bone = rig, 'BONE', 'head'
        obj.matrix_world = matrix
    lids = json.loads(a.lid_config.read_text())['geometry']['rig']['lids']
    lid_points, lid_triangles = {}, {}
    for lid in lids:
        obj = bpy.data.objects[lid['object']]
        local = mesh_arrays(obj.data)
        matrix = np.asarray(obj.matrix_world)
        lid_points[obj.name] = local@matrix[:3, :3].T+matrix[:3, 3]
        obj.data.calc_loop_triangles()
        triangle = np.empty(len(obj.data.loop_triangles)*3, np.int32)
        obj.data.loop_triangles.foreach_get('vertices', triangle)
        lid_triangles[obj.name] = triangle.reshape(-1, 3)
    tense = None
    if config.get('relaxation') or config.get('tenseRecipe'):
        from recon.mouth_surface import generate
        tense_config = config.get('tenseRecipe') or {k: v for k, v in config.items() if k != 'relaxation'}
        tense = generate(p, source_edge.reshape(-1, 2), provenance['part_id'], provenance['partKeys'], tense_config)
    install(body, rig, p, closed, config, lids, provenance['part_id'], provenance['partKeys'], tense)
    # Resetting matrix_basis also resets the axis of an axis-angle channel.
    # Keep the jaw's driven world-X axis when posing unrelated probe bones.
    jaw_axis = tuple(rig.pose.bones['jaw'].rotation_axis_angle[1:])

    def probe_pose(steps):
        pose(rig, bones, steps)
        rig.pose.bones['jaw'].rotation_axis_angle[1:] = jaw_axis
        rig.update_tag()
        bpy.context.view_layer.update()
    body.data.calc_loop_triangles()
    tris = np.empty(len(body.data.loop_triangles)*3, np.int32)
    body.data.loop_triangles.foreach_get('vertices', tris)
    tris = tris.reshape(-1, 3)
    report = {'construction': 'jaw bone, compensated dense corrective, rigid blink shells',
              'installedJawAxis': jaw_axis,
              'weights': wmode, 'vertices': len(p), 'thresholds': {'crush': .25, 'stretch': 4.},
              'poses': {}, 'sweep': {}, 'inputHashes': {
                  str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in [a.build/'blockout.blend', a.closed_scene, a.config, a.lid_config,
                               Path(__file__), Path(__file__).with_name('mouth_rig.py'),
                               Path(__file__).with_name('mouth_metrics.py')]}}
    report['basisExactlyEqualToSource'] = np.array_equal(mesh_arrays(body.data).astype(np.float32), p.astype(np.float32))
    if tense is not None:
        report['tensionOpenIsolation'] = {}
        for opening in [0., -1.]:
            surfaces = []
            for tension_value in [0., 1.]:
                rig['mouth'], rig['mouthTension'] = opening, tension_value
                rig.update_tag()
                bpy.context.view_layer.update()
                surfaces.append(evaluated(body)[0])
            report['tensionOpenIsolation'][str(opening)] = float(np.max(abs(surfaces[0]-surfaces[1])))
    labels = provenance['part_id']
    keys = list(provenance['partKeys'])
    fixed = ((abs(p[:, 0]) >= .080) | (p[:, 1] >= -.165) | (p[:, 2] <= .290)
             | (p[:, 2] >= .415) | (labels == keys.index('nose')))
    scenes = []
    for name, controls in spec['facialPoses'].items():
        rig['mouth'], rig['blink'] = controls['mouth'], controls['blink']
        rig['mouthTension'] = controls.get('mouthTension', 0.)
        rig.update_tag()
        bpy.context.view_layer.update()
        q, _ = evaluated(body)
        metrics, arrays = measure(p, q, tris, labels, keys)
        metrics['fixedRegionMaximumDisplacement'] = float(np.linalg.norm(q[fixed]-p[fixed], axis=1).max())
        metrics['controls'] = controls
        metrics['lidGeometry'] = {}
        for lid in lids:
            obj = bpy.data.objects[lid['object']]
            local = mesh_arrays(obj.data)
            matrix = np.asarray(obj.matrix_world)
            actual = local@matrix[:3, :3].T+matrix[:3, 3]
            expected = rotate_lid(lid_points[obj.name], lid['pivot'], lid['axis'],
                                  lid['closedDegrees'], controls['blink'])
            radius = triangle_radii(actual[lid_triangles[obj.name]], lid['pivot'])
            metrics['lidGeometry'][obj.name] = {
                'maximumRigidTransformError': float(np.max(abs(actual-expected))),
                'minimumEyeClearance': float(radius.min()-.0375),
                'penetratingTriangles': int((radius < .0375-1e-7).sum())}
        metrics['standbyMaximumError'] = float(np.max(abs(q-p))) if controls['mouth'] == 0 else None
        if controls['mouth'] == 1.:
            expected_closed = tense if controls.get('mouthTension', 0.) and tense is not None else closed
            metrics['closedTargetMaximumError'] = float(np.max(abs(q-expected_closed)))
        # A contact band must be inspected separately from tissue crossings.
        local_tris = arrays['triangles']
        pair_types = {'lipContactCandidates': 0, 'tongueOrOtherFaultPairs': 0}
        for first, second in arrays['pairs']:
            indices = arrays['ids'][local_tris[[first, second]].ravel()]
            points = q[indices]
            contact = (controls['mouth'] == 1. and not np.any(labels[indices] == keys.index('tongue'))
                       and np.max(abs(points[:, 0])) < .035 and np.ptp(points[:, 2]) < .0015
                       and points[:, 1].max() < -.240)
            pair_types['lipContactCandidates' if contact else 'tongueOrOtherFaultPairs'] += 1
        metrics.update(pair_types)
        if controls['mouth'] == 1.:
            metrics['visibility'] = visible_tongue(arrays['target'], arrays['triangles'], labels[arrays['ids']],
                                                  keys.index('tongue'))
        report['poses'][name] = metrics
        np.savez_compressed(a.out/(name+'-surface.npz'), **arrays)
        if not a.no_pose_scenes:
            bpy.ops.wm.save_as_mainfile(filepath=str(a.out/(name+'.blend')))
            scenes.append((name, a.out/(name+'.blend')))
        print('POSE', name, json.dumps(metrics), flush=True)
    for value in np.linspace(-1., 1., 2*a.sweep_steps+1):
        rig['mouth'], rig['blink'] = float(value), 0.
        rig['mouthTension'] = 0.
        rig.update_tag()
        bpy.context.view_layer.update()
        q, _ = evaluated(body)
        metrics, _ = measure(p, q, tris, labels, keys)
        report['sweep'][f'{value:.4f}'] = metrics
        print('SWEEP', value, metrics['newIntersectingPairs'], flush=True)
    if tense is not None:
        report['tensionSweep'] = {}
        states = {(float(closure), float(tension))
                  for closure in [.25, .5, .75, 1.] for tension in np.linspace(0., 1., 11)}
        states.update((float(closure), 1.) for closure in np.linspace(.05, 1., 20))
        for closure, tension in sorted(states):
                rig['mouth'], rig['mouthTension'] = closure, float(tension)
                rig.update_tag()
                bpy.context.view_layer.update()
                q, _ = evaluated(body)
                metrics, _ = measure(p, q, tris, labels, keys)
                report['tensionSweep'][f'{closure:.2f}/{tension:.2f}'] = metrics
                print('TENSION', closure, tension, metrics['newIntersectingPairs'], flush=True)
    rig['mouth'], rig['blink'] = 1., 1.
    probe_pose([['head', 'z', 20.]])
    head = rig.pose.bones['head']
    delta = np.asarray(head.matrix@head.bone.matrix_local.inverted())
    report['headCarrierProbe'] = {}
    for lid in lids:
        obj = bpy.data.objects[lid['object']]
        local, matrix = mesh_arrays(obj.data), np.asarray(obj.matrix_world)
        actual = local@matrix[:3, :3].T+matrix[:3, 3]
        blinked = rotate_lid(lid_points[obj.name], lid['pivot'], lid['axis'], lid['closedDegrees'], 1.)
        expected = blinked@delta[:3, :3].T+delta[:3, 3]
        report['headCarrierProbe'][obj.name] = float(np.max(abs(actual-expected)))
    probe_pose([])
    rig['mouth'] = rig['blink'] = rig['mouthTension'] = 0.
    probe_pose([['tongue1', 'px', 5.]])
    tongue_probe, _ = evaluated(body)
    tongue_mask = labels == keys.index('tongue')
    report['tongueControlProbe'] = {
        'maximumTongueMovement': float(np.linalg.norm(tongue_probe[tongue_mask]-p[tongue_mask], axis=1).max()),
        'maximumOtherSkinMovement': float(np.linalg.norm(tongue_probe[~tongue_mask]-p[~tongue_mask], axis=1).max())}
    probe_pose([])
    rig['mouth'] = rig['blink'] = rig['mouthTension'] = 0.
    rig.update_tag()
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'rigged.blend'))
    # Exercise the handoff file itself. Probe resets must not silently change
    # the driven jaw axis after the earlier per-pose collision measurements.
    bpy.ops.wm.open_mainfile(filepath=str(a.out/'rigged.blend'))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    report['reloadProbe'] = {}
    for name, closure, tension_value, expected in [
            ('standby', 0., 0., p), ('relaxed', 1., 0., closed),
            ('tense', 1., 1., tense if tense is not None else closed)]:
        rig['mouth'], rig['mouthTension'] = closure, tension_value
        rig.update_tag()
        bpy.context.view_layer.update()
        actual, _ = evaluated(body)
        report['reloadProbe'][name] = float(np.max(abs(actual-expected)))
    (a.out/'metrics.json').write_text(json.dumps(report, indent=2))
    report['ok'] = (all(m['newIntersectingPairs'] == 0 and m['fixedRegionMaximumDisplacement'] < 1e-6
                        and m.get('closedTargetMaximumError', 0.) < 1e-6
                        and all(lid['penetratingTriangles'] == 0 and lid['maximumRigidTransformError'] < 1e-6
                                for lid in m['lidGeometry'].values())
                        and (config.get('acceptedHairlineSlit', False)
                             or m.get('visibility', {}).get('visibleTongueSamples', 0) == 0)
                        for m in report['poses'].values())
                    and all(m['newIntersectingPairs'] == 0 for key, m in report['sweep'].items()
                            if float(key) < 1.)
                    and report['basisExactlyEqualToSource']
                    and max(report['headCarrierProbe'].values()) < 1e-6
                    and report['tongueControlProbe']['maximumTongueMovement'] > .00005
                    and report['tongueControlProbe']['maximumOtherSkinMovement'] < 1e-6)
    report['ok'] = report['ok'] and all(m['newIntersectingPairs'] == 0
                                        for m in report.get('tensionSweep', {}).values())
    report['ok'] = report['ok'] and all(error < 1e-6 for error in report.get('tensionOpenIsolation', {}).values())
    report['ok'] = report['ok'] and all(error < 1e-6 for error in report['reloadProbe'].values())
    report['acceptedHairlineSlit'] = config.get('acceptedHairlineSlit', False)
    (a.out/'metrics.json').write_text(json.dumps(report, indent=2))
    if not report['ok']:
        print('RIG NOT READY: inspect metrics before rendering the pose sheet', flush=True)
        return
    if a.skip_render:
        return
    renderer = Path(__file__).resolve().parents[1]/'packet_render.py'
    for name, scene in scenes:
        views = 'head-front' if name.endswith('close') else 'head-front,head-threequarter-left,head-side-left'
        sys.argv = [str(renderer), '--', '--scene', str(scene), '--cameras', str(a.cameras),
                    '--out', str(a.out/'renders'/name), '--only', views, '--samples', str(a.samples)]
        runpy.run_path(str(renderer), run_name='__main__')


if __name__ == '__main__':
    main()
