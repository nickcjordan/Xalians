"""Smooth transverse strips swept along cubic curves and offset to a solid."""
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree


def bezier_sheet(controls, transverse, longitudinal):
    """Evaluate a cubic sweep through smooth transverse control strips.

    Controls have shape (4, width samples, 3), ordered from one attached
    boundary to the other. Transverse coordinates span -1 to 1 and the
    longitudinal coordinate spans 0 to 1. Both coordinates broadcast.
    """
    controls = np.asarray(controls, float)
    if controls.ndim != 3 or controls.shape[0] != 4 or controls.shape[2] != 3:
        raise ValueError('A sheet needs four transverse control strips')
    if controls.shape[1] < 2:
        raise ValueError('A control strip needs at least two samples')
    u, t = np.broadcast_arrays(transverse, longitudinal)
    strips = CubicSpline(np.linspace(-1., 1., controls.shape[1]), controls, axis=1)(u)
    basis = np.stack([(1.-t)**3, 3.*(1.-t)**2*t, 3.*(1.-t)*t*t, t**3])
    return np.sum(strips*basis[..., None], axis=0)


def replace_sheet(values, origin, voxel, samples, half_thickness, weight):
    """Offset a sampled sheet and replace only a supplied compact coverage.

    The caller owns the anatomical coverage. The unchanged field is copied
    exactly where coverage is zero, including every sampling-box boundary.
    Samples must extend past each transition to avoid a visible terminal cap.
    """
    if half_thickness <= 0.:
        raise ValueError('Sheet thickness must be positive')
    if np.shape(weight) != values.shape or np.any((weight < 0.) | (weight > 1.)):
        raise ValueError('Coverage must match the field and lie between zero and one')
    tree = cKDTree(np.asarray(samples, float))
    active = np.argwhere(weight > 0.)
    out = values.copy()
    for start in range(0, len(active), 200000):
        indices = active[start:start+200000]
        distance, _ = tree.query(np.asarray(origin)+indices*voxel, workers=-1)
        ix = tuple(indices.T)
        w = weight[ix]
        out[ix] = values[ix]*(1.-w)+(distance-half_thickness)*w
    return out
