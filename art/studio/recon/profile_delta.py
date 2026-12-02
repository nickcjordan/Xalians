"""Correct a kept muzzle with tapered differences from its approved side silhouette."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parts
from recon.sheet_depth import depth_at, smoothstep
from recon.two_view_depth import signed_mask


def rounded_extrusion(distance, x, width, radius):
    """Round a silhouette extrusion at its lateral limits, symmetrically about x zero."""
    radius = np.minimum(radius, width*.45)
    a, b = distance+radius, abs(x)-width+radius
    return np.sqrt(np.maximum(a, 0)**2+np.maximum(b, 0)**2)+np.minimum(np.maximum(a, b), 0)-radius


def curved_extrusion(distance, x, width, depth_radius):
    """Recede from the midline with elliptical curvature rather than a flat extrusion cap."""
    t = np.clip(abs(x)/np.maximum(width, 1e-6), 0, 1)
    retreat = depth_radius*(1-np.sqrt(1-t*t))
    return np.maximum(distance+retreat, abs(x)-width)


def render_silhouette(path, cameras, y, z):
    cam = next(c for c in json.loads(Path(cameras).read_text())['cameras'] if c['id'] == 'head-side-left')
    im = np.asarray(Image.open(path).convert('RGB'), float)
    mask = np.abs(im-im[3, 3]).sum(-1) > 10
    size = im.shape[0]
    col = size/2+(y-cam['target'][1])/cam['orthoScale']*size
    row = size/2-(z-cam['target'][2])/cam['orthoScale']*size
    return map_coordinates(mask.astype(float), [row.ravel(), col.ravel()], order=0,
                           mode='constant', cval=0).reshape(y.shape) > .5


def smoothing_weight(x, y, z, patch, edge_distance):
    """Bound smoothing to authored skin patches while preserving aperture and feature edges."""
    center, radii = patch['center'], patch['radii']
    radius = np.sqrt(((abs(x)-center[0])/radii[0])**2
                     +((y-center[1])/radii[1])**2+((z-center[2])/radii[2])**2)
    distance = edge_distance if patch.get('outsideOnly') else abs(edge_distance)
    safe = smoothstep((distance-patch.get('edgeMargin', .003))/patch.get('edgeFade', .003))
    w = smoothstep((1-radius)/.5)*safe
    w *= smoothstep((abs(x)-patch.get('protectX', .027))/patch.get('protectFade', .012))
    w *= 1-smoothstep((z-patch.get('maxZ', .370))/patch.get('zFade', .005))
    if 'minZ' in patch:
        w *= smoothstep((z-patch['minZ'])/patch.get('zFade', .005))
    w *= 1-smoothstep((y-patch.get('backStart', -.218))/patch.get('backFade', .016))
    return w


def chin_loft(z, base_z, top_z, base_y, top_y, bulge=.0005):
    """Bridge the measured chin and lower-lip surfaces with one soft convex contour."""
    t = np.clip((z-base_z)/max(top_z-base_z, 1e-6), 0, 1)
    surface = base_y*(1-t)+top_y*t-bulge*np.sin(np.pi*t)
    weight = smoothstep((z-base_z)/.004)*(1-smoothstep((z-top_z+.003)/.003))
    return surface, weight


def prepare(cfg, out):
    source = {tag: np.load(cfg['sourceGrid']+'-'+tag+'.npz') for tag in ('add', 'cut')}
    origin, voxel = source['add']['origin'], float(source['add']['voxel'])
    shape = source['add']['values'].shape
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    y, z = np.meshgrid(axes[1], axes[2], indexing='ij')
    cache = np.load(cfg['baseCache'])
    indices = [(axis-cache['origin'][k])/float(cache['voxel']) for k, axis in enumerate(axes)]
    old = map_coordinates(cache['values'], np.array(np.meshgrid(*indices, indexing='ij')),
                          order=1, mode='nearest')
    old = np.maximum(np.minimum(old, source['add']['values']), -source['cut']['values'])
    active = source['add']['values'] != source['cut']['values']
    scale = json.loads(Path(cfg['scale']).read_text())['side']
    gray = np.asarray(Image.open(scale['sheet']).convert('L'), float)
    side_z = np.interp(z, cfg.get('sideZModel', [.294, .435]), cfg.get('sideZSheet', [.294, .435]))
    target = depth_at(gray, scale, y, side_z) < 235
    current = render_silhouette(cfg['sideRender'], cfg['cameras'], y, z)
    gradient = np.gradient(old, voxel)
    norm = np.clip(gaussian_filter(np.sqrt(sum(g*g for g in gradient)), 1), .25, 20)
    result = old/norm
    records = []
    for patch in cfg['patches']:
        if patch.get('shape') == 'underlipLoft':
            from recon.profile_calibration import front_crossings
            front = front_crossings(result, axes[1])
            for i, xval in enumerate(axes[0]):
                ax = abs(xval)
                if ax >= .036:
                    continue
                base_z = patch.get('baseZ', .331)
                top_z = np.interp(ax, [0, .014, .024, .032, .038], [.337, .339, .345, .357, .374])
                good = np.isfinite(front[i])
                if good.sum() < 3 or axes[2][good][0] > base_z:
                    continue
                base_y = np.interp(base_z, axes[2][good], front[i, good])
                top_y = np.interp(top_z, axes[2][good], front[i, good])
                surface, wz = chin_loft(z, base_z, top_z, base_y, top_y, patch.get('bulgeM', .0005))
                w = wz*smoothstep((ax-.006)/.007)*(1-smoothstep((ax-.028)/.008))
                w *= 1-smoothstep((y-patch.get('backStart', -.210))/patch.get('backFade', .035))
                target = surface-y
                if patch.get('solid'):
                    volume = np.maximum(np.maximum(target, base_z-z), z-top_z)
                    lateral = smoothstep((ax-.006)/.007)*(1-smoothstep((ax-.028)/.008))
                    w = lateral*(1-smoothstep((y-patch.get('backStart', -.210))/patch.get('backFade', .035)))
                    w *= (z >= base_z-.003) & (z <= top_z+.003)
                    union = parts.smin(result[i], volume, patch.get('blendM', .0015))
                    candidate = result[i]*(1-w)+union*w
                else:
                    candidate = result[i]*(1-w)+target*w
                result[i] = np.minimum(result[i], candidate)
                active[i] |= w > 0
            records.append({'patch': patch, 'method': 'add-only loft between actual chin and retained rolled lip'})
            continue
        if patch.get('shape') == 'smooth':
            softened = gaussian_filter(result, patch['sigmaM']/voxel)
            front_scale = json.loads(Path(cfg['scale']).read_text())['front']
            front_gray = np.asarray(Image.open(front_scale['sheet']).convert('L'), float)
            xx, zz = np.meshgrid(axes[0], axes[2], indexing='ij')
            aperture = ((depth_at(front_gray, front_scale, xx, zz) < 95)
                        & (zz > .345) & (zz < .386) & (abs(xx) < .05))
            if cfg.get('apertureRender'):
                cam = next(c for c in json.loads(Path(cfg['cameras']).read_text())['cameras'] if c['id'] == 'head-front')
                image = np.asarray(Image.open(cfg['apertureRender']).convert('L'), float)
                size = image.shape[0]
                row = size/2-(zz-cam['target'][2])/cam['orthoScale']*size
                col = size/2+(xx-cam['target'][0])/cam['orthoScale']*size
                tone = map_coordinates(image, [row.ravel(), col.ravel()], order=1, mode='nearest').reshape(xx.shape)
                aperture = (tone < cfg.get('apertureThreshold', 100)) & (zz > .338) & (zz < .395) & (abs(xx) < .05)
            edge_distance = signed_mask(aperture, voxel)
            for i, xval in enumerate(axes[0]):
                w = smoothing_weight(xval, y, z, patch, edge_distance[i][None, :])
                result[i] = result[i]*(1-w)+softened[i]*w
                active[i] |= w > 0
            records.append({'patch': patch, 'method': 'local distance-field smoothing with protected aperture edges'})
            continue
        if patch.get('shape') in ('ellipsoid', 'part'):
            inst = parts.Instance({'part': patch.get('part', 'nose'), 'kind': patch.get('kind', 'mass'), 'params': patch['params']})
            lo, hi = inst.bounds()
            if 'maxZ' in patch:
                hi[2] = min(hi[2], patch['maxZ'])
            pad = 2*patch.get('blendM', .003)+2*voxel
            region = (y >= lo[1]-pad) & (y <= hi[1]+pad) & (z >= lo[2]-pad) & (z <= hi[2]+pad)
            for i, xx in enumerate(axes[0]):
                if xx < lo[0]-pad or xx > hi[0]+pad:
                    continue
                pts = np.stack([np.full(region.sum(), xx), y[region], z[region]], axis=1)
                volume = inst.sdf(pts)
                if 'maxZ' in patch:
                    volume = np.maximum(volume, z[region]-patch['maxZ'])
                before = result[i][region].copy()
                changed = (parts.smin(before, volume, patch.get('blendM', .003)) if patch['op'] == 'add'
                           else parts.smax(before, -volume, patch.get('blendM', .003)))
                strength = patch.get('strength', 1)
                result[i][region] = before*(1-strength)+changed*strength
                active[i][region] |= volume < patch.get('blendM', .003)+2*voxel
            records.append({'patch': patch, 'method': 'complete fitted volume with rounded cross-sections'})
            continue
        lo, hi = patch['zRange']
        ylo, yhi = patch.get('yRange', [-.325, -.225])
        region = (z >= lo) & (z <= hi) & (y >= ylo) & (y <= yhi)
        difference = (target & ~current if patch['op'] == 'add' else current & ~target) & region
        if not difference.any():
            records.append({'patch': patch, 'pixels': 0})
            continue
        distance = signed_mask(difference, voxel)-patch.get('overlap', .0015)
        distance = gaussian_filter(distance, patch.get('blurM', .001)/voxel)
        width = np.interp(z, patch['widthZ'], patch['halfWidth'])
        # The front depth's feature widths bound the extrusion, preventing a slab across the cheeks.
        for i, xx in enumerate(axes[0]):
            volume = (curved_extrusion(distance, xx, width, patch['depthRadius']) if 'depthRadius' in patch
                      else rounded_extrusion(distance, xx, width, patch.get('roundM', .003)))
            before = result[i].copy()
            if patch['op'] == 'add':
                result[i] = parts.smin(result[i], volume, patch.get('blendM', .0025))
            else:
                result[i] = parts.smax(result[i], -volume, patch.get('blendM', .0025))
            strength = patch.get('strength', 1)*smoothstep((abs(xx)-patch.get('protectX', -.01))/patch.get('protectFade', .008))
            result[i] = before*(1-strength)+result[i]*strength
            active[i] |= volume < patch.get('blendM', .0025)+2*voxel
        records.append({'patch': patch, 'pixels': int(difference.sum()),
                        'area_m2': float(difference.sum()*voxel*voxel)})
    result *= norm
    record = {'config': cfg, 'patches': records,
              'sourceSha256': {tag: hashlib.sha256(Path(cfg['sourceGrid']+'-'+tag+'.npz').read_bytes()).hexdigest()
                              for tag in ('add', 'cut')},
              'inputsSha256': {key: hashlib.sha256(Path(cfg[key]).read_bytes()).hexdigest()
                              for key in ('baseCache', 'scale', 'sideRender', 'cameras')},
              'sideSheetSha256': hashlib.sha256(Path(scale['sheet']).read_bytes()).hexdigest()}
    for tag, sign in [('add', 1), ('cut', -1)]:
        values = np.where(active, np.clip(sign*result, -.01, .01), .01)
        if cfg.get('holdReference'):
            reference = np.load(cfg['holdReference']+'-'+tag+'.npz')['values']
            weight = 1-smoothstep((axes[2]-cfg.get('holdStartZ', .413))/cfg.get('holdFade', .005))
            values = reference+(values-reference)*weight[None, None, :]
        np.savez_compressed(str(out)+'-'+tag+'.npz', origin=origin, voxel=voxel,
                            values=values, record=json.dumps(record))
    if cfg.get('diagnostic'):
        np.savez_compressed(cfg['diagnostic'], y=axes[1], z=axes[2], target=target, current=current,
                            result=np.any(result < 0, axis=0), record=json.dumps(record))
    print(json.dumps(records, indent=2), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--config', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    prepare(json.loads(args.config.read_text()), args.out)
