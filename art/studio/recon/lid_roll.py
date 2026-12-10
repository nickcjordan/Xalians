"""Surface-frame lid sections with a full inner lip and a tapered outer flank."""
import json
from functools import lru_cache

import numpy as np

try:
    from scipy.spatial import cKDTree
except ImportError:
    cKDTree = None

from parts.common import smax


@lru_cache(maxsize=24)
def _contour(key):
    data = json.loads(key)
    center = np.asarray(data['center'])
    points = np.asarray([p['p'] for p in data['points']])-center
    directions = points/np.linalg.norm(points, axis=1)[:, None]
    return directions, cKDTree(directions) if cKDTree is not None else None


def coordinates(points, center, contour, reference_radius):
    """Nearest spherical section: outward arc distance, radius, and section ID.

    The section frame follows the eye surface, rather than the camera or world
    up vector. Linear segments are projected back onto the sphere.
    """
    directions, tree = _contour(json.dumps(dict(center=list(center), points=contour), sort_keys=True))
    relative = np.asarray(points)-center
    radius = np.linalg.norm(relative, axis=-1)
    unit = relative/np.maximum(radius[..., None], 1e-12)
    shape = radius.shape
    unit = unit.reshape(-1, 3)
    if tree is not None:
        _, nearest = tree.query(unit)
    else:
        nearest = np.empty(len(unit), int)
        for start in range(0, len(unit), 4096):
            nearest[start:start+4096] = np.argmax(unit[start:start+4096]@directions.T, axis=1)
    best = np.full(len(unit), np.inf)
    base = np.empty_like(unit)
    tangent = np.empty_like(unit)
    section = np.empty(len(unit))
    for delta in (-1, 0):
        idx = (nearest+delta) % len(directions)
        a = directions[idx]
        edge = directions[(idx+1) % len(directions)]-a
        t = np.clip(np.sum((unit-a)*edge, axis=1)/np.sum(edge*edge, axis=1), 0., 1.)
        p = a+t[:, None]*edge
        distance = np.sum((unit-p)**2, axis=1)
        take = distance < best
        best[take] = distance[take]
        base[take] = p[take]
        tangent[take] = edge[take]
        section[take] = idx[take]+t[take]
    base /= np.linalg.norm(base, axis=1)[:, None]
    outward = np.cross(tangent, base)
    outward /= np.linalg.norm(outward, axis=1)[:, None]
    arc = np.arctan2(np.sum(unit*outward, axis=1), np.sum(unit*base, axis=1))*reference_radius
    return arc.reshape(shape), radius, section.reshape(shape)


def roof(arc, profile):
    """Rounded inner face, low outer flank with a zero-slope buried tail."""
    inner, outer = profile['innerWidth'], profile['outerWidth']
    inside = np.sqrt(np.maximum(0., 1.-(arc/inner)**2))
    if profile.get('innerRamp'):
        inside = np.sin(np.clip((arc+inner)/inner, 0., 1.)*np.pi*.5)**3
    outside = np.cos(np.clip(arc/outer, 0., 1.)*np.pi*.5)**2
    return profile['height']*np.where(arc < 0., inside, outside)


def tube_distance(arc, radius, reference, tube):
    """Euclidean sphere-to-spine distance, retaining the legacy contact edge."""
    spine_radius = reference+tube
    squared = (radius-spine_radius)**2+4*radius*spine_radius*np.sin(arc/reference*.5)**2
    return np.sqrt(np.maximum(squared, 0.))-tube


def field(params, points):
    """Closed roll solid, split only after sampling the common periodic frame."""
    profile = params['surfaceRoll']
    reference = params['radius']+params['clearance']
    arc, radius, section = coordinates(points, params['center'], params['sharedRim'], reference)
    arc = arc-profile.get('offset', 0.)
    side = np.maximum(-profile['innerWidth']-arc, arc-profile['outerWidth'])
    distance = smax(radius-reference-roof(arc, profile), reference-radius, .0001)
    distance = smax(distance, side, .0001)
    # The half solids have identical section frames at the two corner planes.
    # A small overlap keeps extraction from opening a crack at the shared pole.
    n = len(params['sharedRim'])
    phi = section*2*np.pi/n
    hemisphere = -np.sin(phi) if params['upper'] else np.sin(phi)
    return smax(distance, hemisphere*reference-.00025, .0001)
