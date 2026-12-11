"""Render the actual saved breathing/action rig, without intermediate blends."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import hypnopet_actions as acts
from readiness import hypnopet_face as face
from readiness import rig_test as rt
from readiness.hypnopet_render_identity import render_identity


def main():
    ap = argparse.ArgumentParser()
    for key in ['rig', 'skeleton', 'cameras', 'out']:
        ap.add_argument('--'+key, type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    renderer = Path(__file__).resolve().parents[1]/'packet_render.py'
    sys.argv = [str(renderer), '--', '--scene', str(a.rig), '--cameras', str(a.cameras),
                '--out', str(a.out), '--only', '__initialize_only__', '--samples', '16']
    setup = runpy.run_path(str(renderer), run_name='__main__')
    scene = setup['sc']
    spec = json.loads(a.skeleton.read_text()); bones = rt.mirrored(spec['bones'])
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.data.type, camera.data.ortho_scale, camera.data.clip_end = 'ORTHO', .80, 100.
    scene.camera = camera
    scene.render.resolution_x = scene.render.resolution_y = 480
    report = {'rigSha256': hashlib.sha256(a.rig.read_bytes()).hexdigest(),
              'rendererSha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'actionModuleSha256': hashlib.sha256(Path(acts.__file__).read_bytes()).hexdigest(),
              'states': {}, 'breathing': [], 'sheet': {}, 'gifs': {}, 'runOptions': {}}
    cache = {}

    def render(action, normalized, view='threequarter', alternative=False):
        controls = acts.sample(action, normalized, run_open=alternative)
        steps = acts.body_steps(action, normalized, spec['poses'])
        face.apply(rig, bones, steps, **controls)
        vertices = rt.evaluated(body)[0]
        digest = hashlib.sha256(vertices.tobytes()).hexdigest()
        attachments = [(obj.name, rt.evaluated(obj)[0], np.asarray(obj.matrix_world))
                       for obj in bpy.data.objects if obj.type == 'MESH' and obj != body]
        key = render_identity(vertices, attachments, view)
        if key in cache:
            return cache[key]
        offset = Vector((0., -1., .12) if view == 'front' else (.75, -.66, .20)).normalized()
        target = Vector((0., 0., .33))
        camera.location = target+offset*2.
        camera.rotation_euler = (-offset).to_track_quat('-Z', 'Y').to_euler()
        name = f'state-{len(cache):04d}-{view}.png'
        scene.render.filepath = str(a.out/name)
        bpy.ops.render.render(write_still=True)
        report['states'][name] = {'action': action, 'normalized': normalized, 'controls': controls,
                                  'bodySteps': steps, 'view': view, 'evaluatedSha256': digest,
                                  'renderedGeometrySha256': key,
                                  'pngSha256': hashlib.sha256((a.out/name).read_bytes()).hexdigest()}
        cache[key] = name
        return name

    for frame in range(30):
        phase = frame/30.
        report['breathing'].append({view: render('idle', phase, view) for view in ['front', 'threequarter']})
        print('BREATH FRAME', frame, flush=True)
    for action in acts.DEFINITIONS:
        report['sheet'][action] = [dict(normalized=t, image=render(action, t),
                                        controls=acts.sample(action, t)) for t in acts.preview_times(action)]
        (a.out/'render-manifest.json').write_text(json.dumps(report, indent=2))
        print('SHEET ROW', action, flush=True)
    for action in ['idle', 'alert', 'sniff', 'pounce', 'bark', 'yawn']:
        duration = acts.DEFINITIONS[action][2]
        count = max(2, round(duration*12))
        report['gifs'][action] = [render(action, frame/count) for frame in range(count)]
        (a.out/'render-manifest.json').write_text(json.dumps(report, indent=2))
        print('ACTION GIF FRAMES', action, count, flush=True)
    for alternative in [False, True]:
        name = 'open-alternative' if alternative else 'closed-primary'
        report['runOptions'][name] = render('run', .5, alternative=alternative)
    (a.out/'render-manifest.json').write_text(json.dumps(report, indent=2))
    print('ALL ACTUAL RIG RENDERS COMPLETE', len(report['states']), flush=True)


if __name__ == '__main__':
    main()
