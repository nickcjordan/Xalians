"""Solid-contained local shaving brushes applied after the native face field."""
import numpy as np
from parts.mass import sdf
from parts.common import smax


def shave(base, queries, brushes):
    """Each subtraction can only increase the signed field, never add material."""
    result = np.asarray(base).copy()
    for brush in brushes:
        params = dict(brush['params'], exponent=2.)
        result = smax(result, -sdf(params, queries), brush.get('rounding', .001))
    if np.any(result < base):
        raise ValueError('A subtractive brush added material')
    return result
