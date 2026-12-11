"""Build the V39 motion rig from the frozen audit-14 binding and approved face."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import hypnopet_face as face
from readiness import rig_test as rt
from readiness.hypnopet_actions import DEFINITIONS
from readiness.hypnopet_motion_clearance import install as install_clearance

ROOT = Path('C:/dev/art-data/studio/blockout/hypnopet')
AUDIT14 = 'fda5da0eddf7772f027a41dfb63ff857afa325455c59ee8a4fc32965710c4d44'
V39 = '81f974ebc55349cefa80889460ab8c637745b6131a3aeb5b1198012fbaf9a6ca'


def open_checked(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f'Unexpected input for the V39 binding: {path}')
    bpy.ops.wm.open_mainfile(filepath=str(path))
    return bpy.data.objects['body'], bpy.data.objects['rig']


def topology(body):
    indices = np.empty((len(body.data.polygons), 4), np.int32)
    body.data.polygons.foreach_get('vertices', indices.ravel())
    return indices


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rig', type=Path, default=ROOT/'codex-runs/mouth4/audit-14/rigged.blend')
    ap.add_argument('--target', type=Path, default=ROOT/'closedface5/V39/face.blend')
    ap.add_argument('--skeleton', type=Path, default=ROOT/'codex-runs/rig4/skeleton-kept.json')
    ap.add_argument('--report', type=Path, help='Optional installation JSON path')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    dest = a.out/'rigged.blend'
    if dest.resolve() in (a.rig.resolve(), a.target.resolve()):
        raise ValueError('Choose a separate output directory')
    bones = rt.mirrored(json.loads(a.skeleton.read_text())['bones'])
    body, _ = open_checked(a.target, V39)
    target, indices = rt.mesh_arrays(body.data), topology(body)
    body, rig = open_checked(a.rig, AUDIT14)
    if not np.array_equal(indices, topology(body)):
        raise ValueError('V39 must use the exact bound polygon order')
    face.apply(rig, bones)
    rest = rt.evaluated(body)[0]
    raw = rt.mesh_arrays(body.data)
    # Retain the basis and linear positive-mouth driver. Remove the other
    # drivers before deleting their targets so no stale paths survive.
    keys = body.data.shape_keys.key_blocks
    for name in ('Closed mouth tension', 'Internal oral roof motion clearance'):
        key = keys[name]
        key.driver_remove('value')
        body.shape_key_remove(key)
    for prop in ('mouthTension', 'mouth4Recipe', 'mouth4RoofClearanceMeters'):
        del rig[prop]
    key = keys['Relaxed closed mouth']
    key.name = 'V39 closed mouth'
    key.data.foreach_set('co', face.v39_key(raw, rest, target).ravel())
    clearance = install_clearance(body, rig)
    rig['facialTrackDefinitions'] = json.dumps(DEFINITIONS)
    body.data.update()
    face.install_look_controls(rig)
    face.idle_cycle(rig)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest))
    bpy.ops.wm.open_mainfile(filepath=str(dest))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    report = {'rigSha256': hashlib.sha256(dest.read_bytes()).hexdigest(),
              'sourceSha256': AUDIT14, 'targetSha256': V39, 'motionClearance': clearance,
              'keys': list(body.data.shape_keys.key_blocks.keys()), 'idle': {}, 'blendErrorMm': {}}
    report['lookControls'] = {}
    for name, (default, description) in face.LOOK_CONTROLS.items():
        ui = rig.id_properties_ui(name).as_dict()
        if (type(rig[name]) is not float or rig[name] != default or ui['default'] != default
                or ui['description'] != description
                or [ui[k] for k in ('min', 'max', 'soft_min', 'soft_max')] != [0., 1., 0., 1.]):
            raise ValueError(f'Look control failed to round-trip: {name}')
        report['lookControls'][name] = ui
    report['meshes'] = {o.name: o.data.name for o in bpy.context.scene.objects if o.type == 'MESH'}
    for frame in [1, 16, 31, 46, 61, 76]:
        bpy.context.scene.frame_set(frame)
        report['idle'][frame] = [rig['breath'], float(np.degrees(rig.pose.bones['jaw'].rotation_axis_angle[0]))]
    for mouth in np.linspace(0., 1., 21):
        face.apply(rig, bones, mouth=mouth)
        q = rt.evaluated(body)[0]
        expected = rest+mouth*(target-rest)
        error = float(np.linalg.norm(q-expected, axis=1).max()*1000)
        report['blendErrorMm'][str(mouth)] = error
        if error > .01 or (mouth == 0. and q.tobytes() != rest.tobytes()):
            raise ValueError(f'Blend error at {mouth}: {error} mm')
        if rig.pose.bones['jaw'].rotation_axis_angle[0] != 0.:
            raise ValueError('Jaw must stay at rest for closure')
    (a.report or a.out/'installation.json').write_text(json.dumps(report, indent=2))
    print(report, flush=True)


if __name__ == '__main__':
    main()
