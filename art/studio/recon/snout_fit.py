"""Shape a retained muzzle with smooth, symmetric anatomical depth maps."""
import copy
import hashlib
from pathlib import Path

import numpy as np

import parts
from recon.grid_warp import smooth01


def weight(points, config):
    """Recess the cheeks beside the snout without moving its central features."""
    x, y, z = np.asarray(points).T
    a, b, c = config.get('widths', [.025, .055, .100])
    lo, full_lo, full_hi, hi = config.get('heights', [.309, .350, .402, .443])
    near, full_near, full_far, far = config.get('depths', [-.325, -.290, -.235, -.155])
    result = (smooth01((abs(x)-a)/(b-a))*smooth01((c-abs(x))/(c-b))
            *smooth01((z-lo)/(full_lo-lo))*smooth01((hi-z)/(hi-full_hi))
            *smooth01((y-near)/(full_near-near))*smooth01((far-y)/(far-full_far)))
    if config.get('protectEyes'):
        # Keep the full socket and lid band rather than just the separate eyeball.
        eye = np.sqrt(((abs(x)-.049)/.040)**2+((z-.440)/.045)**2)
        result *= smooth01((eye-1.)/config.get('eyeFade', .30))
    return result


def forward(points, config):
    result = np.array(points, dtype=float, copy=True)
    result[:, 1] += config['recession']*weight(points, config)
    return result


def inverse(points, config):
    """Invert the depth map while leaving x, height and gaze unchanged."""
    target = np.asarray(points)
    result = target.copy()
    if not config['recession']:
        return result
    for _ in range(45):
        result[:, 1] -= .8*(forward(result, config)[:, 1]-target[:, 1])
    return result


def prepared_source(source, config):
    """Move the tongue and its groove as one authored anatomical group."""
    result = copy.deepcopy(source)
    for part in result['parts']:
        if part['part'] == 'tongue':
            part['params']['center'][2] += config.get('tongueRaise', 0.)
            part['params']['radii'][0] *= config.get('tongueWidth', 1.)
        if (config.get('lipSupportAspect') and part['part'] == 'chin'
                and part['kind'] == 'sweep' and not part.get('mirror')):
            for point in part['params']['points']:
                point[4] = config['lipSupportAspect']
    if 'tongueAngle' in config:
        from parts.common import euler_matrix
        tongue = next(p for p in result['parts']
                      if p['part'] == 'tongue' and p.get('op') == 'add-after')
        params = tongue['params']
        center = np.asarray(params['center'])
        old_rotation = euler_matrix(params.get('rotation', [0, 0, 0]))
        new_rotation = euler_matrix([config['tongueAngle'], 0, 0])
        factor = config['tongueThickness']/params['radii'][2]
        for part in result['parts']:
            if part['part'] == 'tongue' and part.get('op') == 'carve-after':
                local = (np.asarray(part['params']['center'])-center)@old_rotation
                local[2] *= factor
                part['params']['center'] = (center+local@new_rotation.T).tolist()
                part['params']['rotation'] = [config['tongueAngle'], 0, 0]
        params['rotation'] = [config['tongueAngle'], 0, 0]
        params['radii'][2] = config['tongueThickness']
    return result


def aperture_params(source):
    """The accepted front U, extended only in depth to contain oral wall roots."""
    aperture = next(p for p in source['parts'] if p['part'] == 'mouth'
                    and p['kind'] == 'stencil' and p.get('op') == 'carve'
                    and p['params']['plane'] == 'xz')
    params = copy.deepcopy(aperture['params'])
    params['depth'] = [-1., 1.]
    return params


def tongue_front(points, source):
    """Frontmost tongue material for each projected point, or minus infinity outside it."""
    from parts.common import euler_matrix
    result = np.full(len(points), -np.inf)
    for part in source['parts']:
        if part['part'] != 'tongue' or part.get('op') != 'add-after':
            continue
        params = part['params']
        center, radii = np.asarray(params['center']), np.asarray(params['radii'])
        rotation = euler_matrix(params.get('rotation', [0, 0, 0]))
        q = points-center
        q[:, 1] = 0.
        q = q@rotation/radii
        direction = rotation[1]/radii
        a = np.dot(direction, direction)
        b = 2.*(q@direction)
        c = np.sum(q*q, axis=1)-1.
        discriminant = b*b-4*a*c
        hit = discriminant >= 0
        front = center[1]+(-b[hit]-np.sqrt(discriminant[hit]))/(2*a)
        # The nearest material is the smallest y among projected tongue parts.
        previous = result[hit]
        result[hit] = np.where(np.isfinite(previous), np.minimum(previous, front), front)
    return result


def wall_query(points, config):
    """Flare the oral walls toward the rim at the front, keeping their roots recessed."""
    result = np.array(points, copy=True)
    shift = config.get('wallFlare', 0.)*smooth01((-.225-result[:, 1])/.035)
    result[:, 0] = np.sign(result[:, 0])*np.maximum(abs(result[:, 0])-shift, 0.)
    return result


def backing_field(points, source):
    """Fill behind the side lip into the cheek instead of bridging an open side tunnel."""
    x, y, z = points.T
    lip = np.interp(z, [.342, .347, .359, .379, .388],
                    [-.250, -.248, -.242, -.230, -.213])
    front = lip+.004+.030*smooth01((abs(x)-.030)/.025)
    distance = np.maximum.reduce([.018-abs(x), abs(x)-.052, front-y,
                                  y+.160, .340-z, z-.392])
    return np.maximum(distance, tongue_front(points, source)+.002-y)


def write_grids(source, config, prefix):
    """Sample the moved complete field, keeping original material at patch margins."""
    prepared = prepared_source(source, config)
    insts = parts.instances(prepared)
    walls = parts.instances({'parts': config.get('innerWalls', [])})
    aperture = aperture_params(source) if walls else None
    voxel = .0015
    origin = np.array([-.108, -.330, .300])
    axes = [np.arange(origin[k], high+.0001, voxel)
            for k, high in enumerate([.108, -.126, .453])]
    y, z = np.meshgrid(axes[1], axes[2], indexing='ij')
    shape = (len(axes[0]), *y.shape)
    add = np.full(shape, parts.BIG, np.float32)
    cut = add.copy()
    for i, x in enumerate(axes[0]):
        points = np.column_stack([np.full(y.size, x), y.ravel(), z.ravel()])
        active = np.zeros(len(points), dtype=bool)
        if config['recession']:
            active = weight(points, config) > 1e-9
            # The moved support extends rearward beyond the source support.
            active |= weight(inverse(points, config), config) > 1e-9
        if (config.get('tongueRaise') or config.get('tongueWidth', 1.) != 1.
                or 'tongueAngle' in config or walls):
            active |= ((abs(points[:, 0]) < .034) & (points[:, 1] > -.280)
                       & (points[:, 1] < -.185) & (points[:, 2] > .316)
                       & (points[:, 2] < .386))
        if config.get('lipSupportAspect'):
            active |= ((abs(points[:, 0]) < .058) & (points[:, 1] > -.280)
                       & (points[:, 1] < -.180) & (points[:, 2] > .316)
                       & (points[:, 2] < .398))
        for wall in walls:
            active |= wall.sdf(wall_query(points, config)) < .010
        if config.get('oralBacking'):
            active |= backing_field(points, prepared) < .010
        if active.any():
            field = parts.union_at(insts, inverse(points[active], config))
            for wall in walls:
                distance = parts.smax(wall.sdf(wall_query(points[active], config)),
                                     parts.stencil.sdf(aperture, points[active]), .001)
                if config.get('preserveTongueFront'):
                    distance = np.maximum(distance, tongue_front(points[active], prepared)
                                          +.001-points[active, 1])
                field = parts.smin(field, distance, wall.blend)
            if config.get('oralBacking'):
                field = parts.smin(field, backing_field(points[active], prepared), .002)
            add[i].ravel()[active] = field
            cut[i].ravel()[active] = -field
        if i % 30 == 0:
            print('snout slice', i, '/', len(axes[0]), flush=True)
    grids = {}
    for tag, values in [('add', add), ('cut', cut)]:
        path = Path(str(prefix)+'-'+tag+'.npz')
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, origin=origin, voxel=voxel, values=values)
        grids[tag] = {'file': path.as_posix(),
                       'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                       'clip': {'center': [0, -.235, .3765],
                                'radii': [.20, .22, .20], 'blend': 0.}}
    result = {**config, 'grids': grids}
    if config.get('sourceSpec'):
        result['sourceSha256'] = hashlib.sha256(Path(config['sourceSpec']).read_bytes()).hexdigest()
    return result


def apply(source, config):
    result = copy.deepcopy(source)
    result['oralReview'] = copy.deepcopy(config)
    if (config.get('tongueRaise') or config.get('tongueWidth', 1.) != 1.
            or 'tongueAngle' in config or config.get('innerWalls')):
        # The moved groove is already baked into the complete sampled tongue.
        result['parts'] = [p for p in result['parts']
                           if not (p['part'] == 'tongue' and p.get('op') == 'carve-after')]
    for tag, op in [('add', 'add-after'), ('cut', 'carve-after')]:
        result['parts'].append({'part': 'mouth', 'kind': 'grid', 'op': op,
                                'blend': 0., 'params': config['grids'][tag]})
    return result
