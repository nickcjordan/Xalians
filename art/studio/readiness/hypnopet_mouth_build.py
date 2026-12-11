"""Build and preview a closed-mouth candidate on the exact saved rig4 binding."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import rig_test as rt
from readiness import hypnopet_face as face
from readiness.mouth_chin_sheet import section, landmarks


def local_topology(rest, polygons):
    """Exact face region including a static halo around the corrective support."""
    mask = ((abs(rest[:, 0]) < .11) & (rest[:, 1] < -.08)
            & (rest[:, 2] > .27) & (rest[:, 2] < .425))
    chosen = polygons[mask[polygons].any(1)]
    ids = np.unique(chosen)
    remap = np.full(len(rest), -1, int)
    remap[ids] = np.arange(len(ids))
    return ids, remap[chosen]


def main():
    ap = argparse.ArgumentParser()
    for key in ['source', 'build', 'skeleton', 'recipe', 'out', 'cameras']:
        ap.add_argument('--'+key, type=Path, required=True)
    ap.add_argument('--skip-render', action='store_true')
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(a.source))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    spec = json.loads(a.skeleton.read_text())
    bones = rt.mirrored(spec['bones'])
    rt.pose(rig, bones, [])
    bound = rt.evaluated(body)[0]
    rest = rt.mesh_arrays(body.data)
    polygons = np.array([list(p.vertices) for p in body.data.polygons], np.int32)
    edges = np.array([list(e.vertices) for e in body.data.edges], np.int32)
    source = np.load(a.build/'blockout.npz')
    recipe = json.loads(a.recipe.read_text())
    rt.pose(rig, bones, spec['poses']['mouth-closed'])
    articulated = rt.evaluated(body)[0]
    rt.pose(rig, bones, [])
    start = time.monotonic()
    relaxed, tense = face.closed_targets(rest, edges, source['part_id'], source['partKeys'], recipe, articulated)
    face.install(body, rig, rest, relaxed, tense, recipe)
    face.apply(rig, bones)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'rigged.blend'))
    # Native Blender 5.2 drivers are audited only after this saved-file reload.
    bpy.ops.wm.open_mainfile(filepath=str(a.out/'rigged.blend'))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    ids, local = local_topology(rest, polygons)
    floor = rt.overlaps(bound[ids], local.tolist())
    report = {'source': str(a.source), 'sourceSha256': hashlib.sha256(a.source.read_bytes()).hexdigest(),
              'recipe': recipe, 'vertices': len(rest), 'faceVertices': len(ids), 'states': {}}
    triangles = np.concatenate([local[:, [0, 1, 2]], local[:, [0, 2, 3]]])
    keys, labels = list(source['partKeys']), source['part_id'][ids]
    for name, controls in {'rest': {}, 'relaxed': {'mouth': 1.},
                           'tense': {'mouth': 1., 'mouthTension': 1.}}.items():
        face.apply(rig, bones, **controls)
        q = rt.evaluated(body)[0]
        pairs = rt.overlaps(q[ids], local.tolist())-floor
        seg, part, crossing = section(q[ids], triangles, labels, keys.index('tongue'))
        item = landmarks(seg, crossing, keys.index('mouth'), keys.index('tongue'))
        item['newFacePairs'] = len(pairs)
        item['frontWidthsMm'] = {}
        for label, lo, hi in [('chin', .320, .365), ('muzzle', .365, .400), ('cheeks', .400, .440)]:
            chosen = (q[:, 1] < -.200) & (q[:, 2] >= lo) & (q[:, 2] < hi) & (abs(q[:, 0]) < .100)
            item['frontWidthsMm'][label] = float(np.ptp(q[chosen, 0])*1000)
        item['evaluatedSha256'] = hashlib.sha256(q.tobytes()).hexdigest()
        if name == 'rest':
            item['bitwiseEqualBoundRest'] = np.array_equal(q, bound)
        report['states'][name] = item
        np.savez_compressed(a.out/(name+'-surface.npz'), points=q[ids], ids=ids,
                            polygons=local, labels=labels, segments=seg, parts=part)
        print(name, json.dumps(item), flush=True)
    report['seconds'] = time.monotonic()-start
    (a.out/'candidate.json').write_text(json.dumps(report, indent=2))
    if a.skip_render:
        return
    render_closed(a.out/'rigged.blend', a.cameras, a.out, bones, a.out.parent/'jaw-only.npz')


def render_closed(rig_path, cameras, out, bones, jaw_reference):
    """Render held controls from an existing saved rig, including final motion rigs."""
    renderer = Path(__file__).resolve().parents[1]/'packet_render.py'
    sys.argv = [str(renderer), '--', '--scene', str(rig_path), '--cameras', str(cameras),
                '--out', str(out/'renders'), '--only', '__initialize_only__', '--samples', '16']
    setup = runpy.run_path(str(renderer), run_name='__main__')
    sc = setup['sc']
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    for name in ['rest', 'jaw-only', 'relaxed', 'tense']:
        if name == 'jaw-only':
            face.apply(rig, bones)
        else:
            face.apply(rig, bones, mouth=1. if name in ['relaxed', 'tense'] else 0.,
                       mouthTension=1. if name == 'tense' else 0.)
        # Jaw-only comes from the measured source rather than fighting a driver.
        if name == 'jaw-only':
            q = np.load(jaw_reference)['points']
            hold = body.shape_key_add(name='Comparison only', from_mix=False)
            hold.data.foreach_set('co', q.ravel()); hold.value = 1.
            face.apply(rig, bones)
        folder = out/'renders'/name; folder.mkdir(parents=True, exist_ok=True)
        for view, offset in [('front', (0., -1., .06)), ('threequarter', (.75, -.66, .10)), ('side', (1., 0., .04))]:
            target = Vector((0., -.205, .408))
            bpy.ops.object.camera_add(location=target+Vector(offset))
            cam = bpy.context.object
            cam.data.type, cam.data.ortho_scale = 'ORTHO', .218
            cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
            sc.camera = cam
            sc.render.resolution_x = sc.render.resolution_y = 480
            sc.render.filepath = str(folder/(view+'.png'))
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(cam)
        if name == 'jaw-only':
            body.shape_key_remove(hold)
    print('CANDIDATE RENDERS FINISHED', flush=True)


if __name__ == '__main__':
    main()
