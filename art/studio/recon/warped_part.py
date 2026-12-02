"""Carry an authored part through the same space map as its surrounding grid."""
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from parts import Instance
from recon.grid_warp import region_inverse, region_weight


def distances(part, warp, points, mirror_warp=False):
    """Sample the original part through an inverse region scale, preserving its operation."""
    if warp.get('kind') != 'scale':
        raise ValueError('Authored part carry requires a region scale map')
    points = np.asarray(points, float)
    probe = points.copy()
    if mirror_warp:
        probe[:, 0] = np.abs(probe[:, 0])
    q = region_inverse(warp, probe)
    scale = 1+region_weight(warp['region'], q)*(min(warp['factors'])-1)
    if mirror_warp:
        q[:, 0] *= np.where(points[:, 0] < 0, -1, 1)
    return Instance(part).sdf(q)*scale


def bake(part, warp, path, voxel=.0015, mirror_warp=False):
    """Bake a small padded grid and return a hash-bound replacement part."""
    instance = Instance(part)
    lo, hi = instance.bounds()
    lo = np.floor((lo-.025)/voxel)*voxel
    hi = np.ceil((hi+.025)/voxel)*voxel
    axes = [np.arange(lo[k], hi[k]+voxel*.5, voxel) for k in range(3)]
    Y, Z = np.meshgrid(axes[1], axes[2], indexing='ij')
    values = np.empty(tuple(len(a) for a in axes), np.float32)
    for i, x in enumerate(axes[0]):
        points = np.stack([np.full(Y.size, x), Y.ravel(), Z.ravel()], axis=1)
        values[i] = distances(part, warp, points, mirror_warp).reshape(Y.shape)
    path = Path(path)
    np.savez_compressed(path, origin=lo, voxel=np.float64(voxel), values=values,
                        record=json.dumps({'part': part, 'warp': warp, 'mirrorWarp': mirror_warp}))
    replacement = copy.deepcopy(part)
    replacement['kind'] = 'grid'
    replacement['params'] = {'file': path.as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                             'clip': {'center': ((lo+hi)/2).tolist(),
                                      'radii': ((hi-lo)*2).tolist(), 'blend': 0}}
    return replacement
