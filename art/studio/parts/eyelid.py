"""A closed spherical lid cap with a rounded lip and a hidden posterior root."""
import numpy as np

from .common import smin, smax
from .sweep import sdf as sweep_sdf


def minimum_swept_projection(vectors, axis, projection, degrees):
    """Exact minimum projection over a rigid rotational arc, including its ends."""
    vectors = np.asarray(vectors, float)
    axis = np.asarray(axis, float)
    axis /= np.linalg.norm(axis)
    projection = np.asarray(projection, float)
    parallel = np.outer(vectors@axis, axis)
    a = parallel@projection
    b = (vectors-parallel)@projection
    c = np.cross(axis, vectors)@projection
    angle = np.radians(degrees)
    low, high = min(0., angle), max(0., angle)
    result = np.minimum(a+b, a+b*np.cos(angle)+c*np.sin(angle))
    phase = np.arctan2(c, b)+np.pi
    phase += 2*np.pi*np.ceil((low-phase)/(2*np.pi))
    return np.where(phase <= high, np.minimum(result, a-np.hypot(b, c)), result)


def swept_radius_limit(params, directions):
    """Keep the complete lid on its own side during the entire rigid blink."""
    if not params.get('sweepHold'):
        return np.full(len(directions), np.inf)
    hold = params['sweepHold']
    side = hold.get('side', 1.)
    component = minimum_swept_projection(directions, hold['axis'], [side, 0., 0.],
                                         hold['closedDegrees'])
    reach = side*params['center'][0]-hold['minimumX']
    return np.where(component < -1e-12, reach/np.maximum(-component, 1e-12), np.inf)


def bounds(params):
    center = np.asarray(params['center'], float)
    radius = float(params['radius'])
    clearance = float(params['clearance'])
    thickness = float(params['thickness'])
    if radius <= 0. or clearance <= 0. or thickness <= 0.:
        raise ValueError('Lid radius, clearance and thickness must be positive')
    if not 0. < params['lengthRadians'] < np.pi:
        raise ValueError('A lid cap must span less than half a revolution')
    extent = radius+clearance+thickness+2*max(p['r'] for p in params['rim'])
    if params.get('surfaceRibbon'):
        extent = max(extent, params.get('ribbonExtent', .065))
    elif params.get('surfaceRoll'):
        extent = max(extent, radius+clearance+params['surfaceRoll']['height']+.002)
    if params.get('outerProfile'):
        extent = max(extent, np.max(params['outerProfile']['radii'])+.003)
    return center-extent, center+extent


def sdf(params, points):
    relative = np.asarray(points, float)-np.asarray(params['center'])
    radius = np.linalg.norm(relative, axis=1)
    horizontal = relative@np.asarray(params.get('axis', [1., 0., 0.]))
    forward = relative@np.asarray(params.get('forward', [0., -1., 0.]))
    vertical = relative@np.asarray(params.get('up', [0., 0., 1.]))
    profile = np.asarray(params['profile'])
    boundary = np.interp(horizontal, profile[:, 0], profile[:, 1])
    latitude = np.arctan2(vertical, forward)
    sign = 1. if params['upper'] else -1.
    half = params['lengthRadians']*.5
    delta = sign*(latitude-boundary)-half
    delta = np.arctan2(np.sin(delta), np.cos(delta))
    edge = (abs(delta)-half)*np.maximum(np.hypot(forward, vertical), .002)
    inner = params['radius']+params['clearance']
    outer = inner+params['thickness']
    if params.get('outerProfile'):
        profile = params['outerProfile']
        q = horizontal/np.maximum(radius, 1e-12)
        offset = delta+half
        qs, offsets = np.asarray(profile['q']), np.asarray(profile['offset'])
        radii = np.asarray(profile['radii'])
        i = np.clip(np.searchsorted(qs, q)-1, 0, len(qs)-2)
        j = np.clip(np.searchsorted(offsets, offset)-1, 0, len(offsets)-2)
        u = np.clip((q-qs[i])/(qs[i+1]-qs[i]), 0., 1.)
        v = np.clip((offset-offsets[j])/(offsets[j+1]-offsets[j]), 0., 1.)
        outer = ((1-u)*(1-v)*radii[i, j]+u*(1-v)*radii[i+1, j]
                 +(1-u)*v*radii[i, j+1]+u*v*radii[i+1, j+1])
    sweep_limit = None
    if params.get('sweepHold'):
        sweep_limit = swept_radius_limit(params, relative/np.maximum(radius[:, None], 1e-12))
        outer = np.minimum(outer, sweep_limit)
    shell = smax(radius-outer, inner-radius, .0002)
    shell = smax(shell, edge, .0004)
    if 'sectionMaximum' in params:
        # End the hidden shell at its authored contour. The rounded lip below
        # owns the terminal cap and remains intact beyond this section plane.
        shell = smax(shell, horizontal-params['sectionMaximum'], .0002)
    sweep = {'points': params.get('sharedRim', params['rim']), 'samples': 3}
    if params.get('sharedRim'):
        sweep.update(closed=True, segmentRange=params['rimSegments'])
    if params.get('surfaceRibbon'):
        from parts.grid import sdf as grid_sdf
        from recon.lid_roll import coordinates, tube_distance
        roll = grid_sdf(params['surfaceRibbon'], points)
        arc, radial, section = coordinates(points, params['center'], params['sharedRim'], inner)
        phase = section*2*np.pi/len(params['sharedRim'])
        cap = (-1. if params['upper'] else 1.)*np.sin(phase)*inner-.00025
        tube = max(p['r'] for p in params['sharedRim'])
        contact = tube_distance(arc, radial, inner, tube)
        roll = smax(smin(roll, contact, .0004), cap, .0001)
        if params.get('surfaceRoll'):
            from recon.lid_roll import field
            roll = smin(roll, field(params, points), params.get('ribbonBlend', .0012))
    elif params.get('surfaceRoll'):
        from recon.lid_roll import field
        roll = field(params, points)
    else:
        roll = sweep_sdf(sweep, points)
    surface = smin(shell, roll, .0006)
    # The complete inner surface retains its spherical clearance after blending.
    surface = smax(surface, inner-radius, 0.)
    if sweep_limit is not None:
        surface = smax(surface, radius-sweep_limit, 0.)
    return surface
