"""Local sculpt controls for the frozen Hypnopet C1 face, in millimeters."""
import numpy as np


OPTIONS = {
    'V10': dict(sweep=.5, drape=4.5, shorten=8, roundness=2, smooth=420),
    'V12': dict(sweep=.75, drape=7, blend=85, shorten=11, roundness=5,
                tuck=5, smooth=200, soften=.38),
    'V14': dict(sweep=.5, drape=4.5, shorten=8, roundness=2, smooth=420, extend=9),
    'V15': dict(sweep=.78, drape=8, shorten=8, roundness=2, smooth=470,
                extend=4, tuck=2, soften=.14, support=1.3),
}


def ramp(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def shape(c1, rest, nose, *, faces=None, sweep=0., shorten=0., blend=0.,
          restore=0., drape=0., part=0., groove=0., roundness=0., feather=0.,
          smooth=0., tuck=0., soften=0., support=0., extend=0.):
    """Apply a treatment to matching C1 and open skin arrays in meters.

    Pass the original indexed quads for smoothing. A cropped patch needs
    a fixed border outside the support. The nose mask follows rest indices.
    Sweep, restore, feather and soften are weights. Blend sets diffusion
    strength, smooth counts iterations and the other controls use mm.
    """
    rest = np.asarray(rest, float)
    if blend or smooth:
        if faces is None:
            raise ValueError("Smoothing needs the indexed surface")
        faces = np.asarray(faces)
    result = np.asarray(c1, float).copy()
    if rest.shape != result.shape or np.shape(nose) != (len(rest),):
        raise ValueError("C1, rest and nose must share vertex indexing")
    if not any((restore, blend, sweep, shorten, drape, part, groove, roundness,
                tuck, support, extend, smooth)):
        return result
    rx, ry, rz = rest.T * 1000.
    ids = np.flatnonzero((abs(rx) < 68) & (ry < -175) & (rz > 285) &
                         (rz < 412) & ~np.asarray(nose, bool))
    if not len(ids):
        return result
    q = result[ids] * 1000.
    x, y, z = q.T.copy()
    u = abs(x)
    hold = (ramp((68 - u)/15) * ramp((-175 - y)/30) *
            ramp((412 - rz[ids])/12) * ramp((rz[ids] - 285)/20))

    if restore:
        side = restore*ramp((u-29)/22)
        q += (rest[ids]*1000-q)*side[:, None]

    if blend:
        # Diffuse curvature across the side of the muzzle. Keep the lip edge
        # and the cheek outside the transition fixed.
        from scipy.sparse import coo_matrix, diags
        from scipy.sparse.linalg import spsolve
        rim = np.hypot(np.maximum(0, u - 20), np.maximum(0, 378-z))
        weight = (hold*ramp((rim-9)/16)*ramp((408-z)/15)*
                  ramp((z-311)/19)*ramp((-186-y)/35))
        weight *= ramp((u-22)/15) + (1-ramp((u-22)/15))*ramp((373-z)/21)
        if feather:
            weight *= 1 + feather*ramp((u-21)/13)*ramp((z-346)/26)
        weights = np.zeros(len(result))
        weights[ids] = weight
        i, j = faces.ravel(), np.roll(faces, 1, 1).ravel()
        keep = weights[i] > 0
        i, j = i[keep], j[keep]
        active = np.unique(i)
        size = len(result)
        adj = coo_matrix((np.ones(len(i)), (i, j)), shape=(size, size)).tocsr()
        lap = diags(np.bincount(i, minlength=size), dtype=float) - adj
        mat = diags(weights[active]*blend) @ lap[active]
        delta = spsolve(diags(np.ones(len(active))) + mat[:, active], -(mat @ result))
        q[np.searchsorted(ids, active)] += delta * 1000

    if sweep:
        corner = np.exp(-((u-28)/16)**2 - ((y+244)/26)**2 - ((z-379)/18)**2)
        pinch = np.tanh((z-379)/6)
        q[:, 2] += sweep*corner*(4 - 5*pinch)
        q[:, 0] += np.sign(x)*sweep*corner*5*ramp(u/20)
        q[:, 1] += sweep*corner*4

    if shorten:
        jaw = (ramp((377-z)/49) * ramp((-177-y)/44) *
               np.exp(-(u/48)**2))
        q[:, 2] += shorten*jaw
        q[:, 1] += .21*shorten*jaw

    if drape:
        pad = (np.exp(-((u-29)/20)**2 - ((y+253)/26)**2 - ((z-384)/18)**2)
               * ramp(u/17))
        q[:, 0] += np.sign(x)*drape*pad*.56
        q[:, 2] -= drape*pad

    if part:
        lower = (ramp((374-rz[ids])/12)*ramp((z-342)/24)*
                 ramp((32-u)/18)*ramp((-216-y)/24))
        q[:, 2] -= part*lower

    if groove:
        # Cut across the sloped underside along a curved line. Move along
        # its normal so the sampling across the crease stays ordered.
        s = u - 28
        across = (y+241) - .55*(z-377) - .78*s + .017*s*s
        depth = (groove * np.exp(-(across/3.3)**2) * ramp((u-23)/9) *
                 ramp((59-u)/16) * ramp((400-z)/12) * ramp((z-348)/17))
        q[:, 1] += .55*depth
        q[:, 2] += depth

    if roundness:
        chin = (np.exp(-(u/22)**2 - ((z-354)/16)**2) *
                ramp((-205-y)/30) * ramp((374-z)/11))
        q[:, 1] -= roundness*chin

    if tuck:
        # The crest above the pads joins the fixed nose at z = 391.
        behind = ramp((391+10*ramp((u-16)/12)-z)/12)
        q[:, 1] += tuck*behind*ramp((-237-y)/25)*ramp((z-359)/14)*ramp((43-u)/16)

    if support:
        # Shift the lower curve's fullness from the leading lip to the jaw.
        below = np.exp(-((z-344)/14)**2) - .65*np.exp(-((z-369)/8)**2)
        jaw = ramp((-190-y)/45)*np.exp(-(u/31)**2)*ramp((375-z)/7)
        q[:, 1] -= support*below*jaw
        q[:, 2] -= support*.55*ramp((360-z)/20)*jaw

    if extend:
        # Lengthen the side margin tangentially from the old mouth corner.
        length = (extend*ramp(u/26)*np.exp(-((u-27)/21)**2 -
                  ((y+244)/22)**2 - ((z-378)/15)**2))
        q[:, 0] += np.sign(x)*length
        q[:, 1] += 1.06*length
        q[:, 2] += .33*length

    result[ids] += (q*.001 - result[ids])*hold[:, None]
    if smooth:
        # Relax the assembled surface across the original edit boundary.
        # Keep the nose, paired pad fronts and close lip contact.
        from recon.mouth_surface import fair
        reach = np.hypot(np.maximum(0, u-18), np.maximum(0, 377-z))
        weight = np.zeros(len(result))
        weight[ids] = (hold*ramp((reach-6)/17)*ramp((409-z)/15)*
                       ramp((z-305)/18)*ramp((-179-y)/27))
        if soften:
            pad = hold*ramp((-236-y)/22)*ramp((z-372)/10)*ramp((403-z)/10)
            weight[ids] = np.maximum(weight[ids], soften*pad)
        edges = np.stack((faces.ravel(), np.roll(faces, 1, 1).ravel()), axis=1)
        result = fair(result, edges, weight, int(smooth))
    return result
