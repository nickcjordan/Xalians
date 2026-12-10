"""Scene application shared by native previews and regenerable full builds."""
import copy
import hashlib
import json
from pathlib import Path

import numpy as np

from recon.eye_variants import combined_surface, relaxed_motion, resized_reference
from recon.eyelids import section_lid_motion
from recon.orbital_frames import rest_frames


def coords(obj):
    co = np.empty(len(obj.data.vertices)*3)
    obj.data.vertices.foreach_get('co', co)
    matrix = np.asarray(obj.matrix_world)
    return co.reshape(-1, 3)@matrix[:3, :3].T+matrix[:3, 3]


def install(obj, points):
    inv = np.linalg.inv(np.asarray(obj.matrix_world))
    obj.data.vertices.foreach_set('co', (points@inv[:3, :3].T+inv[:3, 3]).ravel())
    obj.data.update()


def bound_file(config, key):
    path = Path(config[key])
    if hashlib.sha256(path.read_bytes()).hexdigest() != config[key+'Sha256']:
        raise ValueError('Eye variant dependency changed: '+key)
    return path


def apply_combo(spec, config, out):
    """B2, A2, then solve and bake C1 on the actual resized, seated eye."""
    import bpy
    from mathutils import Vector
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    # Newly linked full-build objects need evaluated transforms before reading
    # world coordinates. Native preview scenes already have evaluated matrices.
    bpy.context.view_layer.update()
    skin = bpy.data.objects['skin']
    original = coords(skin)
    if hashlib.sha256(original.astype(np.float32).tobytes()).hexdigest() != config['sourceVerticesSha256']:
        raise ValueError('Combined eye variant requires the exact 603 skin topology')
    protection = np.load(bound_file(config, 'protection'))
    reference = json.loads(bound_file(config, 'reference').read_text())
    geometry = copy.deepcopy(spec['eyelids'])
    center = np.asarray(geometry['eyeCenter'])
    forward = np.asarray(geometry['rig']['lids'][0]['profileMotion']['forward'])
    target = combined_surface(original, center, forward, protection['weight'],
                              config.get('bridgeFair', False))
    install(skin, target)
    new_center = center-forward*.002
    scale = .9
    for obj in list(bpy.data.objects):
        if obj.type != 'MESH' or not obj.name.startswith(('eye-', 'lid-')):
            continue
        flip = np.array([1 if obj.name.endswith('left') else -1, 1, 1])
        old, new = center*flip, new_center*flip
        if obj.name.startswith('eye-'):
            obj.location += Vector(new-old)
            obj.scale *= scale
            shade = json.loads(obj['shading'])
            for key in ('radius', 'referenceRadius'):
                shade[key] *= scale
            obj['shading'] = json.dumps(shade)
            obj['pivot'] = new.tolist()
        else:
            install(obj, new+(coords(obj)-old)*scale)
    geometry['eyeCenter'] = new_center.tolist()
    geometry['eyeRadius'] *= scale
    geometry['clearance'] *= scale
    for lid in geometry['rig']['lids']:
        flip = np.array([np.sign(lid['pivot'][0]), 1, 1])
        lid['pivot'] = (new_center*flip).tolist()
        for row in lid['profileMotion']['profile']:
            row[0] *= scale
    bpy.context.view_layer.update()
    eye = next(p for p in spec['parts'] if p.get('name') == 'eye-left')
    g = np.asarray(eye['gaze']); g = g/np.linalg.norm(g)
    up = np.array([0., 0., 1.]); gu = g@up
    theta = np.arcsin(eye['shading']['referenceRadius']/spec['eyelids']['eyeRadius']
                      *np.sin(np.radians(eye['shading']['irisDeg'])))
    top = g*np.cos(theta)+(up-g*gu)/np.sqrt(1-gu*gu)*np.sin(theta)
    iris_top = float(new_center[2]+top[2]*geometry['eyeRadius'])
    probe_x = float(new_center[0]+top[0]*geometry['eyeRadius'])
    originals = {lid['object']: coords(bpy.data.objects[lid['object']])
                 for lid in geometry['rig']['lids']}

    def apply_blink(amount):
        for lid in geometry['rig']['lids']:
            install(bpy.data.objects[lid['object']], section_lid_motion(
                originals[lid['object']], lid['pivot'], lid['profileMotion'], amount))
        bpy.context.view_layer.update()

    def eye_at(z):
        hit, _, _, _, obj, _ = bpy.context.scene.ray_cast(
            bpy.context.evaluated_depsgraph_get(), Vector([probe_x, -.6, z]),
            Vector([0, 1, 0]), distance=1.)
        return hit and obj.name == 'eye-left'

    lo, hi = 0., 1.
    for _ in range(18):
        mid = (lo+hi)/2
        apply_blink(mid)
        if eye_at(iris_top):
            lo = mid
        else:
            hi = mid
    fraction = (lo+hi)/2
    apply_blink(fraction)
    seen = [z for z in np.arange(iris_top-.002, iris_top+.002, .000025) if eye_at(z)]
    actual = max(seen) if seen else None
    reference = resized_reference(reference, scale, new_center-center)
    upper = next(l['profileMotion'] for l in geometry['rig']['lids'] if l['object'] == 'lid-upper-left')
    lower = next(l['profileMotion'] for l in geometry['rig']['lids'] if l['object'] == 'lid-lower-left')
    reference['restFrames'] = rest_frames(reference, upper, lower, fraction)
    for lid in geometry['rig']['lids']:
        lid['profileMotion'] = relaxed_motion(lid['profileMotion'], fraction)
        obj = bpy.data.objects[lid['object']]
        obj['lidRig'] = json.dumps(lid)
        obj['pivot'] = lid['pivot']
    if config.get('skinPatch'):
        from recon.subtractive_fairing import apply_bound_patch
        # Solve the approved rest pose against the approved 620 surface first.
        # Then replace only skin, retaining identical eyes, lids and blink.
        install(skin, apply_bound_patch(dict(subtractiveFacePatch=config['skinPatch']), original))
    changed = np.linalg.norm(coords(skin)-original, axis=1)
    report = dict(order=['B2', 'A2', 'C1'], scale=scale, setbackMm=2,
                  bridgeTrial=config.get('bridgeFair', False),
                  upperBlinkFraction=fraction, lowerBlinkFraction=fraction,
                  irisTopMm=iris_top*1000,
                  actualUpperVisibleEdgeMm=actual*1000 if actual is not None else None,
                  upperEdgeErrorMm=(actual-iris_top)*1000 if actual is not None else None,
                  heldAnatomyMaximumMoveMm=float(changed[protection['held']].max()*1000),
                  partMaximumMoveMm={str(k): float(changed[protection['part_id'] == i].max(initial=0)*1000)
                                     for i, k in enumerate(protection['partKeys'])},
                  sourceVerticesSha256=config['sourceVerticesSha256'])
    (out/'orbital-construction.json').write_text(json.dumps(report, indent=2))
    (out/'orbital-reference.json').write_text(json.dumps(reference))
    (out/'orbital-config.json').write_text(json.dumps(dict(geometry=geometry, parts=spec['parts'],
                                                         recipe=config), indent=1))
    return report
