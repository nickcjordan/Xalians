"""Add breathing and a native idle preview to the retained closed-mouth rig."""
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


def main():
    ap = argparse.ArgumentParser()
    for key in ['rig', 'skeleton', 'out']:
        ap.add_argument('--'+key, type=Path, required=True)
    ap.add_argument('--roof-clearance', type=float, default=.00005,
                    help='Internal motion-only roof clearance in meters; zero reproduces the superseded audit-13 setup')
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(a.skeleton.read_text()); bones = rt.mirrored(spec['bones'])
    bpy.ops.wm.open_mainfile(filepath=str(a.rig))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    before = {}
    for mouth, tension in [(0., 0.), (1., 0.), (1., 1.)]:
        face.apply(rig, bones, mouth=mouth, mouthTension=tension)
        before[str((mouth, tension))] = rt.evaluated(body)[0]
    face.apply(rig, bones)
    face.install_breath(rig)
    clearance = install_clearance(body, rig, a.roof_clearance) if a.roof_clearance else None
    rig['facialTrackModule'] = 'readiness.hypnopet_actions'
    rig['facialTrackDefinitions'] = json.dumps(DEFINITIONS)
    face.apply(rig, bones)
    face.idle_cycle(rig)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'rigged.blend'))
    bpy.ops.wm.open_mainfile(filepath=str(a.out/'rigged.blend'))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    report = {'closedRig': str(a.rig), 'closedRigSha256': hashlib.sha256(a.rig.read_bytes()).hexdigest(),
              'endpointPreservation': {}, 'nativeIdle': {}, 'motionClearance': clearance}
    # Inspect the active native cycle before direct controls detach it.
    for frame in [1, 16, 31, 46, 61, 76]:
        bpy.context.scene.frame_set(frame)
        report['nativeIdle'][str(frame)] = {'phase': float(rig['breath']),
            'jawDegrees': float(np.degrees(rig.pose.bones['jaw'].rotation_axis_angle[0]))}
    for mouth, tension in [(0., 0.), (1., 0.), (1., 1.)]:
        face.apply(rig, bones, mouth=mouth, mouthTension=tension)
        q = rt.evaluated(body)[0]
        report['endpointPreservation'][str((mouth, tension))] = {
            'bitwiseEqual': np.array_equal(q, before[str((mouth, tension))]),
            'maxError': float(np.max(abs(q-before[str((mouth, tension))]))),
            'note': 'At closure, the separate internal roof key intentionally adds at most the configured clearance. Rest must remain bitwise exact.'}
    (a.out/'installation.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
