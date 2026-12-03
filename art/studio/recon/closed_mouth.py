"""Authored closed-mouth target, regenerated through the normal sculpt recipe."""
import copy


def apply(spec, config=None):
    config = config or {}
    result = copy.deepcopy(spec)
    fill = {'part': 'mouth', 'kind': 'mass', 'op': 'add-after',
            'blend': config.get('blend', .009), 'role': 'closed-mouth-fill',
            'params': {'center': config.get('center', [0., -.245, .368]),
                       'radii': config.get('radii', [.044, .028, .027]), 'exponent': 2.}}
    corners = {'part': 'mouth', 'kind': 'mass', 'op': 'add-after', 'mirror': 'x',
               'blend': .008, 'role': 'closed-mouth-corners',
               'params': {'center': [.032, -.241, .382], 'radii': [.013, .022, .015], 'exponent': 2.}}
    backing = {'part': 'mouth', 'kind': 'mass', 'op': 'add-after', 'blend': .004,
               'role': 'closed-mouth-backing', 'params': {'center': [0., -.218, .366],
                    'radii': [.043, .041, .030], 'exponent': 2.}}
    seam = {'part': 'mouth', 'kind': 'sweep', 'op': 'carve-after', 'blend': .0003,
            'role': 'closed-mouth-line', 'params': {'samples': 8, 'up': [0., 1., 0.],
                'points': [[x, -.276+.005*(x/.026)**2, .3735-.0006*(x/.026)**2,
                            config.get('lineRadius', .00085)*scale, 6.]
                           for x, scale in zip([-.026, -.020, -.012, 0., .012, .020, .026],
                                               [.15, .75, 1., 1., 1., .75, .15])]}}
    result['parts'].extend([fill, corners, backing, seam])
    result['closedMouth'] = {'construction': 'filled oral opening with a shallow neutral lip line',
                            'config': config}
    return result


def prepare(spec, config, prefix):
    """Apply the fill after late mouth cuts using a bounded final field patch."""
    import hashlib
    import json
    from pathlib import Path
    import numpy as np
    import parts
    from parts.common import smin, smax
    from recon.mouth_corrective import smoothstep
    recipe = apply(spec, config)
    source = parts.instances(spec)
    changes = parts.instances({'parts': recipe['parts'][len(spec['parts']):]})
    voxel = config.get('targetVoxel', .001)
    origin = np.array([-.070, -.315, .305])
    high = np.array([.070, -.170, .415])
    shape = np.rint((high-origin)/voxel).astype(int)+1
    values, coverage = np.empty(shape, np.float32), np.empty(shape, np.float32)
    y, z = np.meshgrid(origin[1]+np.arange(shape[1])*voxel,
                       origin[2]+np.arange(shape[2])*voxel, indexing='ij')
    for i in range(shape[0]):
        points = np.column_stack([np.full(y.size, origin[0]+i*voxel), y.ravel(), z.ravel()])
        native = parts.union_at(source, points)
        field = native.copy()
        for inst in changes:
            if inst.op == 'carve-after':
                field = smax(field, -inst.sdf(points), inst.blend)
            else:
                field = smin(field, inst.sdf(points), inst.blend)
        x, yy, zz = points.T
        cap = .390+.014*smoothstep((abs(x)-.018)/.020)
        blend = (smoothstep((.065-abs(x))/.012)*smoothstep((-.180-yy)/.025)
                 *smoothstep((zz-.312)/.012)*smoothstep((cap-zz)/.006))
        values[i] = (native+(field-native)*blend).reshape(y.shape)
        coverage[i] = ((abs(field-native) > 1e-9) & (blend > 0.)).reshape(y.shape)
    path = Path(str(prefix)+'.npz')
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, origin=origin, voxel=voxel, values=values, coverage=coverage,
                        recipe=json.dumps(config))
    patch = {'part': 'mouth', 'kind': 'grid', 'op': 'replace-after', 'blend': 0.,
             'role': 'closed-mouth-target', 'params': {'file': path.as_posix(),
                 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                 'clip': {'center': ((origin+high)/2).tolist(), 'radii': (high-origin).tolist(), 'blend': 0.}}}
    result = copy.deepcopy(spec)
    result['parts'].append(patch)
    result['closedMouth'] = {'recipe': recipe['closedMouth'], 'patch': patch}
    return result
