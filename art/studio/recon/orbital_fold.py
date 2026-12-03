"""Fuse a fixed, additive orbital fold over independently rotating spherical lids."""
import hashlib
import json
from pathlib import Path

import numpy as np

from parts.common import smin, smax
from recon.grid_warp import smooth01


def discard_unfused_additions(values, native):
    """Keep added material only when its sampled component reaches native skin."""
    from scipy.ndimage import label
    labels, _ = label(values < 0.)
    joined = np.unique(labels[native < 0.])
    detached = (labels > 0) & ~np.isin(labels, joined)
    result = values.copy()
    result[detached] = native[detached]
    return result, int(detached.sum())


def fold_field(points, native, config):
    """Add an overhanging annulus without removing any original face material.

    Its rounded opening is specified in front projection to retain the accepted
    iris. The spherical underside clears the complete rotating lip envelope.
    A bounded smooth union seats the outer edge in the original socket skin.
    """
    from recon.eye_contour import periodic
    points = np.asarray(points, float)
    relative = points.copy()
    relative[:, 0] = abs(relative[:, 0])
    relative -= np.asarray(config['eyeCenter'])
    radius = np.linalg.norm(relative, axis=1)
    screen = np.hypot(relative[:, 0], relative[:, 2])
    phi = np.mod(np.arctan2(relative[:, 2], relative[:, 0]), 2*np.pi)
    opening = periodic(np.asarray(config['phi']), np.asarray(config['openingRadii']))(phi)
    gap = screen-opening-config.get('openingAdvance', .0003)
    if config.get('filletOnly'):
        # Only the smooth-union corner is retained. There is no independent
        # spherical band that could stand away from the native face as a flap.
        sphere = radius-config['innerRadius']
        corner = smin(native, sphere, config['filletRadius'])
        corner = smax(corner, -sphere, 0.)
        corner = smax(corner, -gap, config['edgeBlend'])
        target = np.minimum(native, corner)
    else:
        shell = smax(radius-config['outerRadius'], config['innerRadius']-radius, .0002)
        shell = smax(shell, -gap, config['edgeBlend'])
        shell = smax(shell, gap-config['width'], .001)
        target = smin(native, shell, config['skinBlend'])
    if config.get('clipUnionUnderside', True):
        # The fusion must not grow inward into the moving bead's swept space.
        target = np.minimum(native, smax(target, config['innerRadius']-radius, 0.))
    if config.get('restoreInnerField'):
        target = np.where(radius < config['innerRadius'], native, target)
    low, high = config['outerFade']
    weight = 1.-smooth01((gap-low)/(high-low))
    weight *= smooth01((gap+.003)/.002)
    weight *= 1.-smooth01((radius-config['radialFade'][0])/
                          (config['radialFade'][1]-config['radialFade'][0]))
    front_end, front_width = config.get('backFade', [-.001, .006])
    weight *= smooth01((front_end-relative[:, 1])/front_width)
    weight *= smooth01((points[:, 2]-config['holdBelow'])/config['lowerFade'])
    weight *= smooth01((config['holdAbove']-points[:, 2])/config['upperFade'])
    weight *= smooth01((abs(points[:, 0])-.008)/.006)
    # Convex interpolation of an additive union cannot cut the native field.
    return np.minimum(native, native+(target-native)*weight), weight


def prepare(config, prefix):
    """Bake the local additive union against an immutable native field lattice."""
    source = config['source']
    path = Path(source['file'])
    if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
        raise ValueError('The frozen orbital source field changed')
    native = np.load(path)['values']
    origin, voxel = np.asarray(source['origin']), source['voxel']
    values, coverage = np.empty_like(native), np.empty_like(native)
    y, z = np.meshgrid(origin[1]+np.arange(native.shape[1])*voxel,
                       origin[2]+np.arange(native.shape[2])*voxel, indexing='ij')
    for i in range(native.shape[0]):
        points = np.column_stack([np.full(y.size, origin[0]+i*voxel), y.ravel(), z.ravel()])
        value, weight = fold_field(points, native[i].ravel(), config)
        values[i] = value.reshape(y.shape)
        coverage[i] = (weight > 0.).reshape(y.shape)
    if config.get('removeDetachedAdditions'):
        values, removed = discard_unfused_additions(values, native)
        print('Unfused added lattice cells removed:', removed)
    if np.any(values > native):
        raise ValueError('An orbital fold may only add skin')
    for axis in range(3):
        for edge in (0, -1):
            if np.any(np.take(coverage, edge, axis=axis)):
                raise ValueError('Orbital fold coverage reaches the sampling boundary')
    path = Path(str(prefix)+'-patch.npz')
    np.savez_compressed(path, origin=origin, voxel=voxel, values=values,
                        coverage=coverage, record=json.dumps(config))
    high = origin+(np.array(native.shape)-1)*voxel
    return {'part': 'lids', 'kind': 'grid', 'role': 'orbital-fold',
            'op': 'replace-after', 'blend': 0.,
            'params': {'file': path.as_posix(),
                       'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                       'clip': {'center': ((origin+high)/2).tolist(),
                                'radii': (high-origin).tolist(), 'blend': 0.}}}
