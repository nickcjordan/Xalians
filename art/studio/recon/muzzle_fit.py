"""Fit a small smooth muzzle assembly to registered sheets without transferring depth noise.

Distances use the studio's own part fields. Side silhouettes constrain the material
envelope; mouth air never becomes a fictitious midline surface. Front and side local
height correspondences are explicit, and raw profile errors are reported separately.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parts
from parts.field import _ordered
from recon.profile_calibration import silhouette_profile
from recon.sheet_depth import depth_at


# Positions and dimensions are millimeters; rotation is in degrees.
NAMES = ('nose_y', 'nose_z', 'nose_width', 'nose_depth', 'nose_height',
         'pad_x', 'pad_y', 'pad_z', 'pad_width', 'pad_depth', 'pad_height',
         'roof_y', 'roof_z', 'roof_depth', 'roof_height',
         'corner_x', 'corner_z', 'bottom_z', 'cavity_back',
         'lip_y', 'lip_radius', 'chin_y', 'chin_z', 'chin_depth', 'chin_height',
         'tongue_y', 'tongue_z', 'tongue_width', 'tongue_depth', 'tongue_angle',
         'pad_angle', 'blend')
SEED = np.array([-273, 399, 16, 11, 8, 16, -258, 391, 20, 20, 14,
                 -248, 407, 18, 18, 35, 384, 342, -204,
                 -248, 4, -226, 334, 21, 15, -235, 351, 18, 21, 35, 8, 8.], float)
LOW = np.array([-283, 394, 12, 7, 6, 12, -270, 384, 16, 14, 10,
                -260, 400, 12, 12, 30, 379, 337, -216,
                -260, 2.5, -239, 329, 15, 10, -249, 346, 15, 15, 15, -15, 4.], float)
HIGH = np.array([-264, 404, 19, 15, 11, 19, -249, 397, 24, 27, 20,
                 -240, 412, 25, 23, 39, 389, 348, -192,
                 -238, 6, -216, 342, 29, 21, -226, 359, 22, 27, 55, 25, 12.], float)


def retained(base):
    """Keep the head, accepted cheek support and every held part of sculpt-152."""
    result = copy.deepcopy(base)
    result['parts'] = [p for p in result['parts']
                       if p['part'] not in ('mouth', 'nose', 'chin', 'tongue')
                       or (p['part'] == 'mouth' and p['kind'] == 'mass'
                           and p.get('op', 'add') == 'add')]
    return result


def assembly(values, detail=True, notch=None):
    """A roof, paired pads, rounded triangular button, cavity, rolled lip and chin."""
    p = dict(zip(NAMES, np.asarray(values)/1000))
    out = []

    def mass(key, center, radii, op='add', blend=.008, mirror=None, angle=0):
        q = {'part': key, 'kind': 'mass', 'op': op, 'blend': blend,
             'params': {'center': center, 'radii': radii, 'exponent': 2.,
                        'rotation': [angle, 0, 0]}}
        if mirror:
            q['mirror'] = mirror
        out.append(q)

    # Keep the original upper muzzle supports in their original union order.
    # Reauthoring these supports changed the held skin above the lower eye band.
    mass('chin', [0, p['chin_y'], p['chin_z']], [.031, p['chin_depth'], p['chin_height']],
         blend=.014)
    cx, cz, bz = p['corner_x'], p['corner_z'], p['bottom_z']
    # The front opening has round corners and a narrow U, rather than a wide D.
    half = [[0, .383], [.014, .3765], [.027, .379], [cx, cz],
            [cx*.95, cz-.010], [cx*.70, bz+.010], [cx*.35, bz+.002], [0, bz]]
    outline = half + [[-x, z] for x, z in reversed(half[1:-1])]
    out.append({'part': 'mouth', 'kind': 'stencil', 'op': 'carve', 'blend': .003,
                'params': {'plane': 'xz', 'outline': outline, 'depth': [-.34, p['cavity_back']],
                           'round': .008, 'smooth': 64}})
    # A side opening connects to the same central cavity, with a broad rounded back.
    if notch:
        out.append({'part': 'mouth', 'kind': 'grid', 'op': 'carve', 'blend': .003,
                    'params': notch})
    else:
        out.append({'part': 'mouth', 'kind': 'stencil', 'op': 'carve', 'blend': .003,
                    'params': {'plane': 'yz', 'outline': [[-.33, .374], [-.267, .374],
                        [-.242, cz-.002], [-.224, cz-.002], [-.224, .365],
                        [-.241, bz+.006], [-.33, bz-.008]],
                        'depth': [-cx-.003, cx+.003], 'round': .008, 'smooth': 48}})
    mass('mouth', [p['pad_x'], p['pad_y'], p['pad_z']],
         [p['pad_width'], p['pad_depth'], p['pad_height']], 'add-after',
         p['blend'], 'x', float(values[NAMES.index('pad_angle')]))
    mass('nose', [0, p['nose_y'], p['nose_z']],
         [p['nose_width'], p['nose_depth'], p['nose_height']*.77],
         'add-after', .004)
    mass('nose', [0, p['nose_y']-.001, p['nose_z']-.006],
         [p['nose_width']*.46, p['nose_depth']*.9, p['nose_height']], 'add-after', .005)
    lip = [[0, p['lip_y'], bz-.001], [cx*.48, p['lip_y']+.002, bz+.004],
           [cx*.80, p['lip_y']+.008, bz+.016], [cx, -.230, cz-.008],
           [cx+.010, -.213, cz+.001]]
    # Support the roll from below and behind along the entire U. The shallow
    # vertical section stays below the opening rather than filling its interior.
    support = [[q[0], q[1]+.012, q[2]-.005, .0035, 4.] for q in lip]
    support = [[-q[0]]+q[1:] for q in reversed(support[1:])] + support
    out.append({'part': 'chin', 'kind': 'sweep', 'op': 'add-after',
                'blend': .006, 'params': {'points': support, 'samples': 6, 'up': [0, 1, 0]}})
    out.append({'part': 'chin', 'kind': 'sweep', 'op': 'add-after', 'mirror': 'x',
                'blend': .006, 'params': {'points': [q+[p['lip_radius']] for q in lip], 'samples': 4}})
    mass('tongue', [0, p['tongue_y'], p['tongue_z']],
         [p['tongue_width'], p['tongue_depth'], .008], 'add-after', .006,
         angle=float(values[NAMES.index('tongue_angle')]))
    mass('tongue', [0, p['tongue_y']+.013, bz-.001], [.015, .019, .009], 'add-after', .008)
    if detail:
        nose = parts.instances({'parts': [q for q in out if q['part'] == 'nose']})
        dimple_x, dimple_z = p['nose_width']*.53, p['nose_z']-p['nose_height']*.55
        dimple_y = front_ray(nose, dimple_x, dimple_z, p['nose_y']-.035, p['nose_y']+.005)
        mass('nose', [dimple_x, dimple_y+.0008, dimple_z],
             [.0018, .0018, .0012], 'carve-after', .0006, 'x')
        mass('tongue', [0, p['tongue_y']-.010, p['tongue_z']+.006],
             [.0012, .014, .002], 'carve-after', .001,
             angle=float(values[NAMES.index('tongue_angle')]))
    return out


def front_ray(insts, x, z, near, far):
    """Find the first material crossing and refine its bracket in world meters."""
    y = np.linspace(near, far, 80)
    points = np.column_stack([np.full(len(y), x), y, np.full(len(y), z)])
    f = parts.union_at(insts, points)
    hits = np.flatnonzero(f <= 0)
    if not len(hits) or hits[0] == 0:
        raise ValueError('ray needs an exterior start and a material crossing')
    lo, hi = y[hits[0]-1], y[hits[0]]
    for _ in range(15):
        mid = (lo+hi)*.5
        if parts.union_at(insts, np.array([[x, mid, z]]))[0] <= 0:
            hi = mid
        else:
            lo = mid
    return (lo+hi)*.5


def apply(base, config):
    spec = retained(base)
    spec['parts'].extend(assembly(config['values'], notch=config.get('sideNotch')))
    if config.get('jawHinge', {}).get('grids'):
        # The moved groove is already baked in the coupled jaw field.
        spec['parts'] = [p for p in spec['parts']
                         if not (p['part'] == 'tongue' and p.get('op') == 'carve-after')]
        for tag, op in [('add', 'add-after'), ('cut', 'carve-after')]:
            spec['parts'].append({'part': 'chin', 'kind': 'grid', 'op': op, 'blend': 0.,
                                  'params': config['jawHinge']['grids'][tag]})
    return spec


def hinge_warp(degrees=5.):
    """A jaw hinge through the smile corners, fading before the pads and throat."""
    return {'kind': 'rotate', 'pivot': [0, -.224, .387], 'axis': [1, 0, 0],
            'degrees': degrees, 'region': {'box': [[-.070, .070], [-.304, -.170], [.294, .374]],
                                         'ramp': [.016, .025, .012]}}


def write_hinge(config, prefix):
    """Move retained jaw, lip, tongue, groove and cavity floor through one inverse map."""
    from recon.grid_warp import region_inverse, region_weight
    cfg = config['jawHinge']
    source = Path(cfg['sourceSpec'])
    insts = parts.instances(json.loads(source.read_text()))
    warp = hinge_warp(cfg.get('degrees', 5.))
    voxel = .0015
    origin = np.array([-.081, -.315, .282])
    axes = [np.arange(origin[k], hi+.0001, voxel) for k, hi in enumerate([.081, -.156, .390])]
    y, z = np.meshgrid(axes[1], axes[2], indexing='ij')
    shape = (len(axes[0]), *y.shape)
    add = np.full(shape, parts.BIG, np.float32)
    cut = np.full(shape, parts.BIG, np.float32)
    for i, x in enumerate(axes[0]):
        pts = np.column_stack([np.full(y.size, x), y.ravel(), z.ravel()])
        weight = region_weight(warp['region'], pts)
        active = weight > 1e-8
        if active.any():
            moved = region_inverse(warp, pts[active])
            field = parts.union_at(insts, moved)
            add[i].ravel()[active] = field
            cut[i].ravel()[active] = -field
        if i % 20 == 0:
            print('coupled jaw slice', i, '/', len(axes[0]), flush=True)
    grids = {}
    for tag, field in [('add', add), ('cut', cut)]:
        path = Path(str(prefix)+'-'+tag+'.npz')
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, origin=origin, voxel=voxel, values=field)
        grids[tag] = {'file': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                       'clip': {'center': [0, -.23, .34], 'radii': [.16, .20, .16], 'blend': 0.}}
    return {**cfg, 'warp': warp, 'grids': grids,
            'sourceSha256': hashlib.sha256(source.read_bytes()).hexdigest()}


def tapered_notch(values, points):
    """A narrow front throat with a wider rounded cavity behind the cheek cover."""
    p = dict(zip(NAMES, np.asarray(values)/1000))
    cz, bz = p['corner_z'], p['bottom_z']
    side = {'plane': 'yz', 'outline': [[-.33, .374], [-.267, .374],
        [-.242, cz-.002], [-.218, cz-.005], [-.226, .367],
        [-.246, bz+.004], [-.33, bz-.008]],
        'depth': [-.09, .09], 'round': .006, 'smooth': 80}
    t = np.clip((points[:, 1]+.242)/.022, 0, 1)
    width = .035+.045*t*t*(3-2*t)
    return parts.smax(parts.stencil.sdf(side, points), abs(points[:, 0])-width, .004)


def write_notch(config, path):
    """Sample only the clean authored solid, with exterior padding on every face."""
    origin = np.array([-.090, -.345, .318])
    voxel = .001
    axes = [np.arange(origin[k], hi+.0001, voxel) for k, hi in enumerate([.090, -.195, .402])]
    y, z = np.meshgrid(axes[1], axes[2], indexing='ij')
    field = np.empty((len(axes[0]), *y.shape), np.float32)
    for i, x in enumerate(axes[0]):
        pts = np.column_stack([np.full(y.size, x), y.ravel(), z.ravel()])
        field[i] = tapered_notch(config['values'], pts).reshape(y.shape)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, origin=origin, voxel=voxel, values=field)
    return {'file': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'clip': {'center': [0, -.27, .36], 'radii': [.18, .20, .20], 'blend': 0.}}


class CachedField:
    """Cache only immutable part distances, preserving the studio's operation order."""
    def __init__(self, spec, points, notch=None):
        self.points = np.asarray(points)
        self.notch = notch
        self.groups = [[(self.distance(i), i.blend,
                         i.coverage(self.points) if i.op == 'replace-after' else None) for i in group]
                       for group in _ordered(parts.instances(spec))]

    def distance(self, inst):
        """Match union_at's padded bounds, including its deep-interior convention."""
        lo, hi = inst.bounds()
        pad = inst.blend+.02
        near = np.all((self.points >= lo-pad) & (self.points <= hi+pad), axis=1)
        d = np.full(len(self.points), parts.BIG)
        d[near] = inst.sdf(self.points[near])
        return d

    def __call__(self, values):
        dynamic = _ordered(parts.instances({'parts': assembly(values, False, self.notch)}))
        result = np.full(len(self.points), parts.BIG)
        for k, (static, group) in enumerate(zip(self.groups, dynamic)):
            combine = parts.smax if k in (1, 3) else parts.smin
            for d, blend, coverage in static:
                result = (result*(1.-coverage)+d*coverage if k == 4
                          else combine(result, -d if k in (1, 3) else d, blend))
            for inst in group:
                d = self.distance(inst)
                if k == 4:
                    coverage = inst.coverage(self.points)
                    result = result*(1.-coverage)+d*coverage
                else:
                    result = combine(result, -d if k in (1, 3) else d, inst.blend)
        return result


def constraints(cfg):
    """Return scored surface points and explicit profile-ray groups."""
    scale = json.loads(Path(cfg['scale']).read_text())
    gray = np.asarray(Image.open(scale['side']['sheet']).convert('L'))
    z = np.linspace(.324, .425, 65)
    zs = np.interp(z, cfg['sideZModel'], cfg['sideZSheet'])
    y = silhouette_profile(gray, scale['side'], zs)
    good = np.isfinite(y)
    z, y = z[good], y[good]
    x = np.array([0, .008, .016, .024, .032, .040, .048])
    profile = np.stack(np.broadcast_arrays(x[None, :], y[:, None], z[:, None]), -1).reshape(-1, 3)
    groups = len(x)
    # Front mouth contour is authored from the visible clay opening in sheet pixels.
    front = scale['front']
    pixels = np.array([[507,548], [515,574], [527,598], [542,619], [559,631],
                       [576,635], [593,631], [610,619], [625,598], [637,574], [645,548]])
    aperture = np.column_stack([(pixels[:, 0]-front['col0'])*front['mPerPx'],
                               np.full(len(pixels), -.246),
                               (front['ground']-pixels[:, 1])*front['mPerPx']])
    # Weak depth samples avoid dark mouth air and noisy feature boundaries.
    xx, zz = np.meshgrid(np.linspace(-.044, .044, 13), np.linspace(.379, .419, 9))
    fit = json.loads(Path(cfg['frontFit']).read_text())
    depth = gaussian_filter(np.load(cfg['frontDepth']), 4.)
    dd = .5*(depth_at(depth, front, xx, zz)+depth_at(depth, front, -xx, zz))
    yy = fit['a']*dd+fit['b']+fit.get('heightBias', 0)*zz
    weakfront = np.column_stack([xx.ravel(), yy.ravel(), zz.ravel()])
    ss = scale['side']
    sy, sz = np.meshgrid(np.linspace(-.266, -.216, 9), np.linspace(.345, .405, 9))
    sf = json.loads(Path(cfg['sideFit']).read_text())
    sd = gaussian_filter(np.load(cfg['sideDepth']), 4.)
    samplez = np.interp(sz, cfg['sideZModel'], cfg['sideZSheet'])
    sx = np.clip(sf['a']*depth_at(sd, ss, sy, samplez)+sf['b'], 0, .080)
    weakside = np.column_stack([sx.ravel(), sy.ravel(), sz.ravel()])
    fg = np.asarray(Image.open(front['sheet']).convert('L'), float)
    goodfront = depth_at(fg, front, xx, zz).ravel() > 115
    weakfront = weakfront[goodfront & np.isfinite(weakfront).all(1)]
    sg = np.asarray(Image.open(ss['sheet']).convert('L'), float)
    goodside = depth_at(sg, ss, sy, samplez).ravel() > 115
    weakside = weakside[goodside & (weakside[:, 0] > .003) & np.isfinite(weakside).all(1)]
    outside = profile + [0, -.002, 0]
    inside = profile + [0, .002, 0]
    points = np.vstack([profile, outside, inside, weakfront, weakside])
    sizes = (len(z), groups, aperture[:, [0, 2]], len(weakfront), len(weakside))
    return points, sizes


def nose_residual(values):
    """Front projection of the button alone, constrained to the clay's rounded triangle."""
    pixels = np.array([[553, 514], [565, 511], [576, 510], [587, 511], [599, 514],
                       [605, 523], [598, 531], [586, 536], [581, 544], [576, 547],
                       [571, 544], [566, 536], [554, 531], [547, 523]])
    x = (pixels[:, 0]-576)*.0005226
    z = (1287-pixels[:, 1])*.0005226
    yy = np.linspace(-.306, -.244, 24)
    points = np.stack(np.broadcast_arrays(x[:, None], yy[None, :], z[:, None]), -1).reshape(-1, 3)
    insts = parts.instances({'parts': [p for p in assembly(values, False) if p['part'] == 'nose']})
    return np.min(parts.union_at(insts, points).reshape(len(x), len(yy)), axis=1)*1000


def residual(field, values, sizes, prior, regularization=.025):
    rows, group, mouth, front, side = sizes
    f = field(values)*1000
    k = rows*group
    # The material envelope is the nearest signed surface across the lateral rays.
    profile = np.min(f[:k].reshape(rows, group), axis=1)
    outer = np.minimum(np.min(f[k:2*k].reshape(rows, group), axis=1)-1, 0)
    inner = np.maximum(np.min(f[2*k:3*k].reshape(rows, group), axis=1)+1, 0)
    k *= 3
    b = f[k:k+front]; k += front
    c = f[k:k+side]
    opening = next(q['params'] for q in assembly(values, False) if q['kind'] == 'stencil')
    a = parts.stencil.polygon_sdf(parts.stencil._outline(opening), mouth)*1000
    p = dict(zip(NAMES, values))
    roles = [max(p['pad_depth']/p['pad_width']-1.45, 0)*3,
             max(p['pad_height']/p['pad_width']-1.2, 0)*3,
             max(abs(p['lip_y']-p['chin_y'])-p['chin_depth']-5, 0)*.3]
    spread = np.maximum((HIGH-LOW)*.5, 1)
    return np.concatenate([profile*2, outer, inner, a*2, nose_residual(values)*2,
                           b*.08, c*.04, roles,
                           (values-prior)/spread*regularization*10])


def scores(field, values, sizes):
    rows, group, mouth, front, side = sizes
    f = field(values)*1000
    k = rows*group
    opening = next(q['params'] for q in assembly(values, False) if q['kind'] == 'stencil')
    bands = {'registered_profile_field': np.min(f[:k].reshape(rows, group), axis=1),
             'front_aperture_outline': parts.stencil.polygon_sdf(parts.stencil._outline(opening), mouth)*1000,
             'front_nose_projection': nose_residual(values),
             'weak_front_depth_field': f[3*k:3*k+front],
             'weak_side_depth_field': f[3*k+front:]}
    return {key+'_rms_mm': float(np.sqrt(np.mean(v*v))) for key, v in bands.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--evaluations', type=int, default=100)
    ap.add_argument('--notch-out', type=Path)
    ap.add_argument('--hinge-out', type=Path)
    args = ap.parse_args()
    cfg = json.loads(args.config.read_text())
    if args.hinge_out:
        cfg['jawHinge'] = write_hinge(cfg, args.hinge_out)
        args.out.write_text(json.dumps(cfg, indent=2)+'\n')
        return
    if args.notch_out:
        cfg['sideNotch'] = write_notch(cfg, args.notch_out)
        args.out.write_text(json.dumps(cfg, indent=2)+'\n')
        return
    base = json.loads(Path(cfg['baseSpec']).read_text())
    points, sizes = constraints(cfg)
    field = CachedField(retained(base), points, cfg.get('sideNotch'))
    initial = np.array(cfg.get('values', SEED))
    print('initial', scores(field, initial, sizes), flush=True)
    # Upper supports are held source geometry. Keep the historical roof entries
    # in saved vectors, but exclude their zero-effect columns from optimization.
    active = np.array([i for i, name in enumerate(NAMES) if not name.startswith('roof_')])

    def expanded(v):
        full = initial.copy()
        full[active] = v
        return full

    result = least_squares(lambda v: residual(field, expanded(v), sizes, initial,
                           cfg.get('regularization', .025)), initial[active], bounds=(LOW[active], HIGH[active]),
                           max_nfev=args.evaluations, diff_step=.0002, ftol=.0002,
                           xtol=.0002, gtol=.0002, verbose=1)
    fitted = expanded(result.x)
    cfg.update(values=fitted.tolist(), names=list(NAMES),
               fixedParameters=[name for name in NAMES if name.startswith('roof_')],
               initialScores=scores(field, initial, sizes), scores=scores(field, fitted, sizes),
               evaluations=result.nfev, cost=float(result.cost),
               scoreMeaning='SDF residuals at constrained sheet points, not rendered ray errors.')
    args.out.write_text(json.dumps(cfg, indent=2)+'\n')
    print(json.dumps(cfg['scores']), flush=True)


if __name__ == '__main__':
    main()
