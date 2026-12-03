"""Retract the labeled tongue with a smooth attachment-aware corrective."""
import numpy as np

from readiness.weight_rules import attachment_fade


def split_jaw_weights(points, jaw, mask):
    """Keep the total jaw influence while retaining both independent bones."""
    p = np.asarray(points)
    tip = np.clip((-.229-p[:, 1])/.014, 0., 1.)
    total = np.where(mask, jaw, 0.)
    return total*(1.-tip), total*tip


def retract(rest, posed, edges, part_id, part_keys, config):
    result = np.asarray(posed, float).copy()
    mask = np.asarray(part_id) == list(part_keys).index('tongue')
    fade = attachment_fade(np.asarray(rest), np.asarray(edges), mask,
                           width=config.get('tongueFade', .006))
    result[mask, 1] += config.get('tongueBack', .002)*fade[mask]
    result[mask, 2] -= config.get('tongueDrop', .004)*fade[mask]
    return result


def clearance_weights(rest, edges, part_id, part_keys, attachment_width=.003):
    """Local tongue-root support for an endpoint-preserving motion corrective."""
    from recon.mouth_relaxed import curvature_fade
    p = np.asarray(rest)
    tongue = np.asarray(part_id) == list(part_keys).index('tongue')
    weight = (curvature_fade((.014-abs(p[:, 0]))/.008)
              *curvature_fade((p[:, 1]+.224)/.008)
              *curvature_fade((-.194-p[:, 1])/.008)
              *curvature_fade((p[:, 2]-.335)/.010)
              *curvature_fade((.370-p[:, 2])/.010))
    weight[~tongue] = 0.
    if attachment_width:
        weight *= attachment_fade(p, np.asarray(edges), tongue, width=attachment_width)
    return weight


def clearance_amount(closure, tension):
    """Ease the root only during relaxed partial closure; retain all endpoints."""
    c = np.clip(closure, 0., 1.)
    return 4*c*(1-c)*(1-np.clip(tension, 0., 1.))
