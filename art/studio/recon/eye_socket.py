"""Fair retained orbital skin while protecting the eyeball and remote anatomy."""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, label
from scipy.spatial import cKDTree

from recon.grid_warp import region_weight, smooth01
from parts.common import smin, smax


def curved_native_coverage(origin, voxel, coverage, config):
    """Return an upper orbital neighborhood to raw skin with a curved fade.

    The projected ellipse spans depth so its boundary cannot leave a front-facing
    box corner. Coverage reaches zero with zero slope inside the ellipse.
    """
    center = np.asarray(config['center'], float)
    radii = np.asarray(config['radii'], float)
    inner = config.get('inner', .6)
    if center.shape != (2,) or radii.shape != (2,) or np.any(radii <= 0):
        raise ValueError('Projected restoration needs two positive radii')
    if not 0. <= inner < 1.:
        raise ValueError('Restoration inner radius must be in [0, 1)')
    x = origin[0]+np.arange(coverage.shape[0])[:, None, None]*voxel
    z = origin[2]+np.arange(coverage.shape[2])[None, None, :]*voxel
    horizontal = abs(x) if config.get('mirror') else x
    distance = np.sqrt(((horizontal-center[0])/radii[0])**2+((z-center[1])/radii[1])**2)
    restore = 1.-smooth01((distance-inner)/(1.-inner))
    if 'holdAbove' in config:
        fade = config.get('upperFade', .004)
        if fade <= 0.:
            raise ValueError('Upper restoration fade must be positive')
        restore *= smooth01((config['holdAbove']-z)/fade)
    if 'midlineHold' in config:
        low, high = config['midlineHold']
        if high <= low or low < 0.:
            raise ValueError('Midline hold needs increasing nonnegative limits')
        restore *= smooth01((abs(x)-low)/(high-low))
    return (coverage*(1.-restore)).astype(np.float32)


def bounded_coverage(origin, voxel, coverage, region, protect=()):
    """Fade replacement inside its box so native skin owns every remote edge.

    Coverage is sampled separately from the field. Keep this fade continuous
    rather than turning a small nonzero weight into a full replacement.
    """
    axes = [origin[k]+np.arange(coverage.shape[k])*voxel for k in range(3)]
    result = coverage.copy()
    for k, axis in enumerate(axes):
        lo, hi = region['box'][k]
        ramp = region['ramp'][k]
        if ramp <= 0 or hi <= lo:
            raise ValueError('Coverage bounds need increasing limits and positive ramps')
        shape = [1, 1, 1]
        shape[k] = len(axis)
        result *= (smooth01((axis-lo)/ramp)*smooth01((hi-axis)/ramp)).reshape(shape)
    for shield in protect:
        weight = 1.
        for k, axis in enumerate(axes):
            lo, hi = shield['box'][k]
            ramp = shield['ramp'][k]
            shape = [1, 1, 1]
            shape[k] = len(axis)
            weight = weight*(smooth01((axis-lo)/ramp)
                             *smooth01((hi-axis)/ramp)).reshape(shape)
        result *= 1.-weight
    return result.astype(np.float32)


def remove_sampled_islands(values, coverage, step=2, max_cells=1):
    """Remove tiny new solid specks on the build lattice, only at full coverage."""
    sampled = values[::step, ::step, ::step]
    covered = coverage[::step, ::step, ::step]
    labels, _ = label(sampled < 0.)
    sizes = np.bincount(labels.ravel())
    removed = []
    result = values.copy()
    for component in np.flatnonzero((sizes > 0) & (sizes <= max_cells)):
        if component == 0:
            continue
        indices = np.argwhere(labels == component)
        if not np.all(covered[tuple(indices.T)] >= 1.):
            continue
        for index in indices:
            center = index*step
            low = np.maximum(0, center-1)
            high = np.minimum(values.shape, center+2)
            sl = tuple(slice(a, b) for a, b in zip(low, high))
            active = (coverage[sl] >= 1.) & (result[sl] < 0.)
            result[sl][active] = abs(result[sl][active])+.0001
            removed.append(center.tolist())
    return result, removed


def redistance(origin, voxel, values):
    """Recover interior distances from zero crossings before morphing CSG fields."""
    crossings = []
    for axis in range(3):
        a = [slice(None)]*3
        b = a.copy()
        a[axis], b[axis] = slice(None, -1), slice(1, None)
        first, second = values[tuple(a)], values[tuple(b)]
        indices = np.argwhere((first < 0) != (second < 0))
        if len(indices):
            key = tuple(indices.T)
            points = indices.astype(float)
            points[:, axis] += first[key]/(first[key]-second[key])
            crossings.append(origin+points*voxel)
    if not crossings:
        return values.copy()
    tree = cKDTree(np.concatenate(crossings))
    axes = [origin[k]+np.arange(values.shape[k])*voxel for k in range(3)]
    points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
    distance = tree.query(points.reshape(-1, 3), workers=-1)[0].reshape(values.shape)
    gradient = np.sqrt(sum(g*g for g in np.gradient(values, voxel)))
    near = np.clip(values/np.maximum(gradient, .05), -3*voxel, 3*voxel)
    metric = np.where(values < 0, -distance, distance)
    weight = smooth01((distance-voxel)/(2*voxel))
    return (near+(metric-near)*weight).astype(np.float32)


def fair_field(origin, voxel, native, config, underlying=None):
    """Round the socket wall and fill its cup around a fixed ball.

    Work on the complete retained skin so overlapping additions and cuts cannot
    restore an old crease. The bounded weight is zero at all protected anatomy.
    """
    axes = [origin[k]+np.arange(native.shape[k])*voxel for k in range(3)]
    points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
    flat = points.reshape(-1, 3)
    folded = flat.copy()
    folded[:, 0] = abs(folded[:, 0])
    weight = region_weight(config['region'], folded).reshape(native.shape)
    if config.get('pairedWeight'):
        left = region_weight(config['region'], flat)
        right = region_weight(config['region'], flat*[-1., 1., 1.])
        weight = (1.-(1.-left)*(1.-right)).reshape(native.shape)
    if config.get('extent'):
        weight *= region_weight(config['extent'], folded).reshape(native.shape)
    for protected in config.get('protect', []):
        weight *= 1.-region_weight(protected, folded).reshape(native.shape)
    blurred = gaussian_filter(native if underlying is None else underlying, config['sigma']/voxel)
    target = blurred+config.get('offset', 0.)
    if config.get('surface'):
        from parts.mass import sdf
        surface = sdf(config['surface'], flat).reshape(native.shape)
        target = (smax(target, surface, config.get('surfaceBlend', 0.))
                  if config.get('surfaceMode') == 'intersect' else surface)
    for fill in config.get('fills', []):
        target -= fill['amount']*region_weight(fill['region'], folded).reshape(native.shape)
    relative = folded-np.asarray(config['eyeCenter'])
    eye = np.linalg.norm(relative, axis=1)
    for support in config.get('supports', []):
        from parts.mass import sdf
        surface = sdf(support['params'], folded).reshape(native.shape)
        target = smin(target, surface, support.get('blend', .008))
    if config.get('backPlane'):
        plane = config['backPlane']
        axis = np.asarray(plane['axis'], float)
        axis /= np.linalg.norm(axis)
        cap = relative@axis-plane['height']
        if config.get('pairedWeight'):
            left = (flat-np.asarray(config['eyeCenter']))@axis-plane['height']
            right = (flat*[-1., 1., 1.]-np.asarray(config['eyeCenter']))@axis-plane['height']
            cap = smax(left, right, plane.get('midlineBlend', .006))
        target = smax(target, cap.reshape(native.shape),
                      plane.get('blend', .008))
    if config.get('wrap'):
        wrap = config['wrap']
        axis = np.asarray(wrap['axis'], float)
        axis /= np.linalg.norm(axis)
        horizontal = np.cross(axis, [0., 0., 1.])
        horizontal /= np.linalg.norm(horizontal)
        vertical = np.cross(horizontal, axis)
        along = relative@axis
        radial = np.sqrt((relative@horizontal)**2
                         +((relative@vertical)/wrap.get('verticalScale', 1.))**2)
        angle = np.radians(wrap['degrees'])
        opening = radial*np.cos(angle)-along*np.sin(angle)
        shell = eye-config['eyeRadius']-wrap['thickness']
        shell = smax(shell, -opening, wrap.get('edgeBlend', .0015))
        target = smin(target, shell.reshape(native.shape), wrap.get('blend', .010))
        if wrap.get('rim'):
            from parts.sweep import sdf
            rim = wrap['rim']
            ring = []
            for phi in np.linspace(0., 2*np.pi, 49)[:-1]:
                direction = (np.cos(angle)*axis+np.sin(angle)
                             *(np.cos(phi)*horizontal+np.sin(phi)*wrap.get('verticalScale', 1.)*vertical))
                direction /= np.linalg.norm(direction)
                center = np.asarray(config['eyeCenter'])+rim['centerRadius']*direction
                radius = rim['lowerRadius']+(rim['upperRadius']-rim['lowerRadius'])*(.5+.5*np.sin(phi))
                ring.append({'p': center.tolist(), 'r': radius})
            centers = np.array([p['p'] for p in ring])
            pad = rim['upperRadius']+rim.get('blend', .004)+3*voxel
            active = np.all((folded >= centers.min(0)-pad)
                            & (folded <= centers.max(0)+pad), axis=1)
            roll = np.full(len(flat), 1000., np.float32)
            roll[active] = sdf({'closed': True, 'points': ring, 'samples': 2}, folded[active])
            roll = roll.reshape(native.shape)
            target = smin(target, roll, rim.get('blend', .004))
    cavity = eye-config['eyeRadius']-config['clearance']
    if config.get('aperture'):
        aperture = config['aperture']
        axis = np.asarray(aperture['axis'], float)
        axis /= np.linalg.norm(axis)
        along = relative@axis
        radial = np.sqrt(np.maximum(0., eye*eye-along*along))
        angle = np.radians(aperture['degrees'])
        cone = radial*np.cos(angle)-along*np.sin(angle)
        cavity = smin(cavity, cone, aperture.get('blend', .002))
    # A narrow clearance closes the visible cup while preserving the entire ball.
    target = smax(target, -cavity.reshape(native.shape),
                  config.get('contactBlend', 0.))
    result = native+(target-native)*weight
    return result.astype(np.float32), weight


def prepare(spec, config, prefix):
    """Write a bounded orbital replacement, retaining every source part in place."""
    import parts
    voxel = config.get('voxel', .0015)
    origin = np.asarray(config['bounds'][0], float)
    high = np.asarray(config['bounds'][1], float)
    shape = np.rint((high-origin)/voxel).astype(int)+1
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    insts = parts.instances(spec)
    underlying_insts = None
    if config.get('aperture') or config.get('stripOrbit'):
        retained = []
        for part in spec['parts']:
            if part['part'] in config.get('stripParts', []):
                continue
            if not part.get('separate') and part['part'] in ('eyes', 'lids'):
                continue
            if (part['part'] == 'head' and part.get('op') == 'carve'
                    and part['params'].get('center') == config['eyeCenter']):
                continue
            retained.append(part)
        underlying_insts = parts.instances({'parts': retained})
    source_key = {'spec': spec, 'bounds': config['bounds'], 'voxel': voxel,
                  'eyeCenter': config['eyeCenter'], 'stripParts': config.get('stripParts', []),
                  'stripOrbit': bool(config.get('stripOrbit') or config.get('aperture')),
                  'redistance': bool(config.get('redistance')),
                  'producer': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    cache_key = hashlib.sha256(json.dumps(source_key, sort_keys=True).encode()).hexdigest()[:20]
    cache = Path(prefix).parent/('source-'+cache_key+'.npz')
    if config.get('cacheSource') and cache.is_file():
        saved = np.load(cache)
        native = saved['native']
        underlying = saved['underlying'] if 'underlying' in saved else None
        print('Reused orbital source field', cache.name, flush=True)
    else:
        native = np.empty(tuple(shape), np.float32)
        underlying = np.empty_like(native) if underlying_insts else None
        y, z = np.meshgrid(axes[1], axes[2], indexing='ij')
        for i, x in enumerate(axes[0]):
            points = np.column_stack([np.full(y.size, x), y.ravel(), z.ravel()])
            native[i] = parts.union_at(insts, points).reshape(y.shape)
            if underlying_insts:
                underlying[i] = parts.union_at(underlying_insts, points).reshape(y.shape)
            if i % 64 == 0:
                print('Orbital source slice', i, '/', len(axes[0]), flush=True)
        if config.get('redistance'):
            print('Recovering orbital distances', flush=True)
            native = redistance(origin, voxel, native)
            if underlying is not None:
                underlying = redistance(origin, voxel, underlying)
        if config.get('cacheSource'):
            cache.parent.mkdir(parents=True, exist_ok=True)
            payload = {'native': native}
            if underlying is not None:
                payload['underlying'] = underlying
            np.savez_compressed(cache, **payload)
    print('Forming orbital wrap', flush=True)
    corrected, weight = fair_field(origin, voxel, native, config, underlying)
    if config.get('finalPatch'):
        path = Path(str(prefix)+'-patch.npz')
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, origin=origin, voxel=voxel, values=corrected,
                            coverage=(weight > 0).astype(np.float32), record=json.dumps(config))
        params = {'file': path.as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                  'clip': {'center': ((origin+high)*.5).tolist(),
                           'radii': (high-origin).tolist(), 'blend': 0.}}
        return [{'part': 'lids', 'kind': 'grid', 'op': 'replace-after', 'blend': 0., 'params': params}]
    rows = []
    for label, sign, op in [('add', 1, 'add-after'), ('cut', -1, 'carve-after')]:
        values = np.where(weight > 0, sign*corrected, parts.BIG).astype(np.float32)
        path = Path(str(prefix)+'-'+label+'.npz')
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, origin=origin, voxel=voxel, values=values,
                            record=json.dumps(config))
        params = {'file': path.as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                  'clip': {'center': ((origin+high)*.5).tolist(),
                           'radii': (high-origin).tolist(), 'blend': 0.}}
        rows.append({'part': 'lids', 'kind': 'grid', 'op': op, 'blend': 0., 'params': params})
    return rows
