"""Classify retained cavity surfaces behind the lip line for material review."""
import numpy as np

import parts
from recon.snout_fit import aperture_params, inverse, wall_query


def interior_faces(points, source, config):
    """Leave pads, tongue and the rolled lip light while shading enclosed oral skin."""
    points = np.asarray(points)
    q = inverse(points, config)
    z = q[:, 2]
    lip_y = np.interp(z, [.342, .347, .359, .379, .388],
                      [-.250, -.248, -.242, -.230, -.213])
    aperture = np.interp(z, [.342, .347, .353, .365, .377, .387],
                         [0, .017, .024, .029, .033, .034])
    inside = (parts.stencil.sdf(aperture_params(source), q) < .0015
              if config.get('sourceApertureMask') else abs(q[:, 0]) < aperture-.0007)
    mask = (inside & (z > .340) & (z < .392)
            & (q[:, 1] > lip_y+.0015) & (q[:, 1] < -.193))
    ix = np.flatnonzero(mask)
    sub = q[ix]
    cavity = [p for p in source['parts']
              if p['part'] == 'mouth' and p.get('op') == 'carve']
    air = np.full(len(sub), parts.BIG)
    for inst in parts.instances({'parts': cavity}):
        air = np.minimum(air, inst.sdf(sub))
    mask[ix] &= air < .003
    # The visible tongue, pads and actual roll retain the skin review material.
    protected = [p for p in source['parts'] if
                 (p['part'] in ('tongue', 'nose') and p.get('op') != 'carve-after')
                 or (p['part'] == 'mouth' and (p.get('op') == 'add-after'
                     or p.get('role') == 'aperture-roof-support'))
                 or (p['part'] == 'chin' and p['kind'] == 'sweep'
                     and p.get('mirror') == 'x')]
    if config.get('innerWalls'):
        # Authored buccal walls lie inside the lip, in the final shaped coordinates.
        for inst in parts.instances({'parts': config['innerWalls']}):
            wall = inst.sdf(wall_query(points, config))
            mask |= ((wall < .001) & (points[:, 1] < -.206)
                     & (points[:, 2] > .348) & (points[:, 2] < .384))
        ix = np.flatnonzero(mask)
        mask[ix] &= parts.stencil.sdf(aperture_params(source), points[ix]) < .0008
    ix = np.flatnonzero(mask)
    for inst in parts.instances({'parts': protected}):
        mask[ix] &= inst.sdf(q[ix]) > .0012
    return mask
