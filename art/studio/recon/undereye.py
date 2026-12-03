"""Bounded spherical skin bands and cheek surfaces around separate eyelids.

The current recipe replaces the lower orbital field with faired cheek skin and
a concentric band whose medial extent follows the measured cup. Fairing runs
after every support union. A front visibility constraint prevents new iris
occlusion while allowing the obsolete skin rim to be removed. Earlier chart
and conical constructions remain available to reproduce diagnostic trials.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

from recon.grid_warp import smooth01
from parts.common import smin, smax


def chart_sample(chart, horizontal, vertical):
    """Bilinear front depths in the eye's horizontal/vertical frame."""
    from scipy.ndimage import map_coordinates
    q = (np.asarray(horizontal)-chart['origin'][0])/chart['step']
    z = (np.asarray(vertical)-chart['origin'][1])/chart['step']
    return map_coordinates(chart['depth'], [q, z], order=1, mode='nearest')


def front_visibility(points, config):
    """Where new skin may be added without covering the held front aperture."""
    folded = np.asarray(points, float).copy()
    folded[:, 0] = abs(folded[:, 0])
    relative = folded-np.asarray(config['center'])
    screen = np.hypot(relative[:, 0], relative[:, 2])
    phi = np.mod(np.arctan2(relative[:, 2], relative[:, 0]), 2*np.pi)
    aperture = config['aperture']
    radius = np.interp(phi, np.r_[aperture['azimuth'], 2*np.pi],
                       np.r_[aperture['screenRadius'], aperture['screenRadius'][0]])
    weight = smooth01((screen-radius)/config['apertureGuard'])
    if config.get('guardFrontOnly'):
        globe_front = np.sqrt(np.maximum(config.get('eyeRadius', .0375)**2-screen*screen, 0.))
        foreground = smooth01((-relative[:, 1]-globe_front+.001)/.002)
        weight = 1.-foreground*(1.-weight)
    return weight


def preserve_front_air(original, candidate, visibility):
    """Allow old skin removal while preventing additions across visible iris rays."""
    delta = candidate-original
    return original+np.maximum(delta, 0.)+np.minimum(delta, 0.)*visibility


def orbital_target(points, native, config):
    """Form a spherical band or a recorded earlier support construction.

    The band branch uses analytic angular bounds and a smooth native union.
    Earlier support-only and full-recut branches reproduce the recorded trials.
    The front visibility guard can leave hidden wrap behind the globe intact.
    """
    points = np.asarray(points, float).copy()
    points[:, 0] = abs(points[:, 0])
    relative = points-np.asarray(config['center'])
    radius = np.linalg.norm(relative, axis=1)
    horizontal = relative@np.asarray(config['axis'])
    vertical = relative[:, 2]
    azimuth = np.mod(np.arctan2(vertical, relative[:, 0]), 2*np.pi)
    aperture = config['aperture']
    phis = np.r_[aperture['azimuth'], 2*np.pi]
    screen_radius = np.interp(azimuth, phis, np.r_[aperture['screenRadius'], aperture['screenRadius'][0]])
    angle = np.arcsin(np.clip(screen_radius/config['cavityRadius'], 0., .999))
    along = -relative[:, 1]
    screen = np.hypot(relative[:, 0], vertical)
    cone = screen*np.cos(angle)-along*np.sin(angle)
    support = radius-config['supportRadius']
    if config.get('construction') == 'spherical-band':
        forward = relative@np.asarray(config['forward'])
        latitude = np.arctan2(vertical, forward)
        boundary = np.radians(config['bandAngleDegrees'])
        if config.get('medialBandAngleDegrees') is not None:
            medial = smooth01((config.get('medialAngleStart', .020)-horizontal)
                              /config.get('medialAngleWidth', .040))
            boundary += np.radians(config['medialBandAngleDegrees']-config['bandAngleDegrees'])*medial
        half = config['bandLengthRadians']*.5
        delta = -(latitude-boundary)-half
        delta = np.arctan2(np.sin(delta), np.cos(delta))
        lower = (abs(delta)-half)*np.maximum(np.hypot(forward, vertical), .002)
        side = config['sideBandStart']-abs(horizontal)
        covered = smin(lower, side, .002)
        shell = smax(radius-config['supportRadius'], config['cavityRadius']-radius, .0002)
        target = smax(shell, covered, config.get('bandEdgeBlend', .001))
        if config.get('bandUnion'):
            joined = smin(native, target, config['supportBlend'])
            if config.get('innerBlend'):
                inner_weight = smooth01((config.get('innerBlendStart', -.002)-horizontal)
                                        /config.get('innerBlendWidth', .030))
                wider = smin(native, target, config['innerBlend'])
                joined += (wider-joined)*inner_weight
            target = smax(joined, config['cavityRadius']-radius, 0.)
    elif config.get('apertureOrder') == 'support-only':
        support = smax(support, -cone, config.get('apertureBlend', .0005))
        support = smax(support, config['cavityRadius']-radius, 0.)
        target = smin(native, support, config['supportBlend'])
        target = smax(target, config['cavityRadius']-radius, 0.)
    else:
        closed = smin(native, support, config['supportBlend'])
        target = smax(closed, config['cavityRadius']-radius, 0.)
        target = smax(target, -cone, config.get('apertureBlend', .0005))
    # The top of the lower-orbit band follows a curved U, rather than a level cut.
    upper = config['upperCenter']+config['upperSideRise']*np.minimum((horizontal/.040)**2, 1.)
    projected = np.hypot(horizontal, vertical)
    weight = 1.-smooth01((projected-config['fullRadius'])/config['radialFade'])
    weight *= 1.-smooth01((radius-config.get('distanceFull', .055))/config.get('distanceFade', .020))
    weight *= smooth01((upper-vertical)/config['upperFade'])
    weight *= smooth01((points[:, 0]-config['midlineHold'])/config['midlineFade'])
    weight *= smooth01((points[:, 2]-config['bottomHold'])/config['bottomFade'])
    # A depth fade keeps the rear skull and the nose tip outside the patch.
    weight *= smooth01((along-config['backHold'])/config['backFade'])
    weight *= 1.-smooth01((along-config['frontFull'])/config['frontFade'])
    if config.get('apertureGuard') and not config.get('preserveFrontVisibility'):
        weight *= front_visibility(points, config)
    for shield in config.get('protect', []):
        distance = np.linalg.norm((points-np.asarray(shield['center']))/np.asarray(shield['radii']), axis=1)
        weight *= smooth01((distance-1.)/shield.get('fade', .4))
    return target, weight


def cheek_pullback(points, config):
    """Inverse-sample a small cheek-crest retraction with a compact curved fade."""
    points = np.asarray(points, float)
    folded = points.copy()
    folded[:, 0] = abs(folded[:, 0])
    relative = folded-np.asarray(config['center'])
    frame = np.column_stack([relative@np.asarray(config['axis']),
                             relative@np.asarray(config['forward']), relative[:, 2]])
    warp = config['warp']
    distance = np.linalg.norm((frame-np.asarray(warp['center']))/np.asarray(warp['radii']), axis=1)
    weight = smooth01((1.-distance)/warp.get('fade', .7))
    direction = np.asarray(warp.get('direction', config['forward']), float)
    direction /= np.linalg.norm(direction)
    shift = weight[:, None]*warp['amount']*direction
    shift[:, 0] *= np.where(points[:, 0] < 0., -1., 1.)
    return points+shift


def validate_warp(config):
    """Bound the inverse warp's directional derivative to prevent folded maps."""
    warp = config['warp']
    direction = np.asarray(warp.get('direction', config['forward']), float)
    length = np.linalg.norm(direction)
    radii = np.asarray(warp['radii'], float)
    fade = warp.get('fade', .7)
    if length == 0. or np.any(radii <= 0.) or not 0. < fade <= 1. or warp['amount'] < 0.:
        raise ValueError('Cheek warp needs positive radii, a direction, and a valid fade')
    direction /= length
    frame = np.array([config['axis'], config['forward'], [0., 0., 1.]])
    derivative_bound = warp['amount']*1.5/fade*np.linalg.norm((frame@direction)/radii)
    if derivative_bound >= 1.:
        raise ValueError('Cheek warp can fold its inverse sampling map')
    return float(derivative_bound)


def cheek_target(points, config, chart):
    """Return a cheek field and compact influence, reflected about the face."""
    points = np.asarray(points, float).copy()
    points[:, 0] = abs(points[:, 0])
    relative = points-np.asarray(config['center'])
    horizontal = relative@np.asarray(config['axis'])
    forward = relative@np.asarray(config['forward'])
    vertical = relative[:, 2]
    radius = config['anchorRadius']
    sine = np.sin(np.radians(config['lowerAngleDegrees']))
    projected = np.hypot(horizontal, vertical/sine)
    scale = radius/np.maximum(projected, 1e-12)
    edge_q, edge_z = horizontal*scale, vertical*scale
    edge_front = np.sqrt(np.maximum(radius*radius-edge_q*edge_q-edge_z*edge_z, 0.))
    native_front = chart_sample(chart, horizontal, vertical)
    distance = projected-radius
    transition = smooth01(distance/config['cheekBlend'])
    front = edge_front*(1.-transition)+native_front*transition
    target = np.maximum(forward-front, config['cavityRadius']-np.linalg.norm(relative, axis=1))
    # Smooth curved masks end inside the sampled box, never on a box face.
    weight = 1.-smooth01((projected-config['fullRadius'])/config['radialFade'])
    weight *= smooth01((-vertical-config['upperHold'])/config['upperFade'])
    weight *= smooth01((forward-config['backHold'])/config['backFade'])
    weight *= 1.-smooth01((forward-config['frontFull'])/config['frontFade'])
    weight *= smooth01((points[:, 0]-config['midlineHold'])/config['midlineFade'])
    weight *= smooth01((points[:, 2]-config['bottomHold'])/config['bottomFade'])
    for shield in config.get('protect', []):
        distance = np.linalg.norm((points-np.asarray(shield['center']))/np.asarray(shield['radii']), axis=1)
        weight *= smooth01((distance-1.)/shield.get('fade', .4))
    return target, weight


def fit_chart(instances, config, destination):
    """Cache the native cheek front in an eye-relative coordinate chart."""
    import parts
    from scipy.ndimage import gaussian_filter
    destination = Path(destination)
    if destination.is_file():
        data = np.load(destination)
        return {key: data[key] for key in ('origin', 'step', 'depth')}
    step = .001
    qs, zs, fs = np.arange(-.075, .0751, step), np.arange(-.10, .0251, step), np.arange(-.065, .0851, step)
    chart = np.empty((len(qs), len(zs)))
    ff, zz = np.meshgrid(fs, zs, indexing='ij')
    for i, q in enumerate(qs):
        points = (np.asarray(config['center'])+q*np.asarray(config['axis'])
                  +ff.ravel()[:, None]*np.asarray(config['forward']))
        points[:, 2] += zz.ravel()
        values = parts.union_at(instances, points).reshape(ff.shape)
        for j in range(len(zs)):
            indices = np.flatnonzero((values[:-1, j] <= 0.) & (values[1:, j] > 0.))
            if len(indices):
                k = indices[-1]
                chart[i, j] = fs[k]+step*(-values[k, j])/(values[k+1, j]-values[k, j])
            else:
                chart[i, j] = fs[0] if np.all(values[:, j] > 0.) else fs[-1]
        if i % 40 == 0:
            print('Cheek chart slice', i, '/', len(qs), flush=True)
    chart = gaussian_filter(chart, 1.)
    payload = dict(origin=np.array([qs[0], zs[0]]), step=np.array(step), depth=chart)
    np.savez_compressed(destination, **payload)
    return payload


def validate_bounds(config, chart=None):
    """Refuse a sampled patch whose influence reaches any sampling-box face."""
    low, high = np.asarray(config['bounds'], float)
    axes = [np.linspace(a, b, 25) for a, b in zip(low, high)]
    for axis in range(3):
        for edge in (low[axis], high[axis]):
            face = [a if k != axis else np.array([edge]) for k, a in enumerate(axes)]
            points = np.stack(np.meshgrid(*face, indexing='ij'), axis=-1).reshape(-1, 3)
            if config.get('mode') == 'orbital':
                _, weight = orbital_target(points, np.zeros(len(points)), config)
            else:
                _, weight = cheek_target(points, config, chart)
            if np.any(weight > 1e-8):
                raise ValueError('Under-eye influence reaches sampling-box face '+str(axis))


def prepare(spec, config, prefix):
    """Bake one final patch from the native field, with an explicit recipe."""
    import parts
    prefix = Path(prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    insts = parts.instances(spec)
    source_digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    orbital = config.get('mode') == 'orbital'
    chart = None if orbital else fit_chart(insts, config, prefix.parent/('chart-'+source_digest[:16]+'.npz'))
    validate_bounds(config, chart)
    if config.get('warp'):
        print('Cheek inverse-warp derivative bound', validate_warp(config), flush=True)
    voxel = config.get('voxel', .0005)
    low, high = np.asarray(config['bounds'], float)
    shape = np.rint((high-low)/voxel).astype(int)+1
    y, z = np.meshgrid(low[1]+np.arange(shape[1])*voxel,
                       low[2]+np.arange(shape[2])*voxel, indexing='ij')
    lattice_key = hashlib.sha256(json.dumps([config['bounds'], voxel]).encode()).hexdigest()[:12]
    native_path = prefix.parent/('native-'+source_digest[:16]+'-'+lattice_key+'.npz')
    cached = np.load(native_path)['values'] if native_path.is_file() else None
    native_values = np.empty(tuple(shape), np.float32) if cached is None else cached
    if orbital and cached is None:
        # Extend a compatible earlier source lattice instead of resampling it.
        for previous in prefix.parent.glob('native-'+source_digest[:16]+'-*.npz'):
            old = np.load(previous)
            if 'origin' not in old:
                continue
            old_shape = old['values'].shape
            if (float(old['voxel']) == voxel and np.array_equal(old['origin'], low)
                    and old_shape[:2] == tuple(shape[:2]) and old_shape[2] < shape[2]):
                native_values[:, :, :old_shape[2]] = old['values']
                start = old_shape[2]
                yy, zz = np.meshgrid(low[1]+np.arange(shape[1])*voxel,
                                     low[2]+np.arange(start, shape[2])*voxel, indexing='ij')
                for i in range(shape[0]):
                    points = np.column_stack([np.full(yy.size, low[0]+i*voxel), yy.ravel(), zz.ravel()])
                    native_values[i, :, start:] = parts.union_at(insts, points).reshape(yy.shape)
                np.savez_compressed(native_path, origin=low, voxel=voxel, values=native_values)
                cached = native_values
                break
    metric = None
    fair_metric = None
    if orbital:
        if cached is None:
            for i in range(shape[0]):
                points = np.column_stack([np.full(y.size, low[0]+i*voxel), y.ravel(), z.ravel()])
                native_values[i] = parts.union_at(insts, points).reshape(y.shape)
            np.savez_compressed(native_path, origin=low, voxel=voxel, values=native_values)
            cached = native_values
        from recon.eye_socket import redistance
        metric_path = native_path.with_name(native_path.stem+'-metric.npz')
        metric = np.load(metric_path)['values'] if metric_path.is_file() else redistance(low, voxel, cached)
        if not metric_path.is_file():
            np.savez_compressed(metric_path, values=metric)
        if config.get('nativeFair'):
            from scipy.ndimage import gaussian_filter
            sigma = config['nativeFair']['sigma']
            fair_path = native_path.with_name(native_path.stem+'-fair-'+str(sigma)+'.npz')
            fair_metric = (np.load(fair_path)['values'] if fair_path.is_file()
                           else gaussian_filter(metric, sigma/voxel))
            if not fair_path.is_file():
                np.savez_compressed(fair_path, values=fair_metric)
    values = np.empty(tuple(shape), np.float32)
    coverage = np.empty(tuple(shape), np.float32)
    influence = (np.empty(tuple(shape), np.float32)
                 if config.get('finalFair') or config.get('preserveFrontVisibility') else None)
    for i in range(shape[0]):
        points = np.column_stack([np.full(y.size, low[0]+i*voxel), y.ravel(), z.ravel()])
        if orbital:
            native_metric = metric[i].ravel()
            queries = points
            if config.get('warp'):
                from recon.grid_warp import trilinear
                queries = cheek_pullback(points, config)
                native_metric = trilinear(low, voxel, metric, queries, parts.BIG)
            if fair_metric is not None:
                from recon.grid_warp import trilinear, region_weight
                folded = queries.copy()
                folded[:, 0] = abs(folded[:, 0])
                fair_weight = region_weight(config['nativeFair']['region'], folded)
                softened = trilinear(low, voxel, fair_metric, queries, parts.BIG)
                native_metric = native_metric+(softened-native_metric)*fair_weight
            target, weight = orbital_target(points, native_metric, config)
        else:
            target, weight = cheek_target(points, config, chart)
        native = parts.union_at(insts, points) if cached is None else cached[i].ravel()
        if cached is None:
            native_values[i] = native.reshape(y.shape)
        values[i] = (native+(target-native)*weight).reshape(y.shape)
        coverage[i] = (weight > 0.).reshape(y.shape)
        if influence is not None:
            influence[i] = weight.reshape(y.shape)
        if i % 80 == 0:
            print('Under-eye patch slice', i, '/', shape[0], flush=True)
    path = Path(str(prefix)+'-patch.npz')
    if config.get('finalFair'):
        from scipy.ndimage import gaussian_filter
        from recon.eye_socket import redistance
        from recon.grid_warp import region_weight
        final = config['finalFair']
        result_metric = redistance(low, voxel, values)
        softened = gaussian_filter(result_metric, final['sigma']/voxel)
        for i in range(shape[0]):
            points = np.column_stack([np.full(y.size, low[0]+i*voxel), y.ravel(), z.ravel()])
            points[:, 0] = abs(points[:, 0])
            weight = region_weight(final['region'], points)*influence[i].ravel()
            clearance = config['cavityRadius']-np.linalg.norm(points-np.asarray(config['center']), axis=1)
            target = smax(softened[i].ravel(), clearance, final.get('clearanceBlend', 0.))
            corrected = result_metric[i].ravel()+(target-result_metric[i].ravel())*weight
            values[i] = np.where(weight > 0., corrected, values[i].ravel()).reshape(y.shape)
        print('Faired the final union after every support operation', flush=True)
    if config.get('preserveFrontVisibility'):
        from recon.eye_socket import redistance
        candidate_metric = redistance(low, voxel, values)
        for i in range(shape[0]):
            points = np.column_stack([np.full(y.size, low[0]+i*voxel), y.ravel(), z.ravel()])
            visibility = front_visibility(points, config)
            corrected = preserve_front_air(metric[i].ravel(), candidate_metric[i].ravel(), visibility)
            active = influence[i].ravel() > 0.
            values[i] = np.where(active, corrected, values[i].ravel()).reshape(y.shape)
        print('Preserved front iris air while allowing obsolete skin removal', flush=True)
    if config.get('removeIslandsCells'):
        from recon.eye_socket import remove_sampled_islands
        values, removed = remove_sampled_islands(values, coverage, step=1,
                                                 max_cells=config['removeIslandsCells'])
        print('Removed fully covered detached field components', removed, flush=True)
    if config.get('preflightComponents'):
        from scipy.ndimage import label
        labels, _ = label(values < 0.)
        sizes = np.bincount(labels.ravel())
        if len(sizes) <= 1:
            raise ValueError('The orbital preflight field contains no skin')
        connected = set(np.unique(np.concatenate([labels[0].ravel(), labels[-1].ravel(),
                      labels[:, 0].ravel(), labels[:, -1].ravel(),
                      labels[:, :, 0].ravel(), labels[:, :, -1].ravel()])))
        connected.add(int(sizes[1:].argmax()+1))
        islands = [{'cells': int(sizes[k]), 'centroid':
                    (low+np.argwhere(labels == k).mean(0)*voxel).tolist()}
                   for k in range(1, len(sizes)) if sizes[k] and k not in connected]
        Path(str(prefix)+'-components.json').write_text(json.dumps(islands, indent=2)+'\n')
        print('Interior component preflight', islands, flush=True)
        if islands:
            raise ValueError('Detached interior field components remain before meshing')
    if cached is None:
        np.savez_compressed(native_path, origin=low, voxel=voxel, values=native_values)
    np.savez_compressed(path, origin=low, voxel=voxel, values=values,
                        coverage=coverage, recipe=json.dumps(config), sourceSha256=source_digest)
    return {'part': 'head', 'kind': 'grid', 'op': 'replace-after', 'blend': 0.,
            'role': 'undereye', 'params': {'file': path.as_posix(),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'clip': {'center': ((low+high)*.5).tolist(), 'radii': (high-low).tolist(), 'blend': 0.}}}
