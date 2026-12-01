"""Register relative sheet depth, fit it to a skin, and transfer a masked front relief.

The probe command runs in Blender. Calibration and field preparation use numpy and scipy.
Larger sheet depth is nearer the front camera, so the fitted y slope must be negative.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def sheet_pixels(scale, h, z):
    return scale['col0']+h/scale['mPerPx'], scale['ground']-z/scale['mPerPx']


def depth_at(depth, scale, h, z):
    from scipy.ndimage import map_coordinates
    col, row = sheet_pixels(scale, h, z)
    return map_coordinates(depth, [np.asarray(row).ravel(), np.asarray(col).ravel()],
                           order=1, mode='nearest').reshape(np.shape(h))


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t*t*(3-2*t)


def affine_fit(depth, surface, mask, iterations=8):
    """Huber reweighted least squares, returning the affine fit and measured residuals."""
    valid = mask & np.isfinite(depth) & np.isfinite(surface)
    d, y = depth[valid], surface[valid]
    if len(d) < 3 or np.ptp(d) < 1e-9:
        raise ValueError('calibration needs at least three distinct valid depth samples')
    A = np.column_stack([d, np.ones(len(d))])
    w = np.ones(len(d))
    for _ in range(iterations):
        coef = np.linalg.lstsq(A*w[:, None]**0.5, y*w**0.5, rcond=None)[0]
        residual = A@coef-y
        sigma = max(1.4826*np.median(np.abs(residual-np.median(residual))), 0.0001)
        w = np.minimum(1, 1.345*sigma/np.maximum(np.abs(residual), 1e-12))
    return {'a': float(coef[0]), 'b': float(coef[1]), 'samples': len(d),
            'rmse_m': float(np.sqrt(np.mean(residual**2))),
            'median_absolute_m': float(np.median(np.abs(residual))),
            'p95_absolute_m': float(np.percentile(np.abs(residual), 95))}


def probe(args):
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.open_mainfile(filepath=str(args.blend))
    obj = bpy.data.objects['skin']
    bvh = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    side = getattr(args, 'view', 'front') == 'side'
    x = np.arange(-0.31, -0.0899, args.step) if side else np.arange(-0.105, 0.1051, args.step)
    z = np.arange(0.295, 0.5351, args.step)
    surface = np.full((len(x), len(z)), np.nan, np.float32)
    normals = np.zeros((*surface.shape, 3), np.float32)
    for i, xx in enumerate(x):
        for j, zz in enumerate(z):
            start, direction = ((.40, xx, zz), (-1, 0, 0)) if side else ((xx, -.45, zz), (0, 1, 0))
            p, n, _, _ = bvh.ray_cast(Vector(start), Vector(direction), 0.5)
            if p is not None:
                surface[i, j] = p.x if side else p.y
                normals[i, j] = n
    np.savez_compressed(args.out, x=x, z=z, y=surface, normals=normals)
    print('probed', surface.shape, 'to', args.out)


def calibrate(args):
    q = np.load(args.probe)
    X, Z = np.meshgrid(q['x'], q['z'], indexing='ij')
    scale = json.loads(args.scale.read_text())[args.view]
    dep = depth_at(np.load(args.depth), scale, X, Z)
    # Patches deliberately avoid the eyes, nose, pads, mouth, lip, horn and ears.
    ax = np.abs(X)
    forehead = (ax < 0.033) & (Z > 0.477) & (Z < 0.508)
    cheeks = (ax > 0.078) & (ax < 0.088) & (Z > 0.402) & (Z < 0.435)
    muzzle_sides = (ax > 0.053) & (ax < 0.071) & (Z > 0.373) & (Z < 0.397)
    mask = (forehead | cheeks | muzzle_sides) & (q['normals'][:, :, 1] < -0.45)
    fit = affine_fit(dep, q['y'], mask)
    global_fit = dict(fit)
    fit['patches'] = {name: affine_fit(dep, q['y'], m & mask) for name, m in
                      [('forehead', forehead), ('cheeks', cheeks), ('muzzle_sides', muzzle_sides)]}
    if args.height_bias:
        # The upper cheeks do not agree with 152. Use the two agreeing anchor bands and report the global fit.
        mask &= ~cheeks
        valid = mask & np.isfinite(q['y'])
        A = np.column_stack([dep[valid], np.ones(valid.sum()), Z[valid]])
        coef = np.linalg.lstsq(A, q['y'][valid], rcond=None)[0]
        residual = A@coef-q['y'][valid]
        fit.update(a=float(coef[0]), b=float(coef[1]), heightBias=float(coef[2]),
                   samples=int(valid.sum()), rmse_m=float(np.sqrt(np.mean(residual**2))),
                   median_absolute_m=float(np.median(np.abs(residual))),
                   p95_absolute_m=float(np.percentile(np.abs(residual), 95)), globalAffine=global_fit)
    fit.update(depth=str(args.depth), probe=str(args.probe), scale=scale,
               model='y = a * relative_inverse_depth + b + heightBias * z')
    args.out.write_text(json.dumps(fit, indent=2))
    np.savez_compressed(args.out.with_suffix('.npz'), x=q['x'], z=q['z'], depth=dep,
                        surface=q['y'], fit=fit['a']*dep+fit['b']+fit.get('heightBias', 0)*Z, mask=mask)
    print(json.dumps(fit, indent=2))


def transfer(args):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import parts
    cfg = json.loads(args.config.read_text())
    spec = json.loads(Path(cfg['baseSpec']).read_text())
    insts = parts.instances(spec)
    fit = json.loads(Path(cfg['fit']).read_text())
    scale = json.loads(Path(cfg['scale']).read_text())['front']
    depth = np.load(cfg['depth'])
    from scipy.ndimage import gaussian_filter
    depth = gaussian_filter(depth, cfg.get('blurPx', 1.0))
    # Symmetry removes tiny estimator and sheet asymmetries without inventing feature shapes.
    voxel = cfg.get('voxel', 0.00075)
    origin = np.array([-0.084, -0.336, 0.294])
    hi = np.array([0.084, -0.159, 0.435])
    shape = np.rint((hi-origin)/voxel).astype(int)+1
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    cache_path = Path(cfg.get('baseCache', str(Path(cfg['fit']).with_name('base-field.npz'))))
    base_hash = hashlib.sha256(Path(cfg['baseSpec']).read_bytes()).hexdigest()
    if cache_path.is_file():
        cache = np.load(cache_path)
        if str(cache['baseSha256']) != base_hash:
            raise ValueError('base field cache does not match the source')
        if np.isclose(float(cache['voxel']), voxel) and cache['values'].shape == tuple(shape):
            old_field = cache['values']
        else:
            from scipy.ndimage import map_coordinates
            ix = [(axis-cache['origin'][k])/float(cache['voxel']) for k, axis in enumerate(axes)]
            old_field = map_coordinates(cache['values'], np.array(np.meshgrid(*ix, indexing='ij')),
                                        order=1, mode='nearest')
    else:
        old_field = np.empty(tuple(shape), np.float32)
        Y, ZZ = np.meshgrid(axes[1], axes[2], indexing='ij')
        for i, xx in enumerate(axes[0]):
            pts = np.stack([np.full(Y.size, xx), Y.ravel(), ZZ.ravel()], axis=1)
            old_field[i] = parts.union_at(insts, pts).reshape(Y.shape)
            if i % 25 == 0:
                print('base field slice', i, '/', shape[0], flush=True)
        np.savez_compressed(cache_path, origin=origin, voxel=voxel, values=old_field, baseSha256=base_hash)
    X, Z = np.meshgrid(axes[0], axes[2], indexing='ij')
    dep = 0.5*(depth_at(depth, scale, X, Z)+depth_at(depth, scale, -X, Z))
    surface = fit['a']*dep+fit['b']+fit.get('heightBias', 0)*Z+cfg.get('offset', 0)
    if cfg.get('openMouth'):
        from PIL import Image
        gray = np.asarray(Image.open(scale['sheet']).convert('L'), dtype=float)
        tone = 0.5*(depth_at(gray, scale, X, Z)+depth_at(gray, scale, -X, Z))
        opening = (1-smoothstep((tone-60)/60))*smoothstep((Z-0.345)/0.010)
        opening *= 1-smoothstep((Z-0.380)/0.006)
        surface += opening*np.maximum(cfg.get('cavityBack', -0.200)-surface, 0)
    center, radii = cfg['maskCenter'], cfg['maskRadii']
    r = np.sqrt(((X-center[0])/radii[0])**2+((Z-center[1])/radii[1])**2)
    weight = smoothstep((1-r)/cfg.get('fade', 0.25))*cfg.get('strength', 1)
    # The upper boundary stays below both accepted lower lids.
    weight *= 1-smoothstep((Z-cfg.get('lidStart', 0.408))/cfg.get('lidFade', 0.010))
    if cfg.get('protectEyes', True):
        eye_r = np.sqrt(((np.abs(X)-0.050)/0.036)**2+((Z-0.441)/0.041)**2)
        weight *= smoothstep((eye_r-1)/0.15)
    raw = np.empty(tuple(shape), np.float32)
    support = np.empty(tuple(shape), bool)
    Y, ZZ = np.meshgrid(axes[1], axes[2], indexing='ij')
    for i, xx in enumerate(axes[0]):
        old = old_field[i]
        target = surface[i][None, :]-Y
        # Preserve the cavity, tongue root and jaw beyond the visible depth surface.
        if 'behindPlane' in cfg:
            behind = 1-smoothstep((Y-cfg['behindPlane'])/cfg.get('behindFade', 0.020))
        else:
            behind = 1-smoothstep((Y-surface[i][None, :]-cfg.get('behindStart', 0.008))/cfg.get('behindFade', 0.020))
        w = weight[i][None, :]*behind
        new = old*(1-w)+target*w
        # Outside the transfer and baked late cuts, neither grid participates. Held skin remains analytic.
        active = w > 0
        for inst in insts:
            if inst.op == 'carve-after' and inst.key != 'eyes':
                lo, hi = inst.bounds()
                pad = 2*inst.blend+2*voxel
                if lo[0]-pad <= xx <= hi[0]+pad:
                    active |= (Y >= lo[1]-pad) & (Y <= hi[1]+pad) & (ZZ >= lo[2]-pad) & (ZZ <= hi[2]+pad)
        raw[i], support[i] = new, active
    if cfg.get('legacy171'):
        # Preserve the retained 171 field exactly for reproducible local refinement.
        from scipy import ndimage
        labels, count = ndimage.label(raw > 0)
        boundary = np.unique(np.concatenate([labels[0].ravel(), labels[-1].ravel(),
            labels[:, 0].ravel(), labels[:, -1].ravel(), labels[:, :, 0].ravel(), labels[:, :, -1].ravel()]))
        sizes = np.bincount(labels.ravel())
        for k in range(1, count+1):
            if k not in boundary and sizes[k] <= 512:
                raw[labels == k] = -voxel
        add, cut = np.where(support, raw, 0.1), np.where(support, -raw, 0.1)
    else:
        # Saturation forces exact near-surface sampling for steep relief fields in the builder.
        add = np.where(support, np.clip(raw, -0.01, 0.01), 0.01)
        cut = np.where(support, np.clip(-raw, -0.01, 0.01), 0.01)
    record = {'config': cfg, 'configSha256': hashlib.sha256(args.config.read_bytes()).hexdigest()}
    for tag, values in [('add', add), ('cut', cut)]:
        path = Path(str(args.out)+'-'+tag+'.npz')
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, origin=origin, voxel=voxel, values=values, record=json.dumps(record))
        print('wrote', path, values.shape)


def local_weight(axes, patch):
    """A symmetric projected patch, optionally restricted to a soft depth interval."""
    X, Z = np.meshgrid(axes[0], axes[2], indexing='ij')
    center, radii = patch['center'], patch['radii']
    r = np.sqrt(((np.abs(X)-center[0])/radii[0])**2+((Z-center[1])/radii[1])**2)
    w = smoothstep((1-r)/patch.get('fade', 0.5))[:, None, :]
    if 'yRange' in patch:
        lo, hi = patch['yRange']
        fade = patch.get('yFade', 0.005)
        y = axes[1][None, :, None]
        w = w*smoothstep((y-lo)/fade)*(1-smoothstep((y-hi+fade)/fade))
    return w


def refine(args):
    """Refine a kept relief locally while preserving both source grids elsewhere."""
    from scipy.ndimage import map_coordinates
    cfg = json.loads(args.config.read_text())
    source = Path(cfg['source'])
    grids = {tag: np.load(str(source)+'-'+tag+'.npz') for tag in ('add', 'cut')}
    origin, voxel = grids['add']['origin'], float(grids['add']['voxel'])
    values = {tag: grids[tag]['values'].copy() for tag in grids}
    shape = values['add'].shape
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    base = np.load(cfg['baseCache'])
    ix = [(axis-base['origin'][k])/float(base['voxel']) for k, axis in enumerate(axes)]
    old = map_coordinates(base['values'], np.array(np.meshgrid(*ix, indexing='ij')),
                          order=1, mode='nearest')
    for patch in cfg.get('restorePatches', []):
        w = local_weight(axes, patch)
        for tag, sign in [('add', 1), ('cut', -1)]:
            candidate = values[tag]*(1-w)+sign*old*w
            mode = patch.get('mode', 'replace')
            if mode == 'carve':
                candidate = np.maximum(values[tag], candidate) if sign == 1 else np.minimum(values[tag], candidate)
            elif mode == 'add':
                candidate = np.minimum(values[tag], candidate) if sign == 1 else np.maximum(values[tag], candidate)
            elif mode != 'replace':
                raise ValueError('unknown restoration mode: '+mode)
            values[tag] = candidate
    for patch in cfg.get('smoothPatches', []):
        from scipy.ndimage import gaussian_filter
        w = local_weight(axes, patch)
        softened = gaussian_filter(np.clip(values['add'], -0.02, 0.02), patch['sigmaM']/voxel)
        for tag, sign in [('add', 1), ('cut', -1)]:
            values[tag] = values[tag]*(1-w)+sign*softened*w
    if cfg.get('fieldParts'):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import parts
        for part in cfg['fieldParts']:
            inst = parts.Instance(part)
            lo, hi = inst.bounds()
            pad = 2*inst.blend+2*voxel
            indices = [np.flatnonzero((axis >= lo[k]-pad) & (axis <= hi[k]+pad))
                       for k, axis in enumerate(axes)]
            region = np.ix_(*indices)
            coords = np.meshgrid(*[axes[k][indices[k]] for k in range(3)], indexing='ij')
            sdf = inst.sdf(np.stack([c.ravel() for c in coords], axis=1)).reshape(coords[0].shape)
            raw = values['add'][region].copy()
            inactive = (values['add'][region] == values['cut'][region])
            raw[inactive] = old[region][inactive]
            result = (parts.smax(raw, -sdf, inst.blend) if inst.op == 'carve'
                      else parts.smin(raw, sdf, inst.blend))
            values['add'][region], values['cut'][region] = result, -result
    record = {'config': cfg, 'configSha256': hashlib.sha256(args.config.read_bytes()).hexdigest(),
              'sourceSha256': {tag: hashlib.sha256(Path(str(source)+'-'+tag+'.npz').read_bytes()).hexdigest()
                               for tag in grids}}
    for tag in values:
        path = Path(str(args.out)+'-'+tag+'.npz')
        np.savez_compressed(path, origin=origin, voxel=voxel, values=values[tag].astype(np.float32),
                            record=json.dumps(record))
        print('wrote', path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('probe')
    p.add_argument('--blend', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--step', type=float, default=0.001)
    p.add_argument('--view', choices=['front', 'side'], default='front')
    p = sub.add_parser('calibrate')
    for key in ('probe', 'depth', 'scale', 'out'):
        p.add_argument('--'+key, type=Path, required=True)
    p.add_argument('--view', default='front')
    p.add_argument('--height-bias', action='store_true')
    for command in ('transfer', 'refine'):
        p = sub.add_parser(command)
        p.add_argument('--config', type=Path, required=True)
        p.add_argument('--out', type=Path, required=True)
    argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    args = ap.parse_args(argv)
    globals()[args.command](args)


if __name__ == '__main__':
    main()
