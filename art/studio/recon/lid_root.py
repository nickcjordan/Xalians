"""Fit hidden lid-root thickness beneath an unchanged source head."""
import hashlib
import json

import numpy as np
from scipy.ndimage import gaussian_filter

from recon.eyelids import rotate_lid
from recon.grid_warp import smooth01, trilinear


def first_solid_interval(values, radii):
    """Return the first native-skin radial interval on each outward eye ray."""
    inside = values < 0.
    present = np.any(inside, axis=1)
    first = np.argmax(inside, axis=1)
    after = np.arange(len(radii))[None, :] > first[:, None]
    gaps = after & ~inside
    has_exit = np.any(gaps, axis=1)
    end = np.argmax(gaps, axis=1)
    entry = radii[first].copy()
    exit_radius = np.full(len(values), radii[-1])
    rows = np.flatnonzero(has_exit & present)
    j = end[rows]
    a, b = values[rows, j-1], values[rows, j]
    exit_radius[rows] = radii[j-1]-a*(radii[j]-radii[j-1])/np.maximum(b-a, 1e-12)
    entry[~present] = np.inf
    exit_radius[~present] = -np.inf
    return entry, exit_radius, present


def fit_outer_profile(spec, params, rig, config):
    """Flare only hidden roots, retaining the spherical inner surface and lip.

    Fully flared roots fit native skin over a sampled rigid blink. This
    changes only the separate lid mesh. It never edits or deforms the face.
    """
    import parts
    if np.ptp(np.asarray(params['profile'])[:, 1]) > 1e-8:
        raise ValueError('Root fitting currently requires a constant opening latitude')
    insts = parts.instances(spec)
    source = config.get('sourceField')
    if source:
        from pathlib import Path
        path = Path(source['file'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('The frozen head measurement lattice changed')
        cached = np.load(path)['values']
        origin = np.asarray(source['origin'])
        voxel = source['voxel']

    def native_at(points):
        if not source:
            return parts.union_at(insts, points)
        value = trilinear(origin, voxel, cached, points, np.nan)
        missing = ~np.isfinite(value)
        if np.any(missing):
            value[missing] = parts.union_at(insts, points[missing])
        return value

    base = params['radius']+params['clearance']+params['thickness']
    qs = np.linspace(-.98, .98, config.get('qSamples', 25))
    offsets = np.linspace(0., params['lengthRadians'], config.get('offsetSamples', 61))
    q, offset = np.meshgrid(qs, offsets, indexing='ij')
    sign = 1. if params['upper'] else -1.
    latitude = params['profile'][0][1]+sign*offset
    transverse = np.sqrt(1.-q*q)
    directions = (q[..., None]*np.asarray(params['axis'])
                  +transverse[..., None]*(np.cos(latitude)[..., None]*np.asarray(params['forward'])
                                          +np.sin(latitude)[..., None]*np.asarray(params['up'])))
    directions = directions.reshape(-1, 3)
    radii = np.linspace(base, config['maximumRadius'], config.get('radialSamples', 61))
    max_entry = np.full(len(directions), base)
    min_exit = np.full(len(directions), radii[-1])
    all_present = np.ones(len(directions), bool)
    pose_count = config.get('poseCount', 17)
    for amount in np.linspace(0., 1., pose_count):
        rotated = rotate_lid(directions, [0., 0., 0.], rig['axis'], rig['closedDegrees'], amount)
        points = np.asarray(params['center'])+rotated[:, None, :]*radii[None, :, None]
        values = native_at(points.reshape(-1, 3)).reshape(len(directions), len(radii))
        entry, exit_radius, present = first_solid_interval(values, radii)
        max_entry = np.maximum(max_entry, entry)
        min_exit = np.minimum(min_exit, exit_radius)
        all_present &= present
    from parts.eyelid import swept_radius_limit
    min_exit = np.minimum(min_exit, swept_radius_limit(params, directions))
    tuck = config.get('tuck', .001)
    feasible = all_present & (max_entry+tuck < min_exit-tuck)
    target = np.where(feasible, np.maximum(base, min_exit-tuck), base)
    ramp = smooth01((offset-config['startOffset'])/config['fadeRadians'])
    if config.get('canthusFade'):
        start, end = config['canthusFade']
        ramp *= 1.-smooth01((abs(q)-start)/(end-start))
    outer = base+(target.reshape(q.shape)-base)*ramp
    outer = gaussian_filter(outer, [1., 1.])
    full_root = feasible.reshape(q.shape) & (ramp >= 1.)
    outer[full_root] = np.maximum(outer[full_root],
                                  (max_entry+tuck).reshape(q.shape)[full_root])
    outer = np.minimum(outer, np.where(feasible, np.maximum(base, min_exit-tuck), base).reshape(q.shape))
    outer = np.maximum(outer, base)
    outer[offset <= config['startOffset']] = base
    profile = {'q': qs.tolist(), 'offset': offsets.tolist(), 'radii': outer.tolist()}
    report = {'baseOuterRadius': base, 'maximumOuterRadius': float(outer.max()),
              'maximumRootThickness': float(outer.max()-params['radius']-params['clearance']),
              'feasibleSamples': int(feasible.sum()), 'totalSamples': int(feasible.size),
              'poseCount': pose_count,
              'sourceSpecSha256': hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest(),
              'settings': config}
    return profile, report
