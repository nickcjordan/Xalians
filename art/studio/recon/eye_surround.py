"""Ball-relative orbital skin replacement and separate spherical sliding lids."""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import label, gaussian_filter
from scipy.special import expit

from parts.common import smin, smax
from recon.grid_warp import smooth01


def fill_enclosed_air(values, coverage, max_cells=64):
    """Fill tiny enclosed air remnants without changing exterior air or held skin."""
    components, count = label(values >= 0.)
    sizes = np.bincount(components.ravel())
    boundary = np.unique(np.concatenate([components[0].ravel(), components[-1].ravel(),
                         components[:, 0].ravel(), components[:, -1].ravel(),
                         components[:, :, 0].ravel(), components[:, :, -1].ravel()]))
    result = values.copy(); filled = []; remaining = []
    for k in range(1, count+1):
        if k in boundary:
            continue
        active = components == k
        indices = np.argwhere(active)
        row = dict(cells=int(sizes[k]), indexCenter=indices.mean(0).tolist())
        if sizes[k] <= max_cells and np.all(coverage[active] > 0.):
            result[active] = -np.maximum(abs(result[active]), .0002)
            filled.append(row)
        else:
            remaining.append(row)
    return result, filled, remaining


def local_surround_coverage(points, config):
    """Retain native skin outside the contact band and the lower cheek repair."""
    from recon.grid_warp import region_weight
    p = np.asarray(points).copy()
    p[..., 0] = abs(p[..., 0])
    radius = np.linalg.norm(p-np.asarray(config['eyeCenter']), axis=-1)
    low, high = config['contactRadii']
    if not 0. < low < high:
        raise ValueError('Contact radii must be positive and increasing')
    contact = 1.-smooth01((radius-low)/(high-low))
    lower = region_weight(config['lowerRegion'], p.reshape(-1, 3)).reshape(radius.shape)
    return np.maximum(contact, lower)


def aperture_support(points, config):
    """Thin ball-relative support outside the same aperture as the moving lids."""
    p = np.asarray(points).copy()
    p[..., 0] = abs(p[..., 0])
    relative = p-np.asarray(config['eyeCenter'])
    radius = np.linalg.norm(relative, axis=-1)
    h, f = frame(config)
    forward = relative@f
    q = (relative@h)/np.maximum(radius, 1e-12)
    latitude = np.arctan2(relative[..., 2], forward)
    outside = np.maximum(latitude-opening_latitude(q, config),
                         -latitude-opening_latitude(q, config, False))
    outside *= np.maximum(np.hypot(forward, relative[..., 2]), .002)
    shell = smax(radius-config['skinRadius'], config['skinInnerRadius']-radius, .0002)
    return smax(shell, -outside, config['edgeBlend'])


def rim_contact(points, loft, config):
    """Coverage measured from the actual rim, ending before retained anatomy."""
    p=np.asarray(points).copy();p[...,0]=abs(p[...,0])
    distance=loft['rimTree'].query(p.reshape(-1,3),workers=-1)[0].reshape(p.shape[:-1])
    weight=1.-smooth01((distance-config['inner'])/(config['outer']-config['inner']))
    if config.get('additionalRegion'):
        from recon.grid_warp import region_weight
        extra=region_weight(config['additionalRegion'],p.reshape(-1,3)).reshape(weight.shape)
        weight=1.-(1.-weight)*(1.-extra)
    return weight


def clip_displacement(delta, maximum, ramp=.0005):
    """Keep permitted corrections exact, with a smooth bounded saturation."""
    maximum=np.asarray(maximum)
    if np.any(maximum<=0.):raise ValueError('Displacement limits must be positive')
    width=np.minimum(ramp,maximum*.49)
    value=np.abs(delta);low=maximum-width;high=maximum+width
    shoulder=maximum-(high-value)**2/(4*width)
    return np.sign(delta)*np.where(value<=low,value,np.where(value>=high,maximum,shoulder))


def frame(config):
    yaw = np.radians(config['yawDegrees'])
    return np.array([np.cos(yaw), np.sin(yaw), 0.]), np.array([np.sin(yaw), -np.cos(yaw), 0.])


def opening_latitude(q, config, upper=True):
    """Raise the lateral arc while the medial front remains softly hooded."""
    if config.get('ellipseWindow'):
        window=config['ellipseWindow'];end=window['lateralEnd'];half=(end+1.)*.5
        height=window['upperFraction' if upper else 'lowerFraction']
        if not -1. < end < 1. or not 0. < height <= np.sqrt(half):
            raise ValueError('The rounded window must fit on the front hemisphere')
        sine=height/half*np.sqrt(np.maximum(end-np.asarray(q),0.)/np.maximum(1.-np.asarray(q),1e-12))
        return np.arcsin(np.clip(sine,0.,1.))
    table = config.get('upperProfile' if upper else 'lowerProfile')
    if table:
        from scipy.interpolate import PchipInterpolator
        table = np.asarray(table, float)
        degrees = PchipInterpolator(table[:, 0], table[:, 1])(np.clip(q, table[0, 0], table[-1, 0]))
    else:
        degrees = config['medialDegrees']+(config['lateralDegrees']-config['medialDegrees'])*expit(
            (np.asarray(q)-config['profileMid'])/config['profileWidth'])
    if config.get('lateralRound'):
        low, high = config['lateralRound']
        if not -1. <= low < high <= 1.:
            raise ValueError('Lateral rounding needs increasing direction limits')
        degrees *= np.sqrt(np.clip((high-np.asarray(q))/(high-low), 0., 1.))
    return np.radians(degrees)


def target_field(points, native, config, underlying=None):
    """Replace the old flange with globe support joined to a descending cheek."""
    from parts.mass import sdf
    p = np.asarray(points).copy()
    p[:, 0] = abs(p[:, 0])
    center = np.array(config['eyeCenter'])
    relative = p-center
    radius = np.linalg.norm(relative, axis=1)
    h, f = frame(config)
    horizontal, forward = relative@h, relative@f
    q = horizontal/np.maximum(radius, 1e-12)
    beta = opening_latitude(q, config)
    lower = opening_latitude(q, config, False)
    latitude = np.arctan2(relative[:, 2], forward)
    opening = np.maximum(latitude-beta, -latitude-lower)*np.maximum(np.hypot(forward, relative[:, 2]), .002)
    if config.get('construction') == 'loft':
        from recon.orbital_loft import sample_loft
        target = sample_loft(underlying, points, native, config)
    elif config.get('construction') == 'angular':
        if underlying is None:
            raise ValueError('Angular surround needs the closed original head field')
        band = 1.-smooth01(np.maximum(opening, 0.)/config['angularBlend'])
        exterior = underlying+(radius-config['skinRadius']-underlying)*band
    else:
        parent = smax(native, forward-config['parentPlane'], config['parentBlend'])
        exterior = smin(parent, radius-config['skinRadius'], config['surroundBlend'])
        exterior = smin(exterior, sdf(config['cheek'], p), config['cheekBlend'])
    if config.get('construction') != 'loft':
        # The cavity clears the complete radial envelope of both moving lids.
        target = smax(exterior, config['skinInnerRadius']-radius, .0003)
        target = smax(target, -opening, config['edgeBlend'])
    weight = smooth01((config['influence'][1]-radius)/np.ptp(config['influence']))
    if config.get('midlineHold'):
        weight *= smooth01((p[:, 0]-config['midlineHold'][0])/np.ptp(config['midlineHold']))
    weight *= smooth01((p[:, 2]-config['height'][0])/config['lowerFade'])
    weight *= smooth01((config['height'][1]-p[:, 2])/config['upperFade'])
    weight *= smooth01((p[:, 1]-config['frontHold'])/config['frontFade'])
    if config.get('browHold'):
        hold = config['browHold']
        shield = smooth01((p[:, 2]-hold['height'])/hold['heightFade'])
        shield *= smooth01((hold['behind']-p[:, 1])/hold['depthFade'])
        contact = (rim_contact(points, underlying, config['contactOverride'])
                   if config.get('contactOverride') else 0.)
        weight *= 1.-shield*(1.-contact)
    if config.get('bridgeHold'):
        hold = config['bridgeHold']
        shield = smooth01((p[:, 2]-hold['height'])/hold['heightFade'])
        shield *= 1.-smooth01((p[:, 0]-hold['width'])/hold['widthFade'])
        weight *= 1.-shield
    if config.get('construction') == 'loft':
        uv_radius = np.hypot(horizontal, relative[:, 2])
        angle = np.arctan2(relative[:, 2], horizontal)
        outer = np.interp(angle, underlying['outerAngles'], underlying['outerRadii'], period=2*np.pi)
        weight *= smooth01((outer-uv_radius)/config.get('loftOuterFade', .012))
    return target, weight


def make_lids(config):
    """Each cap slides on the globe with a smooth, direction-dependent angle."""
    center = np.asarray(config['eyeCenter'])
    h, f = frame(config)
    qs = np.linspace(-1., 1., 257)
    rows, rigs = [], []
    for upper in (True, False):
        beta = opening_latitude(qs, config, upper)
        kind = 'upper' if upper else 'lower'
        tube = config['lidRim'][0 if upper else 1]
        radius = config['eyeRadius']+config['lidClearance']+tube
        controls = []
        for u in np.linspace(-np.pi/2, np.pi/2, 97):
            q = np.sin(u)
            b = float(opening_latitude(q, config, upper))*(1. if upper else -1.)
            direction = q*h+np.cos(u)*(np.cos(b)*f+np.sin(b)*np.array([0., 0., 1.]))
            controls.append({'p': (center+radius*direction).tolist(), 'r': tube})
        sign = 1. if upper else -1.
        profile = np.column_stack([qs, sign*beta])
        params = dict(center=center.tolist(), radius=config['eyeRadius'], clearance=config['lidClearance'],
                      thickness=config['lidThickness'][0 if upper else 1], upper=upper,
                      lengthRadians=2.8 if upper else 2.5, profile=profile.tolist(),
                      profileCoordinates='direction', rim=controls,
                      axis=h.tolist(), forward=f.tolist(), up=[0., 0., 1.])
        if config.get('rootThickness'):
            inner = config['eyeRadius']+config['lidClearance']
            outer = inner+params['thickness']
            root = inner+config['rootThickness'][0 if upper else 1]
            low, high = config.get('rootTransition', [0., .15])
            if not 0. <= low < high <= params['lengthRadians']:
                raise ValueError('Root transition must lie inside the lid cap')
            offsets = np.linspace(0., params['lengthRadians'], 97)
            radii = outer+(root-outer)*smooth01((offsets-low)/(high-low))
            params['outerProfile'] = dict(q=[-1., 1.], offset=offsets.tolist(),
                                          radii=[radii.tolist()]*2)
            params['outerRadiusLimit'] = config.get('lidOuterRadiusLimit', config['skinInnerRadius']-.00005)
        rows.append(dict(part='lids', kind='eyelid', params=params, blend=0., mirror='x', separate=True,
                         name=f'lid-{kind}-left', mirrorName=f'lid-{kind}-right', material='clay', pivot=center.tolist()))
        gap = config['closingGapDegrees']*.5
        angles = sign*np.degrees(beta)-config['seamDegrees']-sign*gap
        for side, reflection in [('left', 1.), ('right', -1.)]:
            pivot = center.copy(); pivot[0] *= reflection
            axis = h.copy(); axis[1] *= reflection
            profile = np.column_stack([qs, angles])
            if reflection < 0.:
                # A rotation axis is an axial vector, so reflection reverses q.
                profile = np.column_stack([-qs[::-1], angles[::-1]])
            rigs.append(dict(object=f'lid-{kind}-{side}', pivot=pivot.tolist(), axis=axis.tolist(),
                             closedDegrees=float(np.interp(0., qs, angles)),
                             closedProfile=profile.tolist()))
    return dict(parts=rows, geometry=dict(eyeCenter=center.tolist(), eyeRadius=config['eyeRadius'],
                clearance=config['lidClearance'], rig=dict(mode='spherical-profile', lids=rigs,
                definition='Separate caps slide about one axis with angle varying smoothly by axial direction; all vertex radii stay fixed.')))


def prepare(spec, config, prefix):
    """Bake a bounded final replacement and preflight its solid components."""
    import parts
    prefix = Path(prefix)
    voxel = config['voxel']
    origin, high = np.asarray(config['bounds'])
    shape = np.rint((high-origin)/voxel).astype(int)+1
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    key = hashlib.sha256(json.dumps(dict(spec=spec, bounds=config['bounds'], voxel=voxel), sort_keys=True).encode()).hexdigest()[:16]
    cache = prefix.parent/f'native-{key}.npz'
    if cache.exists():
        native = np.load(cache)['values']
    else:
        native = np.empty(tuple(shape), np.float32)
        insts = parts.instances(spec)
        yy, zz = np.meshgrid(axes[1], axes[2], indexing='ij')
        for i, x in enumerate(axes[0]):
            points = np.c_[np.full(yy.size, x), yy.ravel(), zz.ravel()]
            native[i] = parts.union_at(insts, points).reshape(yy.shape)
            if i % 32 == 0:
                print('Native eye slice', i, '/', len(axes[0]), flush=True)
        np.savez_compressed(cache, values=native)
    working = None
    if config.get('workingSelection'):
        working = json.loads(Path(config['workingSelection']).read_text())
    underlying = None
    metric_native = None
    if config.get('displacementLimit'):
        metric_path = prefix.parent/f'metric-{key}.npz'
        if metric_path.exists():
            metric_native = np.load(metric_path)['values']
        else:
            from recon.eye_socket import redistance
            metric_native = redistance(origin, voxel, native)
            np.savez_compressed(metric_path, values=metric_native)
    loft = None
    if config.get('construction') == 'loft':
        from recon.orbital_loft import build_loft, voxel_inside
        loft = build_loft(spec, config)
        voxel_inside(loft, origin, shape, voxel)
        if config.get('loftDistanceFile'):
            distance_path=Path(config['loftDistanceFile'])
            if hashlib.sha256(distance_path.read_bytes()).hexdigest()!=config['loftDistanceSha256']:
                raise ValueError('The triangle distance archive changed')
            distances=np.load(distance_path)
            geometry_hash=hashlib.sha256(loft['vertices'].tobytes()+loft['faces'].tobytes()).hexdigest()
            if str(distances['geometrySha256'])!=geometry_hash or distances['values'].shape!=tuple(shape):
                raise ValueError('Triangle distances do not match the current loft')
            if not np.array_equal(distances['origin'],origin) or float(distances['voxel'])!=voxel:
                raise ValueError('Triangle distance lattice changed')
            loft['distanceGrid']=distances['values']
        np.savez_compressed(prefix.parent/(prefix.name+'-loft.npz'),
                            distancePoints=loft['points'], frontPoints=loft['normalPoints'], frontNormals=loft['normals'],
                            vertices=loft['vertices'], faces=loft['faces'],
                            inner=loft['inner'], outer=loft['outer'], widths=loft['widths'])
    if config.get('construction') == 'angular':
        closed_path = prefix.parent/f'closed-{key}.npz'
        if closed_path.exists():
            underlying = np.load(closed_path)['values']
        else:
            retained = []
            for part in spec['parts']:
                if not part.get('separate') and part['part'] in ('eyes', 'lids'):
                    continue
                if (part['part'] == 'head' and part.get('op') in ('carve', 'carve-after')
                        and part['params'].get('center') == config['eyeCenter']):
                    continue
                retained.append(part)
            insts = parts.instances(dict(parts=retained))
            underlying = np.empty_like(native)
            yy, zz = np.meshgrid(axes[1], axes[2], indexing='ij')
            for i, x in enumerate(axes[0]):
                points = np.c_[np.full(yy.size, x), yy.ravel(), zz.ravel()]
                underlying[i] = parts.union_at(insts, points).reshape(yy.shape)
                if i % 32 == 0:
                    print('Closed head slice', i, '/', len(axes[0]), flush=True)
            from recon.eye_socket import redistance
            underlying = redistance(origin, voxel, underlying)
            np.savez_compressed(closed_path, values=underlying)
    corrected = np.empty_like(native)
    coverage = np.empty_like(native)
    yy, zz = np.meshgrid(axes[1], axes[2], indexing='ij')
    for i, x in enumerate(axes[0] if working is None else []):
        points = np.c_[np.full(yy.size, x), yy.ravel(), zz.ravel()]
        source = metric_native[i].ravel() if metric_native is not None else native[i].ravel()
        target, weight = target_field(points, source, config,
                                      loft if loft is not None else
                                      underlying[i].ravel() if underlying is not None else None)
        for axis in range(3):
            weight *= smooth01((points[:, axis]-origin[axis])/(4*voxel))
            weight *= smooth01((high[axis]-points[:, axis])/(4*voxel))
        delta = target-source
        if config.get('displacementLimit'):
            limit = config['displacementLimit']
            folded = points.copy(); folded[:, 0] = abs(folded[:, 0])
            rho = np.linalg.norm((folded-np.asarray(limit['center']))/np.asarray(limit['radii']), axis=1)
            region = 1.-smooth01((rho-limit['inner'])/(1.-limit['inner']))
            base = np.where(delta < 0., limit.get('fillBase', limit['base']), limit['base'])
            maximum = base+(limit['full']-base)*region
            if config.get('contactOverride'):
                contact = rim_contact(points, loft, config['contactOverride'])
                maximum = np.maximum(maximum, config['contactOverride']['maximum']*contact)
            ratio = np.divide(delta, maximum, out=np.zeros_like(delta), where=maximum > 0.)
            limited = maximum*np.tanh(ratio)
            if config.get('contactOverride', {}).get('exactWithinLimit'):
                exact=clip_displacement(delta,maximum)
                limited+=(exact-limited)*contact
            delta = limited
        corrected[i] = (source+delta*weight).reshape(yy.shape)
        coverage[i] = (weight > 0).reshape(yy.shape)
    cup_active = None
    if working is not None:
        from recon.grid_warp import region_weight
        from recon.eye_socket import redistance
        frozen = working['replaceAfter'][0]['params']
        frozen_path = Path(frozen['file'])
        if hashlib.sha256(frozen_path.read_bytes()).hexdigest() != frozen['sha256']:
            raise ValueError('The kept surround source changed')
        saved = np.load(frozen_path)
        current = saved['values'].copy()
        coverage = saved['coverage'].copy()
        cup_active = np.zeros_like(coverage)
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
        folded = points.copy(); folded[..., 0] = abs(folded[..., 0])
        for fair in config.get('localFair', config.get('cupFair', [])):
            metric = redistance(origin, voxel, current)
            target = gaussian_filter(metric, fair['sigma']/voxel)
            weight = region_weight(fair['region'], folded.reshape(-1, 3)).reshape(tuple(shape))
            guard = fair.get('heightGuard', [.395, .008])
            weight *= smooth01((points[..., 2]-guard[0])/guard[1])
            relative = folded-np.asarray(config['eyeCenter'])
            radius = np.linalg.norm(relative, axis=-1)
            if fair.get('contactHold'):
                low, fade = fair['contactHold']
                weight *= smooth01((radius-low)/fade)
            if fair.get('supportBlend'):
                support = aperture_support(points, config)
                target = smin(target, support, fair['supportBlend'])
            clearance = fair.get('clearanceRadius', config['skinInnerRadius'])
            target = smax(target, clearance-radius, fair.get('clearanceBlend', .0015))
            # Preserve the approved frontal pupil rays while filling the cup.
            pupil_distance = np.sqrt(((folded[..., 0]-.055)/.022)**2+
                                     ((points[..., 2]-.436)/.022)**2)
            fade = fair.get('pupilFade', 0.)
            pupil = (1.-smooth01((pupil_distance-1.)/fade) if fade > 0.
                     else (pupil_distance < 1.).astype(float))
            delta = target-metric
            if fair.get('fillHold'):
                low, fade = fair['fillHold']
                delta = np.maximum(delta, 0.)+np.minimum(delta, 0.)*smooth01((radius-low)/fade)
            target = metric+np.maximum(delta, 0.)+np.minimum(delta, 0.)*(1.-pupil)
            # Blend signed distances on one scale. Adding a metric delta to a
            # raw CSG field leaves a different surface and can make ripples.
            current = np.where(weight > 0., metric+(target-metric)*weight, current)
            cup_active = np.maximum(cup_active, weight)
            coverage = np.maximum(coverage, (weight > 0.).astype(np.float32))
        corrected = current.astype(np.float32)
    if config.get('baseSkinSelection'):
        from recon.eye_socket import redistance
        base = json.loads(Path(config['baseSkinSelection']).read_text())['replaceAfter'][0]['params']
        base_path=Path(base['file'])
        if hashlib.sha256(base_path.read_bytes()).hexdigest()!=base['sha256']:
            raise ValueError('The retained skin source changed')
        saved=np.load(base_path);current=saved['values']
        points=np.stack(np.meshgrid(*axes,indexing='ij'),axis=-1)
        contact=rim_contact(points,loft,config['contactOverride'])*coverage
        source_metric=redistance(origin,voxel,current)
        target_metric=redistance(origin,voxel,corrected)
        corrected=np.where(contact>0.,source_metric+(target_metric-source_metric)*contact,current).astype(np.float32)
        coverage=np.maximum(saved['coverage'],(contact>0.).astype(np.float32))
        cup_active=contact
    if config.get('nativeRestore'):
        from recon.eye_socket import redistance
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
        keep = local_surround_coverage(points, dict(
            eyeCenter=config['eyeCenter'], **config['nativeRestore']))
        source_metric = redistance(origin, voxel, native)
        target_metric = redistance(origin, voxel, corrected)
        corrected = np.where(keep > 0., source_metric+(target_metric-source_metric)*keep,
                             native).astype(np.float32)
        coverage *= (keep > 0.)
    if config.get('fieldSmooth'):
        softened = gaussian_filter(corrected, config['fieldSmooth'])
        smooth_weight = contact if config.get('baseSkinSelection') else (coverage > 0.)
        corrected = (corrected+(softened-corrected)*smooth_weight).astype(np.float32)
    if config.get('midlineSmooth'):
        softened = gaussian_filter(corrected, config['midlineSmooth'])
        x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
        guard = smooth01((.012-abs(x))/.006)*smooth01((.436-z)/.006)
        guard = guard*smooth01((z-.394)/.006)*smooth01((y+.270)/.010)
        corrected += (softened-corrected)*guard*(coverage > 0.)
    # Both solid islands and sealed air bubbles produce extra mesh components.
    corrected, filled_air, enclosed_air = fill_enclosed_air(corrected, coverage)
    # Check the final zero set, including the feather into retained skin.
    labels, count = label(corrected < 0.)
    sizes = np.bincount(labels.ravel()); sizes[0] = 0
    report = dict(components=count, solidCells=sorted(sizes[sizes > 0].tolist(), reverse=True), removed=[],
                  filledAirPockets=filled_air, remainingEnclosedAir=enclosed_air,
                  islands=[dict(cells=int(sizes[k]), center=(origin+np.argwhere(labels == k).mean(0)*voxel).tolist())
                           for k in range(1, count+1) if k != int(sizes.argmax())])
    main = int(sizes.argmax())
    for component in range(1, count+1):
        if component == main:
            continue
        index = labels == component
        # Only isolated new solids, never retained anatomy, may be removed.
        remnant = cup_active is not None and np.all(cup_active[index] > .1)
        if (sizes[component] <= 64 and np.all(coverage[index] > 0.)
                and (np.all(native[index] >= 0.) or remnant)):
            corrected[index] = np.maximum(abs(corrected[index]), .0002)
            report['removed'].append(dict(cells=int(sizes[component])))
    remaining, count = label(corrected < 0.)
    boundary_ids = np.unique(np.concatenate([remaining[0].ravel(), remaining[-1].ravel(),
                    remaining[:, 0].ravel(), remaining[:, -1].ravel(),
                    remaining[:, :, 0].ravel(), remaining[:, :, -1].ravel()]))
    # Ears and rear skin can enter this local box as disconnected sections.
    # Their connection lies outside the sampled eye neighborhood.
    report['boundaryComponents'] = [int(k) for k in boundary_ids if k != 0]
    report['remainingComponents'] = count
    report['detachedInteriorComponents'] = [k for k in range(1, count+1) if k not in boundary_ids]
    (prefix.parent/(prefix.name+'-preflight.json')).write_text(json.dumps(report, indent=2)+'\n')
    if report['detachedInteriorComponents'] or enclosed_air:
        np.savez_compressed(prefix.parent/(prefix.name+'-diagnostic.npz'), origin=origin, voxel=voxel,
                            values=corrected, coverage=coverage)
        raise ValueError('Orbital field contains detached solids: '+json.dumps(report))
    path = prefix.parent/(prefix.name+'-patch.npz')
    np.savez_compressed(path, origin=origin, voxel=voxel, values=corrected, coverage=coverage,
                        record=json.dumps(config))
    patch = dict(part='lids', kind='grid', op='replace-after', blend=0., role='eye-surround',
                 params=dict(file=path.as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                 clip=dict(center=((origin+high)*.5).tolist(), radii=(high-origin).tolist(), blend=0.)))
    lids = (dict(parts=working['parts'], geometry=working['geometry'])
            if working is not None and not config.get('refitLids') else make_lids(config))
    lids['geometry']['surroundCollision'] = dict(
        replacement=patch['params'],
        baseline=dict(file=cache.as_posix(), sha256=hashlib.sha256(cache.read_bytes()).hexdigest(),
                      origin=origin.tolist(), voxel=voxel))
    return dict(config=config, replaceAfter=[patch], **lids)
