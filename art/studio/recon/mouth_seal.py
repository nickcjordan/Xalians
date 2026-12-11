"""Order-preserving residual seal on an already articulated dense jaw.

All tissues share one monotone vertical map, including tongue and oral walls.
The map has compact support and leaves horizontal coordinates unchanged.
"""
import numpy as np

from recon.mouth_corrective import monotone_map
from recon.mouth_relaxed import curvature_fade


def seal(jaw, config):
    p = np.asarray(jaw, float)
    out = p.copy()
    x, y, z = p.T
    center = config.get('sealHeight', .3735)
    support = (curvature_fade((config.get('halfWidth', .072)-abs(x))/config.get('sideFade', .030))
               *curvature_fade((config.get('back', -.185)-y)/config.get('backFade', .045)))
    below, above = config.get('lowerReach', .032), config.get('upperReach', .032)
    chosen = np.flatnonzero((support > 0) & (z > center-below) & (z < center+above))
    n = len(chosen)
    width = config.get('compressHalfHeight', .010)
    gap = config.get('residualGap', .00008)
    source = np.tile([center-below, center-width, center+width, center+above], (n, 1))
    target = np.tile([center-below, center-gap/2, center+gap/2, center+above], (n, 1))
    mapped = monotone_map(z[chosen], source, target)
    out[chosen, 2] += (mapped-z[chosen])*support[chosen]
    lower = curvature_fade((center-.003-out[:, 2])/.018)
    front = curvature_fade((-.185-out[:, 1])/.055)
    out[:, 1] += config.get('chinRetreat', .0068)*lower*front*curvature_fade((.080-abs(x))/.040)
    return out
