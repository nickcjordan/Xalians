"""Invisible oral-roof separation while the head or mouth moves.

The approved mesh contains nearly touching opposing roof quads at its center
plane. The open run, bark and recovery breath contact the split near z=383 mm.
Separate only the center strip under motion, fading out toward V39.
"""
import numpy as np

from recon.mouth_relaxed import curvature_fade as fade


def roof_delta(rest, edges, distance=.000001):
    p, e = np.asarray(rest), np.asarray(edges)
    degree = np.maximum(np.bincount(e.ravel(), minlength=len(p)), 1)
    neighbor_x = (np.bincount(e[:, 0], weights=p[e[:, 1], 0], minlength=len(p))
                  +np.bincount(e[:, 1], weights=p[e[:, 0], 0], minlength=len(p)))/degree
    x, y, z = p.T
    side = np.sign(x)
    center = abs(x) < 1e-7
    side[center] = np.sign(neighbor_x[center])
    support = (fade((.00025-abs(x))/.0002)*fade((y+.222)/.003)
               *fade((-.208-y)/.003)*fade((.001-abs(z-.383))/.0005))
    delta = np.zeros_like(p)
    delta[:, 0] = distance*side*support
    return delta


def install(body, rig, distance=.000001):
    from readiness.rig_test import mesh_arrays
    rest = mesh_arrays(body.data)
    edges = np.array([list(e.vertices) for e in body.data.edges], np.int32)
    delta = roof_delta(rest, edges, distance)
    key = body.shape_key_add(name='Internal oral roof motion clearance', from_mix=False)
    key.data.foreach_set('co', (rest+delta).ravel())
    curve = key.driver_add('value'); driver = curve.driver; driver.type = 'SCRIPTED'
    for name, path in [('mouth', '["mouth"]'), ('phase', '["breath"]'),
                       *[(f'{bone}{i}', f'pose.bones["{bone}"].rotation_quaternion[{i}]')
                         for bone in ['head', 'neck'] for i in [1, 2, 3]]]:
        var = driver.variables.new(); var.name = name; var.type = 'SINGLE_PROP'
        var.targets[0].id, var.targets[0].data_path = rig, path
    rotation = '+'.join(f'{bone}{i}*{bone}{i}' for bone in ['head', 'neck'] for i in [1, 2, 3])
    driver.expression = ('max(0,1-max(0,mouth))*min(1,100*max(0.5*(1-cos(6.283185307179586*phase)),'
                         f'sqrt({rotation})))')
    rig['mouth4RoofClearanceMeters'] = distance
    return {'maximumRawOffsetMeters': float(abs(delta).max()),
            'supportVertices': int(np.any(delta != 0., axis=1).sum()),
            'affectedVertices': int(np.any((rest+delta).astype(np.float32)
                                          != rest.astype(np.float32), axis=1).sum())}
