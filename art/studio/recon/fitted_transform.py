"""Transform existing fitted facial fields without reauthoring their silhouettes."""
import copy
import hashlib
from pathlib import Path

import numpy as np

import parts
from parts.common import box_corners


def transform_points(points, config, inverse=False):
    """Apply one affine transform about the declared anatomical pivot."""
    matrix = np.asarray(config['matrix'], float)
    pivot = np.asarray(config['pivot'], float)
    shift = np.asarray(config.get('translation', [0, 0, 0]), float)
    if inverse:
        return (np.asarray(points)-pivot-shift)@np.linalg.inv(matrix).T+pivot
    return (np.asarray(points)-pivot)@matrix.T+pivot+shift


def write_part(part, config, path, voxel=.0005):
    """Resample the same part through its inverse transform, including mirrored detail."""
    inst = parts.Instance(part)
    lo, hi = inst.bounds()
    if part['kind'] == 'grid':
        origin, spacing, values = parts.grid._load(part['params'])
        indices = np.argwhere(values < .004)
        if not len(indices):
            raise ValueError('The fitted source grid contains no surface')
        offset = np.asarray(part['params'].get('offset', [0, 0, 0]))
        lo = np.maximum(lo, origin+offset+indices.min(0)*spacing)
        hi = np.minimum(hi, origin+offset+indices.max(0)*spacing)
    corners = transform_points(box_corners(lo, hi), config)
    origin = np.floor((corners.min(0)-.006)/voxel)*voxel
    high = corners.max(0)+.006
    shape = np.ceil((high-origin)/voxel).astype(int)+1
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    yz = np.stack(np.meshgrid(axes[1], axes[2], indexing='ij'), -1).reshape(-1, 2)
    values = np.empty(tuple(shape), np.float32)
    for i, x in enumerate(axes[0]):
        points = np.column_stack([np.full(len(yz), x), yz])
        values[i] = inst.sdf(transform_points(points, config, inverse=True)).reshape(tuple(shape[1:]))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, origin=origin, voxel=voxel, values=values)
    result = copy.deepcopy(part)
    result.pop('mirror', None)
    result['kind'] = 'grid'
    result['params'] = {'file': path.as_posix(),
                        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                        'clip': {'center': ((origin+high)/2).tolist(),
                                 'radii': (high-origin).tolist(), 'blend': 0.}}
    return result

