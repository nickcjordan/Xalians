"""Rest the closed lips inward without changing the retained tense target."""
import numpy as np

from recon.mouth_corrective import smoothstep


def curvature_fade(value):
    """Quintic fade with zero first and second derivatives at each boundary."""
    t = np.clip(value, 0., 1.)
    return t*t*t*(10.+t*(-15.+6.*t))


def relax(tense, config):
    """Apply one smooth spatial field to lips, lining and tongue together.

    The closed volume recedes instead of piling up in the chin. A common
    field preserves the clearance between the lining and the tongue.
    Its compact boundary holds the surrounding face and underside still.
    """
    q = np.asarray(tense, float)
    result = q.copy()
    x, y, z = q.T
    fade = curvature_fade if config.get('curvatureFade') else smoothstep
    support = (fade((config.get('width', .060)-abs(x))/config.get('sideFade', .022))
               *fade((config.get('back', -.185)-y)/config.get('backFade', .035))
               *fade((z-config.get('floor', .312))/config.get('floorFade', .020))
               *fade((.395-z)/.012))
    lower = 1.-fade((z-.365)/.013)
    front = fade((-.218-y)/.035)
    result[:, 1] += support*front*(config.get('retract', .008)
                                   +lower*config.get('lowerSetback', .0015))
    result[:, 1] += (support*config.get('depthCompression', 0.)
                     *np.maximum(config.get('depthPlane', -.238)-y, 0.))
    result[:, 2] -= support*(config.get('drop', .003)
                             +lower*config.get('chinDrop', .005))
    lip_band = fade((z-.348)/.014)*fade((.388-z)/.009)
    result[:, 0] -= x*config.get('lipNarrowing', 0.)*support*front*lip_band
    return result
