"""Build a local solid by intersecting registered front and side clay reliefs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, median_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recon.sheet_depth import affine_fit, depth_at, smoothstep


def bilateral_height(surface, sigma_px=2, range_m=0.0015):
    """Average small estimator bumps while retaining relief boundaries."""
    radius = int(np.ceil(2*sigma_px))
    padded = np.pad(surface, radius, mode='edge')
    total, weights = np.zeros_like(surface), np.zeros_like(surface)
    for i in range(-radius, radius+1):
        for j in range(-radius, radius+1):
            neighbor = padded[radius+i:radius+i+surface.shape[0],
                              radius+j:radius+j+surface.shape[1]]
            w = np.exp(-(i*i+j*j)/(2*sigma_px*sigma_px)
                       -(neighbor-surface)**2/(2*range_m*range_m))
            total += w*neighbor
            weights += w
    return total/weights


def intersection(front_distance, side_distance, front_silhouette, side_silhouette):
    """Negative values belong to both relief solids and both silhouettes."""
    return np.maximum(np.maximum(front_distance, side_distance),
                      np.maximum(front_silhouette, side_silhouette))


def signed_mask(mask, pixel_size):
    return (distance_transform_edt(~mask)-distance_transform_edt(mask))*pixel_size


def aperture_distance(mask, step):
    """Measure lateral aperture distance without expanding its vertical bounds."""
    result = np.full(mask.shape, .1)
    for j in range(mask.shape[1]):
        if mask[:, j].any():
            result[:, j] = signed_mask(mask[:, j], step)
    return result


def loft_cavity(aperture, y, back, expansion):
    """Loft one cavity from a front aperture, widening toward the rear smile corner."""
    widen = expansion*smoothstep((y+.278)/.050)
    return np.maximum(aperture[:, None, :]-widen[None, :, None],
                      y[None, :, None]-back[None, None, :])


def calibrate_side(cfg):
    q = np.load(cfg['sideProbe'])
    y, z = np.meshgrid(q['x'], q['z'], indexing='ij')
    scale = json.loads(Path(cfg['scale']).read_text())['side']
    depth = depth_at(np.load(cfg['sideDepth']), scale, y, z)
    mask = ((y > -.20) & (y < -.13) & (z > .38) & (z < .42)
            & (q['normals'][:, :, 0] > .5))
    fit = affine_fit(depth, q['y'], mask)
    if fit['a'] <= 0:
        raise ValueError('nearer side relief must have greater half-width')
    fit.update(model='abs(x) = a * relative_inverse_depth + b',
               patches='cheek and side of head behind muzzle, y -0.20 to -0.13, z 0.38 to 0.42',
               scale=scale, depth=cfg['sideDepth'], probe=cfg['sideProbe'])
    Path(cfg['sideFit']).write_text(json.dumps(fit, indent=2))
    np.savez_compressed(Path(cfg['sideFit']).with_suffix('.npz'), y=q['x'], z=q['z'],
                        depth=depth, surface=q['y'], fit=fit['a']*depth+fit['b'], mask=mask)
    return fit


def prepare(cfg, out):
    from PIL import Image
    scales = json.loads(Path(cfg['scale']).read_text())
    front_fit = json.loads(Path(cfg['frontFit']).read_text())
    side_fit = calibrate_side(cfg)
    voxel = cfg.get('voxel', .00075)
    origin = np.array([-.084, -.336, .294])
    shape = np.rint((np.array([.084, -.159, .435])-origin)/voxel).astype(int)+1
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    base = np.load(cfg['baseCache'])
    ix = [(axis-base['origin'][k])/float(base['voxel']) for k, axis in enumerate(axes)]
    old = map_coordinates(base['values'], np.array(np.meshgrid(*ix, indexing='ij')),
                          order=1, mode='nearest')
    source_support = np.zeros(old.shape, bool)
    source_scale = 1
    if cfg.get('sourceGrid'):
        grids = {tag: np.load(cfg['sourceGrid']+'-'+tag+'.npz') for tag in ('add', 'cut')}
        source_values = {}
        for tag, grid in grids.items():
            coords = [(axis-grid['origin'][k])/float(grid['voxel']) for k, axis in enumerate(axes)]
            source_values[tag] = map_coordinates(grid['values'], np.array(np.meshgrid(*coords, indexing='ij')),
                                                 order=1, mode='nearest')
        old = np.maximum(np.minimum(old, source_values['add']), -source_values['cut'])
        source_support = source_values['add'] != source_values['cut']
        if cfg.get('redistanceSource'):
            if cfg['redistanceSource'] == 'gradient':
                gradient = np.gradient(old, voxel)
                norm = gaussian_filter(np.sqrt(sum(g*g for g in gradient)), 1)
                source_scale = np.clip(norm, .25, 20)
                old = old/source_scale
            else:
                inside = old <= 0
                old = (distance_transform_edt(~inside)-distance_transform_edt(inside))*voxel
                old = gaussian_filter(old, .6)
    x, z = np.meshgrid(axes[0], axes[2], indexing='ij')
    y, zz = np.meshgrid(axes[1], axes[2], indexing='ij')
    fd = gaussian_filter(np.load(cfg['frontDepth']), cfg.get('blurPx', 1))
    sd = gaussian_filter(np.load(cfg['sideDepth']), cfg.get('blurPx', 1))
    front = front_fit['a']*fd+front_fit['b']
    front += front_fit.get('heightBias', 0)*(scales['front']['ground']-np.arange(fd.shape[0]))[:, None]*scales['front']['mPerPx']
    side = side_fit['a']*sd+side_fit['b']
    front = bilateral_height(front, cfg.get('filterPx', 2), cfg.get('frontRange', .0015))
    side = bilateral_height(side, cfg.get('filterPx', 2), cfg.get('sideRange', .003))
    fs = .5*(depth_at(front, scales['front'], x, z)+depth_at(front, scales['front'], -x, z))
    side_z = np.interp(zz, cfg.get('sideZModel', [.294, .435]), cfg.get('sideZSheet', [.294, .435]))
    width = depth_at(side, scales['side'], y, side_z)
    gray = {v: np.asarray(Image.open(scales[v]['sheet']).convert('L'), float) for v in ('front', 'side')}
    tone = .5*(depth_at(gray['front'], scales['front'], x, z)+depth_at(gray['front'], scales['front'], -x, z))
    opening = (1-smoothstep((tone-60)/60))*smoothstep((z-.345)/.010)*(1-smoothstep((z-.380)/.006))
    fs += opening*np.maximum(cfg.get('cavityBack', -.200)-fs, 0)
    fmask = signed_mask(gray['front'] < 235, scales['front']['mPerPx'])
    smask = signed_mask(gray['side'] < 235, scales['side']['mPerPx'])
    fdist = depth_at(fmask, scales['front'], x, z)
    sdist = depth_at(smask, scales['side'], y, side_z)
    if cfg.get('silhouetteWidth', 0):
        # An affine fit can extrapolate below zero on visible skin near the profile edge.
        # The silhouette supplies a boundary condition where metric depth is unconstrained.
        width = np.maximum(width, cfg['silhouetteWidth']*np.sqrt(np.clip(-sdist/.015, 0, 1)))
    if cfg.get('alignFrontProfile'):
        side_gray = gray['side']
        front_edge = np.full(len(axes[2]), np.nan)
        for j, sheet_z in enumerate(side_z[0]):
            row = int(round(scales['side']['ground']-sheet_z/scales['side']['mPerPx']))
            cols = np.flatnonzero(side_gray[row] < 235)
            front_edge[j] = (cols[0]-scales['side']['col0'])*scales['side']['mPerPx']
        shift = front_edge-np.min(fs, axis=0)+cfg.get('profileInset', .001)
        band = smoothstep((axes[2]-.326)/.010)*(1-smoothstep((axes[2]-.405)/.012))
        fs += shift[None, :]*band[None, :]
    if cfg.get('frontForward'):
        band = smoothstep((z-.326)/.012)*(1-smoothstep((z-.405)/.012))
        fs -= cfg['frontForward']*smoothstep((.065-abs(x))/.025)*band
    if cfg.get('sideMouth'):
        tone_side = depth_at(gray['side'], scales['side'], y, side_z)
        opening_side = (1-smoothstep((tone_side-65)/35))
        opening_side *= smoothstep((side_z-.335)/.009)*(1-smoothstep((side_z-cfg.get('mouthTop', .372))/cfg.get('mouthTopFade', .006)))
        opening_side *= smoothstep((y+.262)/.012)*(1-smoothstep((y+.208)/.012))
        width = width*(1-opening_side)+np.minimum(width, cfg.get('mouthWidth', -.003))*opening_side
    if cfg.get('impulseFilter'):
        # Remove isolated one-sample stripes after registration, before distance construction.
        fs = median_filter(fs, size=3, mode='nearest')
        width = median_filter(width, size=3, mode='nearest')
    if cfg.get('diagnostic'):
        np.savez_compressed(cfg['diagnostic'], x=axes[0], y=axes[1], z=axes[2],
                            front=fs, width=width, frontSilhouette=fdist, sideSilhouette=sdist)
    center = cfg.get('maskCenter', [0, -.255, .369])
    radii = cfg.get('maskRadii', [.080, .092, .063])
    result, support = np.empty_like(old), np.empty(old.shape, bool)
    all_weights = np.empty_like(old)
    front_dx, front_dz = np.gradient(fs, voxel)
    side_dy, side_dz = np.gradient(width, voxel)
    for i, xx in enumerate(axes[0]):
        front_d = (fs[i][None, :]-y)
        # Normalize height distances before blending with the retained distance field.
        front_d /= np.sqrt(1+front_dx[i][None, :]**2+front_dz[i][None, :]**2)
        side_d = (abs(xx)-width)/np.sqrt(1+side_dy**2+side_dz**2)
        target = intersection(front_d, side_d, fdist[i][None, :], sdist)
        radius = np.sqrt(((xx-center[0])/radii[0])**2+((y-center[1])/radii[1])**2+((zz-center[2])/radii[2])**2)
        w = smoothstep((1-radius)/cfg.get('fade', .35))
        if cfg.get('separableMask'):
            radius_yz = np.sqrt(((y-center[1])/radii[1])**2+((zz-center[2])/radii[2])**2)
            w = smoothstep((1-radius_yz)/cfg.get('fade', .35))*smoothstep((radii[0]-abs(xx))/.018)
        if cfg.get('boxMask'):
            w = smoothstep((radii[0]-abs(xx))/.018)*smoothstep((zz-.295)/.022)
            w *= 1-smoothstep((y+.205)/.025)
        w *= 1-smoothstep((zz-.405)/.012)
        w *= 1-smoothstep((y-cfg.get('backStart', -.205))/cfg.get('backFade', .025))
        eye_r = np.sqrt(((abs(xx)-.050)/.036)**2+((zz-.441)/.041)**2)
        w *= smoothstep((eye_r-1)/.15)
        result[i] = target
        all_weights[i] = w
        support[i] = w > 0
    if cfg.get('redistance'):
        inside = result <= 0
        result = (distance_transform_edt(~inside)-distance_transform_edt(inside))*voxel
        result = gaussian_filter(result, cfg.get('distanceBlur', .6))
    all_weights *= cfg.get('strength', 1)
    if cfg.get('frontProtect'):
        gradient = np.gradient(gaussian_filter(old, 1), voxel)
        frontness = abs(gradient[1])/np.sqrt(sum(g*g for g in gradient)+1e-12)
        all_weights *= 1-cfg['frontProtect']*smoothstep((frontness-.35)/.5)
    result = ((1-all_weights)*old+all_weights*result)*source_scale
    support |= source_support
    # Original non-eye late cuts are baked into the base field and must stay active.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import parts
    instances = parts.instances(json.loads(Path(cfg['baseSpec']).read_text()))
    if cfg.get('loftMouth'):
        aperture = (tone < cfg.get('apertureTone', 95)) & (z > .345) & (z < .386) & (abs(x) < .05)
        front_air = aperture_distance(aperture, voxel)
        side_tone = depth_at(gray['side'], scales['side'], y, side_z)
        back = np.full(len(axes[2]), -.215)
        for j in range(len(back)):
            candidates = axes[1][(side_tone[:, j] < 110) & (axes[1] > -.270) & (axes[1] < -.205)]
            if len(candidates):
                back[j] = candidates.max()
        back = gaussian_filter(back, 2)
        cavity = loft_cavity(front_air, axes[1], back, cfg.get('cavityExpand', .024))
        affected = (cavity < .005) & (axes[1][None, :, None] < -.195)
        result = np.maximum(result, -cavity)
        support |= affected
        # The shared mouth air flows around the retained tongue and its root.
        for inst in instances:
            if inst.key != 'tongue':
                continue
            for i, xx in enumerate(axes[0]):
                pts = np.stack([np.full(y.size, xx), y.ravel(), zz.ravel()], axis=1)
                sdf = inst.sdf(pts).reshape(y.shape)
                candidate = (parts.smax(result[i], -sdf, inst.blend) if inst.op == 'carve-after'
                             else parts.smin(result[i], sdf, inst.blend))
                result[i] = np.where(affected[i], candidate, result[i])
    for inst in instances:
        if inst.op == 'carve-after' and inst.key != 'eyes':
            lo, hi = inst.bounds()
            pad = 2*inst.blend+2*voxel
            support |= ((axes[0][:, None, None] >= lo[0]-pad) & (axes[0][:, None, None] <= hi[0]+pad)
                        & (y[None] >= lo[1]-pad) & (y[None] <= hi[1]+pad)
                        & (zz[None] >= lo[2]-pad) & (zz[None] <= hi[2]+pad))
    inputs = {key: hashlib.sha256(Path(cfg[key]).read_bytes()).hexdigest() for key in
              ('baseSpec', 'baseCache', 'scale', 'frontFit', 'frontDepth', 'sideProbe', 'sideDepth')}
    record = json.dumps({'config': cfg, 'inputsSha256': inputs,
                         'sideFit': side_fit, 'frontFit': front_fit})
    for tag, sign in [('add', 1), ('cut', -1)]:
        path = Path(str(out)+'-'+tag+'.npz')
        np.savez_compressed(path, origin=origin, voxel=voxel,
                            values=np.where(support, np.clip(sign*result, -.01, .01), .01), record=record)
        print('wrote', path, flush=True)
    print(json.dumps(side_fit, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    prepare(json.loads(args.config.read_text()), args.out)
