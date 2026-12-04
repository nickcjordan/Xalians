"""Tangent skin loft from a fixed spherical aperture to the retained face."""
import numpy as np
from scipy.spatial import cKDTree

from recon.eye_surround import frame, opening_latitude
from recon.grid_warp import smooth01


def build_loft(spec, config):
    import parts
    retained = []
    for part in spec['parts']:
        if not part.get('separate') and part['part'] in ('eyes', 'lids'):
            continue
        if (part['part'] == 'head' and part.get('op') in ('carve', 'carve-after')
                and part['params'].get('center') == config['eyeCenter']):
            continue
        retained.append(part)
    insts = parts.instances(dict(parts=retained))
    center = np.asarray(config['eyeCenter'])
    h, f = frame(config); up = np.array([0., 0., 1.])
    # Equal angular steps keep both spherical canthi resolved.
    lateral_end = (config['ellipseWindow']['lateralEnd'] if config.get('ellipseWindow') else
                   config['lateralRound'][1] if config.get('lateralRound') else 1.)
    end = np.arcsin(lateral_end)
    u = np.linspace(-np.pi/2, end, 161)
    directions = []
    for upper, us in [(True, u), (False, u[-2:0:-1])]:
        q = np.sin(us); beta = opening_latitude(q, config, upper)*(1. if upper else -1.)
        directions.append(q[:, None]*h+np.cos(us)[:, None]*(np.cos(beta)[:, None]*f+np.sin(beta)[:, None]*up))
    directions = np.concatenate(directions)
    inner = center+directions*config['skinRadius']
    uv = np.c_[(inner-center)@h, (inner-center)@up]
    radial = uv/np.maximum(np.linalg.norm(uv, axis=1)[:, None], 1e-9)

    def attach(width):
        outer_uv = uv+radial*width[:, None]
        ray_base = center+outer_uv[:, 0, None]*h+outer_uv[:, 1, None]*up
        ts = np.linspace(.080, -.100, 181)
        points = ray_base[:, None, :]+ts[None, :, None]*f
        values = parts.union_at(insts, points.reshape(-1, 3)).reshape(len(inner), -1)
        occupied = values < 0.
        valid = occupied.any(1)
        index = occupied.argmax(1)
        low = ts[np.minimum(index, len(ts)-1)]
        high = ts[np.maximum(index-1, 0)]
        for _ in range(10):
            mid = (low+high)*.5
            occupied_mid = parts.union_at(insts, ray_base+mid[:, None]*f) < 0.
            low = np.where(occupied_mid, mid, low)
            high = np.where(occupied_mid, high, mid)
        return ray_base+((low+high)*.5)[:, None]*f, valid

    available = np.maximum(.006, config.get('loftMaximumUV', .070)-np.linalg.norm(uv, axis=1))
    width = np.minimum(available, config.get('loftWidth', .030))
    outer, valid = attach(width)
    for _ in range(5):
        width = np.where(valid, width, width*.65)
        outer, valid = attach(width)
    if not valid.all():
        raise ValueError('Loft cannot find native attachment at '+str(np.flatnonzero(~valid).tolist()))
    # Larger surface drops receive broader transitions where native skin exists.
    drop = np.linalg.norm(outer-inner, axis=1)
    desired = np.minimum(available, np.minimum(config.get('loftMaximumWidth', .055), np.maximum(width, drop*1.5)))
    wider, wider_valid = attach(desired)
    outer = np.where(wider_valid[:, None], wider, outer)
    width = np.where(wider_valid, desired, width)
    normal = np.column_stack([(parts.union_at(insts, outer+np.eye(3)[axis]*.0004)
                                -parts.union_at(insts, outer-np.eye(3)[axis]*.0004))/.0008
                               for axis in range(3)])
    normal /= np.maximum(np.linalg.norm(normal, axis=1)[:, None], 1e-12)
    displacement = outer-inner
    tangent_in = displacement-directions*np.sum(displacement*directions, axis=1)[:, None]
    lower = smooth01((-directions[:, 2]-.05)/.35)
    # The supporting cheek approaches the rounded lid from below. Extending
    # the globe tangent forward at its underside would turn it into a flange.
    tangent_in = tangent_in*(1.-lower[:, None])+displacement*lower[:, None]
    tangent_out = -displacement-normal*np.sum(-displacement*normal, axis=1)[:, None]
    tangent_in /= np.maximum(np.linalg.norm(tangent_in, axis=1)[:, None], 1e-12)
    tangent_out /= np.maximum(np.linalg.norm(tangent_out, axis=1)[:, None], 1e-12)
    length = np.linalg.norm(displacement, axis=1)*config.get('loftHandle', .36)
    a = inner+tangent_in*length[:, None]
    b = outer+tangent_out*length[:, None]
    t = np.linspace(0., 1., 97)[None, :, None]
    surface = (1-t)**3*inner[:, None]+3*(1-t)**2*t*a[:, None]+3*(1-t)*t*t*b[:, None]+t**3*outer[:, None]
    ds = (3*(1-t)**2*(a-inner)[:, None]+6*(1-t)*t*(b-a)[:, None]+3*t*t*(outer-b)[:, None])
    dp = np.roll(surface, -1, axis=0)-np.roll(surface, 1, axis=0)
    normals = np.cross(dp, ds)
    normals /= np.maximum(np.linalg.norm(normals, axis=2)[:, :, None], 1e-12)
    orientation = np.sum(normals[:, 0]*directions, axis=1)
    normals *= np.where(orientation >= 0., 1., -1.)[:, None, None]
    # Close the visible edge down to the radial clearance surface. This wall
    # provides the opening sign without an unbounded cone recutting the cheek.
    s = np.linspace(config['skinInnerRadius'], config['skinRadius'], 9)
    wall = center+directions[:, None]*s[None, :, None]
    edge = np.roll(inner, -1, axis=0)-np.roll(inner, 1, axis=0)
    wall_normals = np.cross(edge, directions)
    wall_normals /= np.maximum(np.linalg.norm(wall_normals, axis=1)[:, None], 1e-12)
    into = f-directions*np.sum(directions*f, axis=1)[:, None]
    wall_normals *= np.where(np.sum(wall_normals*into, axis=1) >= 0., 1., -1.)[:, None]
    back_inner = center+directions*config['skinInnerRadius']
    back_outer = outer-f*.120
    back_t = np.linspace(0., 1., 129)[None, :, None]
    rear = back_inner[:, None]*(1-back_t)+back_outer[:, None]*back_t
    side_t = np.linspace(0., 1., 81)[None, :, None]
    sides = outer[:, None]*(1-side_t)+back_outer[:, None]*side_t
    points = np.concatenate([surface.reshape(-1, 3), wall.reshape(-1, 3), rear.reshape(-1, 3), sides.reshape(-1, 3)])
    nrms = np.concatenate([normals.reshape(-1, 3), np.repeat(wall_normals, len(s), axis=0)])
    outer_uv = np.c_[(outer-center)@h, (outer-center)@up]
    angles = np.arctan2(outer_uv[:, 1], outer_uv[:, 0]); order = np.argsort(angles)
    count, rings = surface.shape[:2]
    vertices = np.concatenate([surface.reshape(-1, 3), back_inner, back_outer])
    faces = []
    def quad(a, b, c, d):
        faces.extend([(a, b, c), (a, c, d)])
    for i in range(count):
        next_i = (i+1)%count
        for j in range(rings-1):
            quad(i*rings+j, next_i*rings+j, next_i*rings+j+1, i*rings+j+1)
        bi, bn = count*rings+i, count*rings+next_i
        bo, bon = count*rings+count+i, count*rings+count+next_i
        quad(bi, bo, bon, bn)
        quad(i*rings, bi, bn, next_i*rings)
        quad(i*rings+rings-1, next_i*rings+rings-1, bon, bo)
    return dict(tree=cKDTree(points), rimTree=cKDTree(inner), points=points, normalPoints=points[:len(nrms)], normals=nrms, inner=inner, outer=outer,
                vertices=vertices, faces=np.asarray(faces, int),
                widths=width, frame=(h, f), center=center,
                outerAngles=angles[order], outerRadii=np.linalg.norm(outer_uv, axis=1)[order],
                uvTree=cKDTree(np.c_[(outer-center)@h, (outer-center)@up]))


def voxel_inside(loft, origin, shape, voxel):
    """Parity scan conversion of the closed loft, with no nearest-normal sign guess."""
    triangles = loft['vertices'][loft['faces']]
    events = np.zeros((shape[0]+1, shape[1], shape[2]), np.uint16)
    # A tiny common offset avoids rays lying on a tessellation edge.
    ys = origin[1]+np.arange(shape[1])*voxel+voxel*1.173e-5
    zs = origin[2]+np.arange(shape[2])*voxel+voxel*1.927e-5
    for tri in triangles:
        a, b, c = tri
        determinant = (b[2]-c[2])*(a[1]-c[1])+(c[1]-b[1])*(a[2]-c[2])
        if abs(determinant) < 1e-16:
            continue
        j0, j1 = np.searchsorted(ys, [tri[:, 1].min(), tri[:, 1].max()], side='left')
        k0, k1 = np.searchsorted(zs, [tri[:, 2].min(), tri[:, 2].max()], side='left')
        if j1 <= j0 or k1 <= k0:
            continue
        jj, kk = np.meshgrid(np.arange(j0, j1), np.arange(k0, k1), indexing='ij')
        yy, zz = ys[jj], zs[kk]
        u = ((b[2]-c[2])*(yy-c[1])+(c[1]-b[1])*(zz-c[2]))/determinant
        v = ((c[2]-a[2])*(yy-c[1])+(a[1]-c[1])*(zz-c[2]))/determinant
        active = (u >= 0.) & (v >= 0.) & (u+v < 1.)
        if not active.any():
            continue
        xx = u[active]*a[0]+v[active]*b[0]+(1-u[active]-v[active])*c[0]
        ii = np.clip(np.ceil((xx-origin[0])/voxel).astype(int), 0, shape[0])
        np.add.at(events, (ii, jj[active], kk[active]), 1)
    loft['origin'], loft['voxel'] = origin, voxel
    loft['inside'] = (np.cumsum(events, axis=0)[:shape[0]]%2).astype(bool)


def sample_loft(loft, points, native, config):
    p = np.asarray(points).copy(); p[:, 0] = abs(p[:, 0])
    indices = np.rint((p-loft['origin'])/loft['voxel']).astype(int)
    if 'distanceGrid' in loft:
        distance = loft['distanceGrid'][tuple(indices.T)]
    else:
        distance, _ = loft['tree'].query(p, workers=-1)
    inside = loft['inside'][tuple(indices.T)]
    signed = distance*np.where(inside, -1., 1.)
    relative = p-loft['center']; radius = np.linalg.norm(relative, axis=1)
    # Native interior behind the eye joins the loft and closes its hidden back.
    from parts.common import smin, smax
    back = smax(native, relative@loft['frame'][1]+.025, .008)
    signed = smin(signed, back, .006)
    signed = smax(signed, config['skinInnerRadius']-radius, .0003)
    return signed
