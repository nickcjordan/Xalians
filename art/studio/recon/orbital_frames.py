"""Analytic crest section frames for a baked spherical-section blink rest."""
import numpy as np
from recon.eyelids import section_lid_motion


def rest_frames(reference, motion_upper, motion_lower, fraction):
    """Follow the new margin while retaining the authored outer-face endpoint.

    Frames come from the construction and rig, never a fit to measured crests.
    The angular tangent follows adjacent moved contact samples. Its cross
    product with the new contact-to-outer chord supplies an outward ray normal.
    """
    center, axis, forward, up = [np.asarray(reference[k], float)
                                  for k in ['center', 'axis', 'forward', 'up']]
    count = len(reference['contactRadius'])
    phi = np.arange(count)*2*np.pi/count
    radial = np.cos(phi)[:, None]*axis+np.sin(phi)[:, None]*up
    original = (center+radial*np.asarray(reference['contactRadius'])[:, None]
                +forward*np.asarray(reference['contactDepth'])[:, None]
                +up*reference['offset'])
    original_tangent = (np.asarray(reference['tangent'])[:, :1]*radial
                        +np.asarray(reference['tangent'])[:, 1:]*forward)
    outer = original+original_tangent*np.asarray(reference['length'])[:, None]
    upper = section_lid_motion(original, center, motion_upper, fraction)
    lower = section_lid_motion(original, center, motion_lower, fraction)
    margin = np.where((np.sin(phi) >= 0)[:, None], upper, lower)
    chord = outer-margin
    length = np.linalg.norm(chord, axis=1)
    tangent = chord/length[:, None]
    angular = np.roll(margin, -1, axis=0)-np.roll(margin, 1, axis=0)
    normal = np.cross(angular, tangent)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    original_normal = (np.asarray(reference['normal'])[:, :1]*radial
                       +np.asarray(reference['normal'])[:, 1:]*forward)
    normal *= np.where(np.sum(normal*original_normal, axis=1) < 0, -1, 1)[:, None]
    return [dict(base=b.tolist(), tangent=t.tolist(), normal=n.tolist(), length=float(d))
            for b, t, n, d in zip(margin, tangent, normal, length)]
