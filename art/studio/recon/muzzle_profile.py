"""Smooth profile refinements on the retained fitted Hypnopet muzzle."""
import copy
import hashlib
from pathlib import Path

import numpy as np

import parts


def apply(source, config):
    """Replace only the nose, preserving the retained head and every held part."""
    spec = copy.deepcopy(source)
    if config.get('nosePart'):
        spec['parts'] = [p for p in spec['parts'] if p['part'] != 'nose']
        spec['parts'].extend(copy.deepcopy(config['nosePart']))
    return spec


def nose_field(points, config):
    """One rounded button that is wider above its center and tapered underneath."""
    center, radii = np.asarray(config['center']), np.asarray(config['radii'])
    q = points-center
    t = np.clip(q[:, 2]/radii[2], -1, 1)
    q[:, 0] /= 1.+config.get('taper', .4)*t
    return parts.mass.sdf({'center': [0, 0, 0], 'radii': radii}, q)


def write_nose(config, path):
    """Sample the smooth nose volume and place small underside nostrils on it."""
    from recon.muzzle_fit import front_ray
    center = np.asarray(config['center'])
    voxel = .00075
    origin = np.floor((center-[.027, .024, .019])/voxel)*voxel
    shape = (73, 65, 53)
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    points = np.stack(np.meshgrid(*axes, indexing='ij'), -1).reshape(-1, 3)
    values = nose_field(points, config).reshape(shape).astype(np.float32)
    path = Path(path)
    np.savez_compressed(path, origin=origin, voxel=voxel, values=values)
    nose = {'part': 'nose', 'kind': 'grid', 'op': 'add-after',
            'blend': config.get('blend', .002),
            'params': {'file': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                       'clip': {'center': center.tolist(), 'radii': [.06, .06, .05], 'blend': 0.}}}
    x, z = config['radii'][0]*.52, center[2]-config.get('nostrilDrop', .0035)
    y = front_ray(parts.instances({'parts': [nose]}), x, z, center[1]-.03, center[1]+.005)
    nostril = {'part': 'nose', 'kind': 'mass', 'op': 'carve-after', 'mirror': 'x', 'blend': .0006,
               'params': {'center': [x, y+config.get('nostrilInset', .0006), z],
                          'radii': config.get('nostrilRadii', [.0018, .0018, .0014])}}
    return [nose, nostril]
