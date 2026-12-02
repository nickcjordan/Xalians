"""Calibrate a front relief against the registered outer edge of a side sheet.

The side outline constrains the projected envelope. At mouth heights it does not
constrain the hidden midline cavity. Preserve that cavity after calibration.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recon.sheet_depth import depth_at, smoothstep


def silhouette_profile(gray, scale, z, threshold=235, interval=(-.32, -.19)):
    """Read the first material pixel per row in an explicitly bounded muzzle region."""
    rows = np.rint(scale['ground']-np.asarray(z)/scale['mPerPx']).astype(int)
    lo = max(0, int(np.floor(scale['col0']+interval[0]/scale['mPerPx'])))
    hi = min(gray.shape[1], int(np.ceil(scale['col0']+interval[1]/scale['mPerPx'])))
    result = np.full(np.shape(z), np.nan)
    for j, row in enumerate(rows):
        if 0 <= row < gray.shape[0]:
            hits = np.flatnonzero(gray[row, lo:hi] < threshold)
            if len(hits):
                result[j] = (lo+hits[0]-scale['col0'])*scale['mPerPx']
    return result


def calibrate_surface(surface, x, z, profile, reference_x=.060, width=.065,
                      smooth_m=.001, envelope=True, gain_limits=(.15, 4)):
    """Fit a smooth height-dependent relief gain about the retained lateral anchors."""
    center = np.argmin(abs(x))
    reference = .5*(surface[np.argmin(abs(x-reference_x))]
                    +surface[np.argmin(abs(x+reference_x))])
    eligible = abs(x) <= .045
    anchor = np.min(surface[eligible], axis=0) if envelope else surface[center]
    valid = np.isfinite(profile) & (abs(anchor-reference) > .001)
    if valid.sum() < 3:
        raise ValueError('profile calibration needs three nondegenerate material rows')
    desired = np.interp(z, z[valid], profile[valid])
    gain = np.interp(z, z[valid], ((desired-reference)/(anchor-reference))[valid])
    gain = gaussian_filter1d(np.clip(gain, *gain_limits), smooth_m/np.median(np.diff(z)))
    lateral = 1-smoothstep((abs(x)-.030)/(width-.030))
    calibrated = surface+(surface-reference[None, :])*(gain[None, :]-1)*lateral[:, None]
    # A bounded smooth residual offset accounts for a degenerate or gain-limited row.
    actual = np.min(calibrated[eligible], axis=0) if envelope else calibrated[center]
    offset = gaussian_filter1d(desired-actual, smooth_m/np.median(np.diff(z)))
    calibrated += lateral[:, None]*offset[None, :]
    return calibrated, gain, offset, reference


def front_crossings(field, axis):
    """Interpolate the first positive-to-negative surface along each front ray."""
    inside = field < 0
    hit = inside.any(axis=1)
    j = inside.argmax(axis=1)
    result = np.full(hit.shape, np.nan)
    for i in range(field.shape[0]):
        cols = np.flatnonzero(hit[i] & (j[i] > 0))
        a = field[i, j[i, cols]-1, cols]
        b = field[i, j[i, cols], cols]
        result[i, cols] = axis[j[i, cols]-1]+(axis[1]-axis[0])*a/(a-b)
    return result


def material_envelope(surface, eligible):
    """Keep missing material rows missing without treating them as a face surface."""
    finite = np.isfinite(surface[eligible])
    result = np.min(np.where(finite, surface[eligible], np.inf), axis=0)
    return np.where(finite.any(axis=0), result, np.nan)


def inverse_depth_shift(y, shift, back_start, back_fade):
    """Invert a monotone depth shift without an unstable fixed-point iteration."""
    if np.any(shift > back_fade/1.5):
        raise ValueError('backward shift would fold the depth fade')
    lo, hi = y-abs(shift), y+abs(shift)
    for _ in range(32):
        mid = (lo+hi)/2
        mapped = mid+shift*(1-smoothstep((mid-back_start)/back_fade))
        lo, hi = np.where(mapped < y, mid, lo), np.where(mapped >= y, mid, hi)
    return (lo+hi)/2


def vertical_displacement(x, y, z, cfg):
    """Move the pad undersides without moving the lower lip, eyes or complete nose."""
    lateral = 1-smoothstep((abs(x)-cfg.get('flatWidth', .025))/(cfg.get('width', .060)-cfg.get('flatWidth', .025)))
    band = smoothstep((z-cfg['zLow'])/cfg['lowFade'])*(1-smoothstep((z-cfg['zHigh'])/cfg['highFade']))
    depth = 1-smoothstep((y-cfg.get('backStart', -.225))/cfg.get('backFade', .040))
    weight = lateral*band*depth
    if cfg.get('protectNose'):
        nose = cfg['protectNose']
        radius = np.sqrt((x/nose['radii'][0])**2+((z-nose['centerZ'])/nose['radii'][1])**2)
        weight *= smoothstep((radius-1)/nose.get('fade', .5))
    return cfg['verticalShiftM']*weight


def ridge_displacement(x, z, cfg):
    """Advance an existing under-lip valley along measured symmetric surface rows."""
    center_z = np.interp(abs(x), cfg['ridgeX'], cfg['ridgeZ'])
    lateral = smoothstep((abs(x)-.006)/.007)*(1-smoothstep((abs(x)-.028)/.008))
    return cfg['ridgeShiftM']*lateral*np.exp(-.5*((z-center_z)/cfg.get('ridgeSigmaZ', .0025))**2)


def assemble_source(cfg):
    """Reproduce the complete source field from its base cache and paired correction grids."""
    add, cut = [np.load(cfg['sourceGrid']+'-'+k+'.npz') for k in ('add', 'cut')]
    origin, voxel = add['origin'], float(add['voxel'])
    shape = list(add['values'].shape)
    if cfg.get('extendZ'):
        shape[2] = max(shape[2], int(round((cfg['extendZ']-origin[2])/voxel))+1)
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    base = np.load(cfg['baseCache'])
    indices = [(axis-base['origin'][k])/float(base['voxel']) for k, axis in enumerate(axes)]
    field = map_coordinates(base['values'], np.array(np.meshgrid(*indices, indexing='ij')),
                            order=1, mode='nearest')
    if shape != list(add['values'].shape):
        import parts
        insts = parts.instances(json.loads(Path(cfg['baseSpec']).read_text()))
        extra = axes[2] > base['origin'][2]+(base['values'].shape[2]-1)*float(base['voxel'])
        extra &= axes[2] < cfg.get('bakeToZ', cfg['extendZ'])
        Y, Z = np.meshgrid(axes[1], axes[2][extra], indexing='ij')
        for i, xx in enumerate(axes[0]):
            if abs(xx) >= cfg.get('width', .045)+2*voxel:
                continue
            pts = np.stack([np.full(Y.size, xx), Y.ravel(), Z.ravel()], axis=1)
            field[i][:, extra] = parts.union_at(insts, pts).reshape(Y.shape)
    coords = np.array(np.meshgrid(*[(a-origin[k])/voxel for k, a in enumerate(axes)], indexing='ij'))
    fields = [map_coordinates(g['values'], coords, order=1, mode='constant', cval=.01) for g in (add, cut)]
    field = np.maximum(np.minimum(field, fields[0]), -fields[1])
    np.savez_compressed(cfg['sourceField'], values=field, origin=origin, voxel=voxel)


def prepare(cfg, out):
    source = {k: np.load(cfg['sourceGrid']+'-'+k+'.npz') for k in ('add', 'cut')}
    # Recompute the inexpensive cache so a stale field never silently changes the calibration.
    assemble_source(cfg)
    cache = np.load(cfg['sourceField'])
    old = cache['values']
    origin, voxel = cache['origin'], float(cache['voxel'])
    axes = [origin[k]+np.arange(old.shape[k])*voxel for k in range(3)]
    grid_coords = np.array(np.meshgrid(*[(a-source['add']['origin'][k])/float(source['add']['voxel'])
                                       for k, a in enumerate(axes)], indexing='ij'))
    source_values = {tag: map_coordinates(g['values'], grid_coords, order=1, mode='constant', cval=.01)
                     for tag, g in source.items()}
    x, z = axes[0], axes[2]
    X, Z = np.meshgrid(x, z, indexing='ij')
    scales = json.loads(Path(cfg['scale']).read_text())
    fit = json.loads(Path(cfg['frontFit']).read_text())
    dep = gaussian_filter(np.load(cfg['frontDepth']), cfg.get('blurPx', 1))
    d = .5*(depth_at(dep, scales['front'], X, Z)+depth_at(dep, scales['front'], -X, Z))
    front = fit['a']*d+fit['b']+fit.get('heightBias', 0)*Z
    gray = np.asarray(Image.open(scales['side']['sheet']).convert('L'), float)
    side_z = np.interp(z, cfg.get('sideZModel', [z[0], z[-1]]),
                       cfg.get('sideZSheet', [z[0], z[-1]]))
    profile = silhouette_profile(gray, scales['side'], side_z)
    calibrated, gain, offset, reference = calibrate_surface(front, x, z, profile,
        width=cfg.get('width', .065), smooth_m=cfg.get('profileSmoothM', .001),
        envelope=cfg.get('envelope', True))
    if cfg.get('shiftOnly'):
        envelope = material_envelope(front, abs(x) <= .045)
        good = np.isfinite(profile)
        shift = np.interp(z, z[good], (profile-envelope)[good])
        shift = gaussian_filter1d(shift, cfg.get('shiftSmoothM', .006)/voxel)
        lateral = 1-smoothstep((abs(x)-.030)/(cfg.get('width', .065)-.030))
        calibrated = front+shift[None, :]*lateral[:, None]
    band = smoothstep((z-cfg.get('zLow', .312))/cfg.get('lowFade', .012))
    band *= 1-smoothstep((z-cfg.get('zHigh', .405))/cfg.get('highFade', .013))
    calibrated = front+(calibrated-front)*band[None, :]*cfg.get('strength', 1)
    tone = np.asarray(Image.open(scales['front']['sheet']).convert('L'), float)
    tone = .5*(depth_at(tone, scales['front'], X, Z)+depth_at(tone, scales['front'], -X, Z))
    opening = (1-smoothstep((tone-60)/60))*smoothstep((Z-.345)/.010)
    opening *= 1-smoothstep((Z-.380)/.006)
    visible = calibrated.copy()
    calibrated += opening*np.maximum(cfg.get('cavityBack', -.200)-calibrated, 0)
    if cfg.get('verticalShiftM'):
        Y, ZZ = np.meshgrid(axes[1], z, indexing='ij')
        result, changed = old.copy(), np.zeros_like(old, bool)
        for i, xx in enumerate(x):
            reach = abs(cfg['verticalShiftM'])
            lo, hi = ZZ-reach, ZZ+reach
            for _ in range(32):
                mid = (lo+hi)/2
                mapped = mid+vertical_displacement(xx, Y, mid, cfg)
                lo, hi = np.where(mapped < ZZ, mid, lo), np.where(mapped >= ZZ, mid, hi)
            query_z = (lo+hi)/2
            coords = np.array([(Y-origin[1])/voxel, (query_z-origin[2])/voxel])
            result[i] = map_coordinates(old[i], coords, order=1, mode='nearest')
            changed[i] = abs(query_z-ZZ) > 1e-10
        visible = front_crossings(result, axes[1])
    elif cfg.get('warpSource'):
        # Move the existing coherent surface and cavity together, preserving their front shapes.
        source_front = front_crossings(old, axes[1])
        if cfg.get('fitSourceEnvelope'):
            source_envelope = material_envelope(source_front, abs(x) <= .055)
            good = np.isfinite(source_envelope) & np.isfinite(profile)
            shift = np.interp(z, z[good], (profile-source_envelope)[good])
            shift = gaussian_filter1d(shift, cfg.get('warpSmoothM', .002)/voxel)
            lateral = 1-smoothstep((abs(x)-cfg.get('flatWidth', .030))/(cfg.get('width', .065)-cfg.get('flatWidth', .030)))
            delta = shift[None, :]*lateral[:, None]*band[None, :]*cfg.get('strength', 1)
        else:
            delta = visible-front
        if 'constantShiftM' in cfg:
            lateral = 1-smoothstep((abs(x)-cfg.get('flatWidth', .030))/(cfg.get('width', .065)-cfg.get('flatWidth', .030)))
            delta = cfg['constantShiftM']*lateral[:, None]*band[None, :]
        if 'ridgeShiftM' in cfg:
            delta = ridge_displacement(X, Z, cfg)
        if cfg.get('protectEyes', True):
            eye_r = np.sqrt(((abs(X)-.050)/.036)**2+((Z-.441)/.041)**2)
            delta *= smoothstep((eye_r-1)/.15)
        if cfg.get('protectNose'):
            nose = cfg['protectNose']
            radius = np.sqrt((X/nose['radii'][0])**2+((Z-nose['centerZ'])/nose['radii'][1])**2)
            delta *= smoothstep((radius-1)/nose.get('fade', .5))
        visible = source_front+delta*(1-smoothstep((source_front-cfg.get('backStart', -.225))/cfg.get('backFade', .050)))
        Y, ZZ = np.meshgrid(axes[1], z, indexing='ij')
        result = old.copy()
        changed = np.zeros_like(old, bool)
        for i in range(len(x)):
            query_y = inverse_depth_shift(Y, delta[i][None, :], cfg.get('backStart', -.225), cfg.get('backFade', .050))
            coords = np.array([(query_y-origin[1])/voxel, (ZZ-origin[2])/voxel])
            result[i] = map_coordinates(old[i], coords, order=1, mode='nearest')
            changed[i] = abs(query_y-Y) > 1e-10
    else:
        radius = np.sqrt((X/cfg.get('maskWidth', .064))**2+((Z-.374)/cfg.get('maskHeight', .059))**2)
        weight = smoothstep((1-radius)/cfg.get('maskFade', .35))
        weight *= 1-smoothstep((Z-.408)/.010)
        eye_r = np.sqrt(((abs(X)-.050)/.036)**2+((Z-.441)/.041)**2)
        weight *= smoothstep((eye_r-1)/.15)
        if cfg.get('preserveOpening'):
            from recon.two_view_depth import signed_mask
            aperture = (tone < cfg.get('openingThreshold', 110)) & (Z > .341) & (Z < .388)
            outside = signed_mask(aperture, voxel)
            weight *= smoothstep((outside-cfg.get('openingMargin', .002))/cfg.get('openingFade', .004))
        result, changed = old.copy(), np.zeros_like(old, bool)
        Y, ZZ = np.meshgrid(axes[1], z, indexing='ij')
        for i in range(len(x)):
            behind = 1-smoothstep((Y-cfg.get('backStart', -.210))/cfg.get('backFade', .035))
            w = weight[i][None, :]*behind*cfg.get('transferStrength', 1)
            result[i] = old[i]*(1-w)+(calibrated[i][None, :]-Y)*w
            changed[i] = w > 0
    active = (source_values['add'] != source_values['cut']) | changed
    eligible = abs(x) <= .045
    residual = material_envelope(visible, eligible)-profile
    valid = (band > .999) & np.isfinite(residual)
    crossings = front_crossings(result, axes[1])
    projected = material_envelope(crossings, eligible)
    actual_residual = projected-profile
    actual_valid = valid & np.isfinite(actual_residual)
    model = ('source_y + ridgeShiftM * measured_valley_weight(x,z) * depth(y)'
             if 'ridgeShiftM' in cfg else
             'source_z + verticalShiftM * lateral(x) * height(z) * depth(y), with the nose and lower lip protected'
             if cfg.get('verticalShiftM') else
             'source_y + constantShiftM * lateral(x) * height(z) * depth(y), without rescaling the existing relief details'
             if 'constantShiftM' in cfg else
             'source_y + smooth(profile-source_envelope)(z) * lateral(x) * height(z) * depth(y), with protected features'
             if cfg.get('fitSourceEnvelope') else
             'depth1_y + smooth(profile-depth1_envelope)(z) * lateral(x) * height(z)'
             if cfg.get('shiftOnly') else
             'y = reference(z) + gain(z) * (depth1_y-reference(z)) + offset(z), with lateral and height fades')
    record = {'config': cfg, 'model': model,
        'transferMethod': ('inverse z deformation of the retained surface to register pad undersides'
                           if cfg.get('verticalShiftM') else
                           'inverse y deformation of the existing calibrated-depth surface, constrained by its measured envelope'
                           if cfg.get('fitSourceEnvelope') else
                           'additive smooth profile shift with preserved cross-face relief' if cfg.get('shiftOnly')
                           else 'direct calibrated relief replacement'),
        'profileConstraint': 'outer envelope of material, not the hidden midline cavity',
        'profileFitRmseM': float(np.sqrt(np.mean(residual[valid]**2))),
        'profileFitP95M': float(np.percentile(abs(residual[valid]), 95)),
        'gainRange': [float(gain[valid].min()), float(gain[valid].max())],
        'gainApplied': not (cfg.get('warpSource') or cfg.get('shiftOnly') or cfg.get('verticalShiftM')),
        'actualFieldEnvelopeRmseM': float(np.sqrt(np.mean(actual_residual[actual_valid]**2))),
        'sourceSha256': {k: hashlib.sha256(Path(cfg[k]).read_bytes()).hexdigest()
                         for k in ('sourceField', 'frontFit', 'frontDepth', 'scale')}}
    for tag, sign in [('add', 1), ('cut', -1)]:
        values = np.where(active, np.clip(sign*result, -.01, .01), .01)
        if cfg.get('holdReference'):
            reference_grid = np.load(cfg['holdReference']+'-'+tag+'.npz')
            ref_coords = np.array(np.meshgrid(*[(a-reference_grid['origin'][k])/float(reference_grid['voxel'])
                                                for k, a in enumerate(axes)], indexing='ij'))
            reference_values = map_coordinates(reference_grid['values'], ref_coords, order=1, mode='constant', cval=.01)
            hold = 1-smoothstep((z-cfg.get('holdStartZ', .413))/cfg.get('holdFade', .005))
            values = reference_values+(values-reference_values)*hold[None, None, :]
        np.savez_compressed(str(out)+'-'+tag+'.npz', origin=origin, voxel=voxel,
                            values=values.astype(np.float32), record=json.dumps(record))
    diagnostic = Path(cfg['diagnostic'])
    applied_shift = delta if cfg.get('warpSource') else visible-front
    np.savez_compressed(diagnostic.with_suffix('.npz'), x=x, z=z, front=front,
        calibrated=visible, side=profile, side_z=side_z, gain=gain, offset=offset,
        reference=reference, band=band, crossings=crossings, applied_shift=applied_shift)
    diagnostic.with_suffix('.json').write_text(json.dumps(record, indent=2))
    print(json.dumps(record, indent=2), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--config', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    prepare(json.loads(args.config.read_text()), args.out)
