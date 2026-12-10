"""Render open, half-closed, and closed poses of independent spherical eyelids.

Run through runner.py blender with --build, --config, --out and --cameras.
The config records rigid rotation or a latitude profile for each section of
the lid. Face and balls stay fixed. Complete triangles are checked for clearance.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recon.eyelids import triangle_radii, rotate_lid, section_lid_motion


def rigid_proof(args, geometry):
    """Check configured lid motion while the face and eye objects remain fixed."""
    import bpy
    import hashlib
    import runpy
    from mathutils import Matrix, Vector
    args.out.mkdir(parents=True, exist_ok=True)
    lids = geometry['rig']['lids']
    names = [lid['object'] for lid in lids]
    originals = {name: bpy.data.objects[name].matrix_world.copy() for name in names}
    original_coordinates = {}
    for name in names:
        obj = bpy.data.objects[name]; co = np.empty(len(obj.data.vertices)*3)
        obj.data.vertices.foreach_get('co', co); original_coordinates[name] = co.reshape(-1, 3)
    fixed = {}
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and obj.name not in names:
            co = np.empty(len(obj.data.vertices)*3, np.float32)
            obj.data.vertices.foreach_get('co', co)
            fixed[obj.name] = hashlib.sha256(co.tobytes()+np.asarray(obj.matrix_world).tobytes()).hexdigest()
    report = {'construction': geometry['rig']['mode'],
              'rig': geometry['rig'], 'fixedObjectHashes': fixed, 'stages': {},
              'inputSceneSha256': hashlib.sha256((args.build/'blockout.blend').read_bytes()).hexdigest(),
              'configSha256': hashlib.sha256(args.config.read_bytes()).hexdigest()}
    scenes = []
    fold_params = None
    if geometry.get('staticFold'):
        from parts.grid import sample
        selection = json.loads(args.config.read_text())
        fold_params = next(p['params'] for p in selection['parts']
                           if p.get('role') == 'orbital-fold')
        native_params = geometry['staticFold']['source']
        from recon.grid_warp import trilinear
        native_path = Path(native_params['file'])
        if hashlib.sha256(native_path.read_bytes()).hexdigest() != native_params['sha256']:
            raise ValueError('The frozen native collision source changed')
        native_values = np.load(native_path)['values']
    poses = [('open', 0.), ('half', .5), ('closed', 1.)]
    for amount in args.extra_pose:
        if not 0. <= amount <= 1.:
            raise ValueError('Extra proof poses must be in [0, 1]')
        if amount not in [pose[1] for pose in poses]:
            poses.append((f'pose-{amount:.4f}', amount))
    for stage, amount in sorted(poses, key=lambda pose: pose[1]):
        diagnostics = {}
        for lid in lids:
            obj = bpy.data.objects[lid['object']]
            pivot = Vector(lid['pivot'])
            rotation = Matrix.Rotation(np.radians(lid['closedDegrees'])*amount, 4, Vector(lid['axis']))
            obj.matrix_world = Matrix.Translation(pivot)@rotation@Matrix.Translation(-pivot)@originals[obj.name]
            obj['lidRig'] = json.dumps(lid)
            obj.data.calc_loop_triangles()
            local = original_coordinates[obj.name]
            original = np.asarray(originals[obj.name])
            before = local@original[:3, :3].T+original[:3, 3]
            matrix = np.asarray(obj.matrix_world)
            after = local@matrix[:3, :3].T+matrix[:3, 3]
            if lid.get('profileMotion'):
                after = section_lid_motion(before, lid['pivot'], lid['profileMotion'], amount)
                obj.matrix_world = originals[obj.name]
                inv = np.linalg.inv(original)
                transformed = after@inv[:3, :3].T+inv[:3, 3]
                obj.data.vertices.foreach_set('co', transformed.ravel()); obj.data.update()
                expected = section_lid_motion(before, lid['pivot'], lid['profileMotion'], amount)
                actual = np.empty(len(obj.data.vertices)*3)
                obj.data.vertices.foreach_get('co', actual)
                after = actual.reshape(-1, 3)@original[:3, :3].T+original[:3, 3]
                obj.data.calc_loop_triangles()
            else:
                expected = rotate_lid(before, lid['pivot'], lid['axis'], lid['closedDegrees'], amount)
            indices = np.empty(len(obj.data.loop_triangles)*3, np.int32)
            obj.data.loop_triangles.foreach_get('vertices', indices)
            radii = triangle_radii(after[indices.reshape(-1, 3)], lid['pivot'])
            other_center = np.asarray(geometry['eyeCenter']).copy()
            other_center[0] *= -np.sign(lid['pivot'][0])
            other_radii = triangle_radii(after[indices.reshape(-1, 3)], other_center)
            distance_before = np.linalg.norm(before-lid['pivot'], axis=1)
            distance_after = np.linalg.norm(after-lid['pivot'], axis=1)
            diagnostics[obj.name] = {'vertices': len(local),
                'minimumTriangleClearance': float(radii.min()-geometry['eyeRadius']),
                'penetratingTriangles': int((radii < geometry['eyeRadius']-1e-7).sum()),
                'otherBallMinimumClearance': float(other_radii.min()-geometry['eyeRadius']),
                'otherBallPenetratingTriangles': int((other_radii < geometry['eyeRadius']-1e-7).sum()),
                'minimumOwnSideCoordinate': float((after[:, 0]*np.sign(lid['pivot'][0])).min()),
                'maximumVertexRadiusChange': float(np.max(abs(distance_after-distance_before))),
                'maximumTransformError': float(np.max(abs(after-expected)))}
            if fold_params:
                triangles = after[indices.reshape(-1, 3)]
                probes = np.concatenate([after, triangles.mean(axis=1),
                                         (triangles[:, 0]+triangles[:, 1])*.5,
                                         (triangles[:, 1]+triangles[:, 2])*.5,
                                         (triangles[:, 2]+triangles[:, 0])*.5])
                native = trilinear(np.asarray(native_params['origin']), native_params['voxel'],
                                   native_values, probes, np.inf)
                folded = sample(fold_params, probes)
                crossing = (native > .00005) & (folded < -.00005)
                diagnostics[obj.name]['staticFoldNewSkinCrossings'] = int(crossing.sum())
                diagnostics[obj.name]['staticFoldMaximumSampledPenetration'] = float(
                    np.max(-folded[crossing])) if crossing.any() else 0.
        for name, digest in fixed.items():
            obj = bpy.data.objects[name]
            co = np.empty(len(obj.data.vertices)*3, np.float32)
            obj.data.vertices.foreach_get('co', co)
            if hashlib.sha256(co.tobytes()+np.asarray(obj.matrix_world).tobytes()).hexdigest() != digest:
                raise ValueError('A fixed object changed during the blink: '+name)
        scene = args.out/('blink.blend' if stage == 'closed' else stage+'.blend')
        if not args.check_only:
            bpy.ops.wm.save_as_mainfile(filepath=str(scene.resolve()))
            scenes.append((stage, scene))
        report['stages'][stage] = diagnostics
    report['ok'] = all(lid['penetratingTriangles'] == 0 and lid['otherBallPenetratingTriangles'] == 0
                       and lid.get('staticFoldNewSkinCrossings', 0) == 0
                       for stage in report['stages'].values() for lid in stage.values())
    (args.out/'geometry.json').write_text(json.dumps(report, indent=2)+'\n')
    if args.check_only:
        print('RIGID GEOMETRY CHECK', json.dumps(report), flush=True)
        return
    renderer = Path(__file__).resolve().parents[1]/'packet_render.py'
    cameras = args.cameras or args.build.parents[1]/'board/cameras.json'
    for stage, scene in scenes:
        folder = args.out/('renders' if stage == 'closed' else 'renders-'+stage)
        sys.argv = [str(renderer), '--', '--scene', str(scene), '--cameras', str(cameras),
                    '--out', str(folder), '--only', args.views,
                    '--samples', str(args.samples), '--look', 'clay']
        runpy.run_path(str(renderer), run_name='__main__')
    print('RIGID BLINK PROOF', json.dumps(report), flush=True)


def main():
    import bpy
    parser = argparse.ArgumentParser()
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--cameras', type=Path)
    parser.add_argument('--samples', type=int, default=24)
    parser.add_argument('--extra-pose', type=float, action='append', default=[])
    parser.add_argument('--views', default='head-front,head-threequarter-left')
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    geometry = json.loads(args.config.read_text())['geometry']
    if geometry.get('rig', {}).get('mode') not in ('rigid', 'spherical-sections'):
        parser.error('The proof requires independent spherical lid definitions')
    cameras = args.cameras or args.build.parents[1]/'board/cameras.json'
    if not cameras.is_file():
        parser.error('Provide --cameras for the front and three-quarter views')
    bpy.ops.wm.open_mainfile(filepath=str((args.build/'blockout.blend').resolve()))
    rigid_proof(args, geometry)


if __name__ == '__main__':
    main()
