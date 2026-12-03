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
