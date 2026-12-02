"""Apply bounded field fairing and rear-edge displacements to reconstruction grids."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.interpolate import PchipInterpolator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recon.grid_warp import region_weight, trilinear, smooth01


def soften(origin, voxel, values, patch):
    """Fair a region with an optional inward-only envelope constraint."""
    region = patch['region']
    if 'box' in region:
        box = np.asarray(region['box'])
        lo, hi = box[:, 0], box[:, 1]
    else:
        lo = np.asarray(region['center'])-region['radii']
        hi = np.asarray(region['center'])+region['radii']
    pad = int(np.ceil(4*patch['sigma']/voxel))
    a = np.maximum(0, np.floor((lo-origin)/voxel).astype(int)-pad)
    b = np.minimum(values.shape, np.ceil((hi-origin)/voxel).astype(int)+pad+1)
    sl = tuple(slice(i, j) for i, j in zip(a, b))
    block = values[sl]
    if patch.get('mirrorX'):
        # Pad a half-grid about the anatomical midline rather than its storage edge.
        x = origin[0]+np.arange(a[0]-pad, b[0]+pad)*voxel
        ix = np.clip(np.rint((abs(x)-origin[0])/voxel).astype(int), 0, values.shape[0]-1)
        extended = values[ix, a[1]:b[1], a[2]:b[2]]
        blurred = gaussian_filter(extended, patch['sigma']/voxel)[pad:pad+block.shape[0]]
    else:
        blurred = gaussian_filter(block, patch['sigma']/voxel)
    axes = [origin[k]+np.arange(a[k], b[k])*voxel for k in range(3)]
    pts = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1)
    w = region_weight(region, pts.reshape(-1, 3)).reshape(block.shape)
    if patch.get('maxXProfile'):
        profile = np.asarray(patch['maxXProfile'])
        limit = np.interp(pts[..., 2], profile[:, 0], profile[:, 1])
        w *= smooth01((limit-abs(pts[..., 0]))/patch.get('fadeX', .006))
    target = np.maximum(block, blurred) if patch.get('inwardOnly') else blurred
    target = target+patch.get('offset', 0)
    out = values.copy()
    out[sl] = block+(target-block)*w*patch.get('strength', 1)
    return out


def edge_displacement(points, patch):
    """Move only a blade's rear edge, uniformly through its lateral thickness."""
    z = points[:, 2]
    profile = np.asarray(patch['profile'])
    amount = PchipInterpolator(profile[:, 0], profile[:, 1], extrapolate=False)(z)
    amount = np.nan_to_num(amount)
    if patch.get('sineEnvelope'):
        t = np.clip((z-profile[0, 0])/(profile[-1, 0]-profile[0, 0]), 0, 1)
        amount = -patch['sineEnvelope']*np.sin(np.pi*t)**4
    rear_profile = np.asarray(patch['rear'])
    rear = PchipInterpolator(rear_profile[:, 0], rear_profile[:, 1], extrapolate=True)(z)
    w = smooth01((points[:, 1]-(rear-patch['width']))/patch['width'])
    min_x = patch['minX']
    if patch.get('minXProfile'):
        p = np.asarray(patch['minXProfile'])
        min_x = np.interp(z, p[:, 0], p[:, 1])
    w *= smooth01((abs(points[:, 0])-min_x)/patch['fadeX'])
    return amount*w


def rear_edge(origin, voxel, values, patch):
    """Resample an invertible rear-edge map without introducing section bands."""
    axes = [origin[k]+np.arange(values.shape[k])*voxel for k in range(3)]
    y, z = np.meshgrid(axes[1], axes[2], indexing='ij')
    out = values.copy()
    for i, x in enumerate(axes[0]):
        threshold = min(p[1] for p in patch['minXProfile']) if patch.get('minXProfile') else patch['minX']
        if abs(x) <= threshold:
            continue
        p = np.stack([np.full(y.size, x), y.ravel(), z.ravel()], axis=1)
        active = (z.ravel() > patch['profile'][0][0]) & (z.ravel() < patch['profile'][-1][0])
        q = p[active].copy()
        target = q.copy()
        for _ in range(30):
            q[:, 1] = target[:, 1]-edge_displacement(q, patch)
        out[i].ravel()[active] = trilinear(origin, voxel, values, q, float(values.max()))
    return out


def prepare(source, destination, patches):
    source, destination = Path(source), Path(destination)
    data = np.load(source)
    origin, voxel = data['origin'], float(data['voxel'])
    values = np.asarray(data['values'], np.float32)
    for patch in patches:
        values = (rear_edge if patch['kind'] == 'rearEdge' else soften)(origin, voxel, values, patch)
    record = {'source': source.as_posix(), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'patches': patches}
    np.savez_compressed(destination, origin=origin, voxel=np.float64(voxel), values=values,
                        record=json.dumps(record))
    return record


def fair_pair(spec, indices, patches, prefix):
    """Fair the final surface locally by updating its existing add/cut repair pair."""
    import parts
    insts = parts.instances(spec)
    source = [spec['parts'][i] for i in indices]
    data = [np.load(p['params']['file']) for p in source]
    origin, voxel = data[0]['origin'], float(data[0]['voxel'])
    if not np.array_equal(data[1]['origin'], origin) or float(data[1]['voxel']) != voxel:
        raise ValueError('Repair pair lattices must match')
    bounds = []
    for patch in patches:
        reg = patch['region']
        c, r = np.asarray(reg['center']), np.asarray(reg['radii'])
        bounds.append((c-r-4*patch['sigma'], c+r+4*patch['sigma']))
    lo = np.maximum(0, np.floor((np.min([b[0] for b in bounds], axis=0)-origin)/voxel).astype(int))
    hi = np.minimum(data[0]['values'].shape,
                    np.ceil((np.max([b[1] for b in bounds], axis=0)-origin)/voxel).astype(int)+1)
    axes = [origin[k]+np.arange(lo[k], hi[k])*voxel for k in range(3)]
    y, z = np.meshgrid(axes[1], axes[2], indexing='ij')
    native = np.empty(tuple(hi-lo), np.float32)
    for i, x in enumerate(axes[0]):
        pts = np.stack([np.full(y.size, x), y.ravel(), z.ravel()], axis=1)
        native[i] = parts.union_at(insts, pts).reshape(y.shape)
    corrected = native.copy()
    for patch in patches:
        corrected = soften(origin+lo*voxel, voxel, corrected, patch)
    active = corrected != native
    sl = tuple(slice(a, b) for a, b in zip(lo, hi))
    result = []
    for i, sign in enumerate((1, -1)):
        values = data[i]['values'].copy()
        block = values[sl]
        block[active] = corrected[active]*sign
        path = Path(str(prefix)+('-add.npz' if i == 0 else '-cut.npz'))
        np.savez_compressed(path, origin=origin, voxel=np.float64(voxel), values=values,
                            record=json.dumps({'patches': patches, 'source': source[i]['params']}))
        params = dict(source[i]['params'], file=path.as_posix(),
                      sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        result.append({'index': indices[i], 'params': params})
    return result


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--patches', required=True)
    a = ap.parse_args()
    print(json.dumps(prepare(a.source, a.out, json.loads(Path(a.patches).read_text()))))
