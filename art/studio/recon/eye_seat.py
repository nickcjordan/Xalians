"""Stationary-face orbital experiments and mirrored independent eye translation."""
import copy
import numpy as np
from scipy.ndimage import label
from recon.grid_warp import smooth01
from parts.common import smax, smin


def translate_eyes(spec, offset, move_cuts=True):
    """Move only analytic eye cuts, balls and separate lids, never a skin grid."""
    result = copy.deepcopy(spec)
    offset = np.asarray(offset, float)
    old = np.asarray(next(p for p in spec['parts'] if p.get('name') == 'eye-left')['params']['center'])
    for p in result['parts']:
        orbital = bool(p.get('separate')) and p['part'] in ('eyes', 'lids')
        orbital |= move_cuts and p['part'] == 'eyes' and not p.get('separate')
        orbital |= move_cuts and p['part'] == 'head' and p.get('op') == 'carve' and p['params'].get('center') == old.tolist()
        if not orbital:
            continue
        for key in ('center',):
            if key in p['params']:
                p['params'][key] = (np.asarray(p['params'][key])+offset).tolist()
        for point in p['params'].get('rim', []):
            point['p'] = (np.asarray(point['p'])+offset).tolist()
        if 'pivot' in p:
            p['pivot'] = (np.asarray(p['pivot'])+offset).tolist()
    if 'eyelids' in result:
        result['eyelids']['eyeCenter'] = (old+offset).tolist()
        for lid in result['eyelids']['rig']['lids']:
            side = 1. if lid['pivot'][0] > 0 else -1.
            lid['pivot'] = (np.asarray(lid['pivot'])+offset*[side, 1, 1]).tolist()
    return result


def tuck_lids(spec, degrees):
    """Tuck the open lips posteriorly while retaining the exact closed pose."""
    from recon.eyelids import rotate_lid
    result = copy.deepcopy(spec)
    for p in result['parts']:
        if not (p.get('separate') and p['kind'] == 'eyelid'): continue
        params = p['params']; delta = degrees if params['upper'] else -degrees
        for row in params['profile']: row[1] += np.radians(delta)
        axis = params.get('axis', [1., 0., 0.])
        rim = np.asarray([point['p'] for point in params['rim']])
        rim = rotate_lid(rim, params['center'], axis, -delta)
        for point, position in zip(params['rim'], rim): point['p'] = position.tolist()
    for lid in result['eyelids']['rig']['lids']:
        lid['closedDegrees'] += degrees if 'upper' in lid['object'] else -degrees
    result['eyelids']['rig']['seatOpenTuckDegrees'] = degrees
    return result


def taper_lid_poles(spec):
    """Bury the oversized rounded ends while retaining the central moving lip."""
    result = copy.deepcopy(spec)
    for p in result['parts']:
        if not (p.get('separate') and p['kind'] == 'eyelid'): continue
        params = p['params']; c = np.asarray(params['center']); radius = params['radius']
        axis = np.asarray(params.get('axis', [1., 0., 0.]))
        for point in params['rim']:
            rel = np.asarray(point['p'])-c; length = np.linalg.norm(rel)
            q = abs(rel@axis/max(length, 1e-12))
            weight = float(smooth01((q-.68)/.22))
            tube = point['r']+( .0008-point['r'])*weight
            target = radius+params['clearance']+tube
            point['p'] = (c+rel*(1.+(target/max(length, 1e-12)-1.)*weight)).tolist()
            point['r'] = tube
        full = radius+params['clearance']+params['thickness']
        params['outerProfile'] = dict(q=[-1., -.90, -.68, .68, .90, 1.],
            offset=[0., params['lengthRadians']], radii=[
                [radius+.0018]*2, [radius+.0018]*2, [full]*2,
                [full]*2, [radius+.0018]*2, [radius+.0018]*2])
    return result


def orbit_weight(points, center):
    """Smooth curved local support with exact remote and brow holds."""
    p = np.asarray(points).copy()
    p[..., 0] = abs(p[..., 0])
    d = np.sqrt(((p[..., 0]-center[0])/.064)**2+((p[..., 2]-center[2])/.060)**2)
    w = smooth01((1.-d)/.28)
    w *= smooth01((p[..., 2]-.393)/.012)*smooth01((.477-p[..., 2])/.012)
    w *= smooth01((p[..., 0]-.004)/.014)
    w *= smooth01((p[..., 1]+.285)/.012)*smooth01((-.132-p[..., 1])/.015)
    return w


def face_back(native, points, center, gaze, radius):
    """Retract medial and lower orbital skin behind the front tangent."""
    p = points.copy(); p[..., 0] = abs(p[..., 0])
    rel = p-np.asarray(center)
    gaze = np.asarray(gaze)/np.linalg.norm(gaze)
    cap = rel@gaze-(radius-.003)
    lower = smooth01((center[2]+.008-p[..., 2])/.018)
    medial = smooth01((center[0]+.008-p[..., 0])/.025)
    weight = orbit_weight(points, center)*(1.-(1.-lower)*(1.-medial))
    target = smax(native, cap, .008)
    return native+(target-native)*weight, weight


def convex_face(native, points, center, mode='fill'):
    """An eyeless convex patch; the opaque ball defines its own intersection."""
    p = points.copy(); p[..., 0] = abs(p[..., 0])
    # One fair face patch, not a translated socket. No ball subtraction occurs.
    q = (p-np.array([0., -.151, .439]))/np.array([.122, .083, .079])
    surface = (np.linalg.norm(q, axis=-1)-1.)*.079
    weight = orbit_weight(points, center)
    if mode == 'rear-shell':
        rel = p-np.asarray(center)
        ball = np.linalg.norm(rel, axis=-1)
        # The rear spherical shoulder joins a fair face behind the visible ball.
        # Its front terminates inside the ball, so it cannot expose a cup wall.
        shoulder = smax(ball-.0405, -(p[..., 1]-center[1])-.013, .005)
        surface = smin(surface, shoulder, .012)
    return native+(surface-native)*weight, weight


def preflight(values):
    """Report enclosed air and disconnected solids before any meshing."""
    result = {}
    for name, mask in [('solid', values < 0), ('air', values >= 0)]:
        components, n = label(mask)
        counts = np.bincount(components.ravel())
        boundary = np.unique(np.concatenate([components[0].ravel(), components[-1].ravel(),
            components[:, 0].ravel(), components[:, -1].ravel(), components[:, :, 0].ravel(), components[:, :, -1].ravel()]))
        enclosed = [dict(cells=int(counts[i])) for i in range(1, n+1) if i not in boundary]
        result[name] = dict(components=int(n), enclosed=enclosed,
                            largestCells=sorted(map(int, counts[1:]), reverse=True)[:10])
    return result
