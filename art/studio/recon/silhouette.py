"""Orthographic head outline and clipped volume gates, in world meters."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, distance_transform_edt


def clip_triangles(points, faces, axis, bound, keep_below=True):
    """Clip oriented triangles to a halfspace without changing winding."""
    tris = np.asarray(points)[np.asarray(faces)]
    inside = tris[:, :, axis] <= bound if keep_below else tris[:, :, axis] >= bound
    result = [tris[inside.all(axis=1)]]
    partial = tris[inside.any(axis=1) & ~inside.all(axis=1)]
    cut = []
    for tri in partial:
        poly = []
        for a, b in zip(tri, np.roll(tri, -1, axis=0)):
            ia = a[axis] <= bound if keep_below else a[axis] >= bound
            ib = b[axis] <= bound if keep_below else b[axis] >= bound
            if ia:
                poly.append(a)
            if ia != ib:
                q = a + (b-a)*((bound-a[axis])/(b[axis]-a[axis]))
                q[axis] = bound
                poly.append(q)
        for i in range(1, len(poly)-1):
            cut.append([poly[0], poly[i], poly[i+1]])
    if cut:
        result.append(np.asarray(cut))
    return np.concatenate(result)


def head_triangles(points, faces, eye_z=.4358251070891219, floor_z=.305, rear_y=-.080):
    """The same fixed head slab is used for every candidate and baseline."""
    tris = clip_triangles(points, faces, 2, eye_z)
    tris = clip_triangles(tris.reshape(-1, 3), np.arange(tris.size//3).reshape(-1, 3), 2, floor_z, False)
    return clip_triangles(tris.reshape(-1, 3), np.arange(tris.size//3).reshape(-1, 3), 1, rear_y)


def clipped_volume(tris, eye_z=.4358251070891219, floor_z=.305, rear_y=-.080):
    """Close the slab analytically, including concave cuts and multiple loops.

    The tetrahedron origin lies on the floor and rear planes, so their caps
    contribute zero. Reversed top boundary edges form the remaining cap.
    Missing top/rear intersection segments are collinear with the cap center.
    """
    origin = np.array([0., rear_y, floor_z])
    t = np.asarray(tris)-origin
    volume = np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum()/6
    cap = np.array([0., 0., eye_z-floor_z])
    for i in range(3):
        a, b = t[:, i], t[:, (i+1)%3]
        top = (abs(a[:, 2]-cap[2]) < 1e-10) & (abs(b[:, 2]-cap[2]) < 1e-10)
        volume += float((np.cross(b[top], a[top])@cap).sum()/6) if top.any() else 0.
    return abs(float(volume))


def camera_basis(camera):
    forward = -np.array(camera['offset'], float)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1.])
    right /= np.linalg.norm(right)
    return right, np.cross(right, forward)


def outline_triangles(points, faces, floor_z=.305, rear_y=-.080):
    """Complete head surface, with no world-eye-plane clipping."""
    tris = clip_triangles(points, faces, 2, floor_z, False)
    return clip_triangles(tris.reshape(-1, 3), np.arange(tris.size//3).reshape(-1, 3), 1, rear_y)


def below_projected_eye(mask, camera, eye=(0., -.20830441206343112, .4358251070891219)):
    """Measure the actual projected outline below the board's eye-center line."""
    _, up = camera_basis(camera)
    row = mask.shape[0]/2-(np.asarray(eye)-camera['target'])@up*mask.shape[0]/camera['orthoScale']
    result = mask.copy();result[:int(np.ceil(row))] = False
    return result


def projected_mask(tris, camera, pitch_mm=.1):
    resolution = int(np.ceil(camera['orthoScale']*1000/pitch_mm))
    scale = resolution/camera['orthoScale']
    right, up = camera_basis(camera)
    rel = tris-np.asarray(camera['target'])
    xy = np.stack([resolution/2+rel@right*scale, resolution/2-rel@up*scale], axis=-1)
    image = Image.new('1', (resolution, resolution))
    draw = ImageDraw.Draw(image)
    for tri in xy:
        draw.polygon([tuple(q) for q in tri], fill=1)
    return np.asarray(image, bool), camera['orthoScale']*1000/resolution


def compare_masks(baseline, candidate, pitch_mm):
    if baseline.shape != candidate.shape or not baseline.any() or not candidate.any():
        raise ValueError('Nonempty masks on the same camera lattice are required')
    boundary = candidate & ~binary_erosion(candidate)
    outside = boundary & ~baseline
    distance = distance_transform_edt(~baseline)
    maximum = float(distance[outside].max()*pitch_mm) if outside.any() else 0.
    margin = float(2*np.sqrt(2)*pitch_mm)
    upper = float(maximum+margin)
    area = (float(candidate.sum())/float(baseline.sum())-1)*100
    return dict(maximumOutwardMm=maximum, conservativeOutwardUpperMm=upper,
                areaChangePercent=area, baselineAreaMm2=float(baseline.sum()*pitch_mm**2),
                candidateAreaMm2=float(candidate.sum()*pitch_mm**2),
                pitchMm=pitch_mm, rasterMarginMm=margin, outwardPass=upper <= .5)
