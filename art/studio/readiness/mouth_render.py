"""Render measured facial controls directly from the final reusable rig file."""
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
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'blockout/hypnopet'))
from rig_sculpt import facial_poses
from readiness.rig_test import evaluated


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rig', type=Path, required=True)
    ap.add_argument('--cameras', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--samples', type=int, default=24)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    renderer = Path(__file__).resolve().parents[1]/'packet_render.py'
    # Reuse the packet's scene, materials, lighting and render setup without
    # asking it to render a camera. No intermediate Blender scenes are needed.
    sys.argv = [str(renderer), '--', '--scene', str(a.rig), '--cameras', str(a.cameras),
                '--out', str(a.out), '--only', '__initialize_only__', '--samples', str(a.samples)]
    setup = runpy.run_path(str(renderer), run_name='__main__')
    scene, spec = setup['sc'], setup['spec']
    rig, body = bpy.data.objects['rig'], bpy.data.objects['body']
    report = {'rigSha256': hashlib.sha256(a.rig.read_bytes()).hexdigest(),
              'camerasSha256': hashlib.sha256(a.cameras.read_bytes()).hexdigest(),
              'rendererSha256': hashlib.sha256(renderer.read_bytes()).hexdigest(),
              'wrapperSha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'poses': {}}
    for name, controls in facial_poses().items():
        for prop in ['mouth', 'mouthTension', 'blink']:
            rig[prop] = controls.get(prop, 0.)
        rig.update_tag()
        bpy.context.view_layer.update()
        patch = np.load(a.rig.parent/(name+'-surface.npz'))
        actual, _ = evaluated(body)
        error = float(np.max(abs(actual[patch['ids']]-patch['target'])))
        if error > 1e-6:
            raise ValueError(f'{name}: saved rig differs from measured surface by {error}')
        folder = a.out/name
        folder.mkdir(parents=True, exist_ok=True)
        views = ['head-front'] if name.endswith('close') else [
            'head-front', 'head-threequarter-left', 'head-side-left']
        report['poses'][name] = {'controls': controls, 'measuredSurfaceMaximumError': error, 'views': views}
        for cam_spec in spec['cameras']:
            if cam_spec['id'] not in views:
                continue
            target, offset = Vector(cam_spec['target']), Vector(cam_spec['offset'])
            bpy.ops.object.camera_add(location=target+offset)
            camera = bpy.context.object
            camera.data.type, camera.data.ortho_scale, camera.data.clip_end = 'ORTHO', cam_spec['orthoScale'], 100
            camera.rotation_euler = (target-camera.location).to_track_quat('-Z', 'Y').to_euler()
            scene.render.resolution_x = scene.render.resolution_y = cam_spec.get('resolution', spec['resolution'])
            scene.camera = camera
            scene.render.filepath = str(folder/(cam_spec['id']+'.png'))
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(camera)
        print('RENDERED FINAL RIG', name, error, flush=True)
    (a.out.parent/'render-provenance.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
