"""Radius-driven eye previews with fixed gaze and physical color boundaries."""
import math

import numpy as np


def definition(center, gaze, reference_radius, radius, keep_front=True):
    """Keep the forward pole fixed by retreating the center along the gaze."""
    if min(reference_radius, radius) <= 0:
        raise ValueError('Eye radii must be positive')
    gaze = np.asarray(gaze, float)
    if gaze.shape != (3,) or np.linalg.norm(gaze) < 1e-12:
        raise ValueError('Eye gaze must be a nonzero three-vector')
    gaze = gaze/np.linalg.norm(gaze)
    center = np.asarray(center, float)
    moved = center-gaze*(radius-reference_radius) if keep_front else center.copy()
    return {'center': moved.tolist(), 'gaze': gaze.tolist(), 'radius': radius,
            'referenceRadius': reference_radius, 'keepFront': keep_front}


def color_stops(shade):
    """Convert every original angular transition to a fixed projected radius.

    Preserving r*sin(theta), including the soft transitions, preserves physical
    pupil and iris diameters in the plane perpendicular to the gaze.
    """
    p, i, r = [shade.get(k, v)/90 for k, v in
               [('pupilDeg', 30.), ('irisDeg', 58.), ('rimDeg', 66.)]]
    stops = [p, p+.035, i, min(i+.04, r), r+.01, r+.05]
    if 'referenceRadius' in shade:
        reference, radius = shade['referenceRadius'], shade['radius']
        if min(reference, radius) <= 0 or radius < reference:
            raise ValueError('Physical color boundaries require a ball at least as large as the reference')
        stops = [math.asin(reference/radius*math.sin(s*math.pi/2))*2/math.pi for s in stops]
    return stops


def resize_socket_vertices(points, original_center, eye):
    """Resize only the socket on a continuous native mesh, with a held face.

    The contact follows a radius homothety. A broad smooth taper leaves remote
    face vertices exact, including the brow, nose, mouth and outer cheek. This
    is a preview deformation, not a regenerated CSG or animation proof.
    """
    from recon.grid_warp import smooth01
    points = np.asarray(points, float)
    folded = points.copy(); folded[:, 0] = abs(folded[:, 0])
    center = np.asarray(original_center, float)
    relative = folded-center
    distance = np.linalg.norm(relative, axis=1)-eye['referenceRadius']
    weight = smooth01((.025-distance)/.021)
    weight *= smooth01((.473-folded[:, 2])/.023)
    weight *= smooth01((folded[:, 2]-.395)/.015)
    weight *= smooth01((folded[:, 0]-.012)/.013)
    weight *= smooth01((folded[:, 1]+.270)/.010)
    weight *= smooth01((-.170-folded[:, 1])/.040)
    target = np.asarray(eye['center'])+relative*(eye['radius']/eye['referenceRadius'])
    result = folded+(target-folded)*weight[:, None]
    result[:, 0] *= np.where(points[:, 0] < 0., -1., 1.)
    result[weight == 0.] = points[weight == 0.]
    return result, weight
