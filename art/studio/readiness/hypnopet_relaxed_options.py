"""Build and render labeled relaxed targets from mouth4's saved motion rig."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import rig_test as rt, hypnopet_face as face
from readiness.hypnopet_mouth_build import local_topology
from readiness.mouth_chin_sheet import section, landmarks
from recon.mouth_rest_options import sculpt_target, OPTIONS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--option', choices=OPTIONS, required=True)
    ap.add_argument('--number', type=int, required=True)
    ap.add_argument('--render-only', action='store_true')
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    root = Path('C:/dev/art-data/studio/blockout/hypnopet')
    run = root/'codex-runs/mouth5'
    note = run/'orchestrator-note.md'
    print('ORCHESTRATOR', note.read_text() if note.exists() else 'No note present', flush=True)
    out = run/f'audit-{a.number}'
    out.mkdir(exist_ok=True)
    source = root/'codex-runs/mouth4/audit-14/rigged.blend'
    spec = json.loads((root/'codex-runs/rig4/skeleton-kept.json').read_text())
    bones = rt.mirrored(spec['bones'])
    build = np.load(root/'sculpt-654/build/blockout.npz')
    if not a.render_only:
        shutil.copyfile(Path(__file__), out/'build-code.py')
        shutil.copyfile(Path(__file__).resolve().parents[1]/'recon/mouth_rest_options.py', out/'construction-code.py')
        bpy.ops.wm.open_mainfile(filepath=str(source))
        body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
        face.apply(rig, bones)
        bound = rt.evaluated(body)[0]
        rest = rt.mesh_arrays(body.data)
        edges = np.empty(len(body.data.edges)*2, np.int32)
        body.data.edges.foreach_get('vertices', edges)
        edges = edges.reshape(-1, 2)
        key = body.data.shape_keys.key_blocks['Relaxed closed mouth']
        closed = np.empty_like(rest); key.data.foreach_get('co', closed.ravel())
        tension = body.data.shape_keys.key_blocks['Closed mouth tension']
        tense_delta = np.empty_like(rest); tension.data.foreach_get('co', tense_delta.ravel())
        target = sculpt_target(rest, closed, edges, build['part_id'], build['partKeys'], OPTIONS[a.option])
        key.data.foreach_set('co', target.ravel())
        tension.data.foreach_set('co', (tense_delta+closed-target).ravel())
        rig['mouth5Option'] = a.option
        rig['mouth5Settings'] = json.dumps(OPTIONS[a.option])
        bpy.context.preferences.filepaths.save_version = 0
        face.apply(rig, bones)
        bpy.ops.wm.save_as_mainfile(filepath=str(out/'rigged.blend'))
        np.savez_compressed(out/'bound-reference.npz', points=bound)
    bpy.ops.wm.open_mainfile(filepath=str(out/'rigged.blend'))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    face.apply(rig, bones)
    rest = rt.evaluated(body)[0]
    polygons = np.array([list(p.vertices) for p in body.data.polygons], np.int32)
    ids, local = local_topology(rest, polygons)
    floor = rt.overlaps(rest[ids], local.tolist())
    triangles = np.concatenate([local[:, [0, 1, 2]], local[:, [0, 2, 3]]])
    labels = build['part_id'][ids]; keys = list(build['partKeys'])
    report = {'option': a.option, 'config': json.loads(rig['mouth5Settings']),
              'rigSha256': hashlib.sha256((out/'rigged.blend').read_bytes()).hexdigest(), 'states': {}}
    for name, controls in [('rest', {}), ('relaxed', {'mouth': 1.}), ('tense', {'mouth': 1., 'mouthTension': 1.})]:
        face.apply(rig, bones, **controls)
        q = rt.evaluated(body)[0]
        seg, parts, crossing = section(q[ids], triangles, labels, keys.index('tongue'))
        item = landmarks(seg, crossing, keys.index('mouth'), keys.index('tongue'))
        item['newFacePairs'] = len(rt.overlaps(q[ids], local.tolist())-floor)
        report['states'][name] = item
        np.savez_compressed(out/(name+'-surface.npz'), points=q[ids], ids=ids,
                            polygons=local, labels=labels, segments=seg, parts=parts)
        print(name, item, flush=True)
    report['bitwiseBoundRest'] = np.array_equal(rest, np.load(out/'bound-reference.npz')['points'])
    (out/'candidate.json').write_text(json.dumps(report, indent=2))
    renderer = Path(__file__).resolve().parents[1]/'packet_render.py'
    sys.argv = [str(renderer), '--', '--scene', str(out/'rigged.blend'), '--cameras',
                str(Path(__file__).resolve().parents[1]/'blockout/hypnopet/recipe/cameras.json'),
                '--out', str(out/'renders'), '--only', '__initialize_only__', '--samples', '16']
    setup = runpy.run_path(str(renderer), run_name='__main__')
    scene = setup['sc']; rig = bpy.data.objects['rig']
    def render_views(folder):
        folder.mkdir(parents=True, exist_ok=True)
        for view, offset in [('front', (0., -1., .06)), ('threequarter', (.75, -.66, .10)),
                             ('side', (1., 0., .04)), ('sprite', (.75, -.66, .20))]:
            target = Vector((0., 0., .33) if view == 'sprite' else (0., -.205, .408))
            bpy.ops.object.camera_add(location=target+Vector(offset))
            cam = bpy.context.object
            cam.data.type, cam.data.ortho_scale = 'ORTHO', .80 if view == 'sprite' else .218
            cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
            scene.camera = cam
            scene.render.resolution_x = scene.render.resolution_y = 192 if view == 'sprite' else 480
            scene.render.filepath = str(folder/(view+'.png'))
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(cam)

    face.apply(rig, bones, mouth=1.)
    render_views(out/'renders')
    if not (run/'baseline-renders/relaxed/sprite.png').exists():
        # Render the comparison sprites with the identical material and camera.
        sys.argv[sys.argv.index('--scene')+1] = str(source)
        setup = runpy.run_path(str(renderer), run_name='__main__')
        scene = setup['sc']; rig = bpy.data.objects['rig']
        for name, controls in [('rest', {}), ('relaxed', {'mouth': 1.})]:
            face.apply(rig, bones, **controls)
            render_views(run/'baseline-renders'/name)
    print('OPTION FINISHED', a.option, a.number, flush=True)


if __name__ == '__main__':
    main()
