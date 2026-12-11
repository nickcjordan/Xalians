"""Small lip edits on mouth4 candidate 10, with its surrounding face retained."""
import numpy as np
from recon.mouth_relaxed import curvature_fade as fade
from recon.mouth_surface import fair


def sculpt_target(rest, closed, edges, labels, keys, config):
    """Interpolate existing closure and edit only lips and jaw creases.

    A shared smooth field bends both sides of the seam. Nose and horizontal
    coordinates stay fixed. Chin depth stays fixed; lip fields decay above it.
    """
    p, c = np.asarray(rest, float), np.asarray(closed, float)
    q = p+(c-p)*config.get('closure', 1.)
    x, y, z = q.T.copy()
    excluded = np.isin(labels, [list(keys).index('nose')])
    front = fade((-.220-y)/.027)*fade((.053-abs(x))/.020)
    front[excluded] = 0.
    seam = config.get('seam', .366)
    band = 1.-fade(abs(z-seam)/.019)
    # The central rise separates the two pad undersides. The outer seam
    # rises into the cheek without a hard terminal point.
    curve = (config.get('lift', 0.)+config.get('smile', 0.)*fade(abs(x)/.032)
             +config.get('centerRise', 0.)*np.exp(-(x/.007)**2))
    q[:, 2] += curve*front*band
    q[:, 1] += config.get('cornerBack', 0.)*front*band*fade(abs(x)/.028)
    if config.get('lipCompression'):
        d = z-seam
        support = band if config.get('compactCompression', True) else 1.
        q[:, 2] -= config['lipCompression']*d*np.exp(-(d/.009)**2)*front*support
    if config.get('padRoll'):
        # Only the lower 9 mm of each pad is rounded back into the seam.
        upper = fade((p[:, 2]-.366)/.006)
        roll = np.exp(-((z-(seam+.005))/.004)**2)
        q[:, 1] += config['padRoll']*roll*front*upper*band
    if config.get('padEdgeIterations'):
        folded = np.column_stack([abs(x), y, z])
        distance = np.linalg.norm((folded-[.027, -.254, .381])/[.010, .025, .016], axis=1)
        mask = (1.-fade(distance))*fade((z-.370)/.005)
        mask[np.isin(labels, [list(keys).index('nose'), list(keys).index('tongue')])] = 0.
        sm = fair(q, edges, mask, config['padEdgeIterations'])
        q[:, 1:] = sm[:, 1:]
    if config.get('creaseIterations'):
        chart = np.column_stack([abs(x), z])
        line = np.array([[.029, .363], [.044, .352], [.036, .338]])
        distance = np.full(len(q), np.inf)
        for a, b in zip(line[:-1], line[1:]):
            t = np.clip(((chart-a)@(b-a))/np.sum((b-a)**2), 0., 1.)
            distance = np.minimum(distance, np.linalg.norm(chart-a-t[:, None]*(b-a), axis=1))
        mask = (1.-fade(distance/.004))*fade((-.203-y)/.030)
        mask *= fade((abs(z-seam)-.004)/.003)
        mask[np.isin(labels, [list(keys).index('nose'), list(keys).index('tongue')])] = 0.
        sm = fair(q, edges, mask, config['creaseIterations'])
        q[:, 1:] = sm[:, 1:]
    if config.get('lowerWeight'):
        weight = front*(1.-fade(abs(z-.357)/.009))
        q[:, 2] -= config['lowerWeight']*weight
    q[:, 0] = (p+(c-p)*config.get('closure', 1.))[:, 0]
    q[excluded] = c[excluded]
    return q


OPTIONS = {
    'R2': dict(closure=.85, seam=.367, lipCompression=.55,
               smile=.0012, centerRise=.0004, cornerBack=.0005,
               compactCompression=False),
    'R1': dict(closure=1., smile=.003, centerRise=.0008,
               cornerBack=.0015, padRoll=.0007, creaseIterations=35),
    'R3': dict(closure=1., smile=.003, centerRise=.0008,
               cornerBack=.0015, padRoll=.0007, creaseIterations=55,
               lowerWeight=.0015),
    'R4': dict(closure=.90, seam=.367, lipCompression=.35,
               smile=.002, centerRise=.0006, cornerBack=.001,
               padRoll=.0004, creaseIterations=25),
}
