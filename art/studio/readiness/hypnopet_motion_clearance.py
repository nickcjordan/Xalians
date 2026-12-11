"""Invisible oral-roof separation while the head or mouth moves.

The approved mesh contains nearly touching opposing roof quads at its center
plane. Their graph-faired closed targets need a small clearance under float32
head rotation. The key is exactly zero at approved neutral rest.
"""
import numpy as np

from recon.mouth_relaxed import curvature_fade as fade


def roof_delta(rest, edges, distance=.00005):
    p, e = np.asarray(rest), np.asarray(edges)
    degree = np.maximum(np.bincount(e.ravel(), minlength=len(p)), 1)
    neighbor_x = (np.bincount(e[:, 0], weights=p[e[:, 1], 0], minlength=len(p))
                  +np.bincount(e[:, 1], weights=p[e[:, 0], 0], minlength=len(p)))/degree
    x, y, z = p.T
    side = np.sign(x)
    center = abs(x) < 1e-7
    side[center] = np.sign(neighbor_x[center])
    support = (fade((.004-abs(x))/.003)*fade((y+.226)/.006)
               *fade((-.203-y)/.006)*fade((z-.376)/.004)*fade((.390-z)/.004))
    delta = np.zeros_like(p)
    delta[:, 0] = distance*side*support
    return delta


def install(body, rig, distance=.00005):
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
    driver.expression = ('min(1,100*max(0,mouth,0.5*(1-cos(6.283185307179586*phase)),'
                         f'sqrt({rotation})))')
    rig['mouth4RoofClearanceMeters'] = distance
    return {'maximumRawOffsetMeters': float(abs(delta).max()),
            'supportVertices': int(np.any(delta != 0., axis=1).sum()),
            'affectedVertices': int(np.any((rest+delta).astype(np.float32)
                                          != rest.astype(np.float32), axis=1).sum())}
