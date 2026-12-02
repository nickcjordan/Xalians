"""Review pigment inside the retained nose field's projected outline."""
import numpy as np

import parts


def nose_weights(points, part, edge=.00035):
    """Keep one smooth outline on the front surface, including the nostril walls."""
    points = np.asarray(points)
    origin, voxel, values = parts.grid._load(part['params'])
    offset = np.asarray(part['params'].get('offset', [0, 0, 0]))
    projected = values.min(axis=1)
    q = (points[:, [0, 2]]-origin[[0, 2]]-offset[[0, 2]])/voxel
    shape = np.asarray(projected.shape)
    inside = ((q >= 0) & (q <= shape-1)).all(axis=1)
    distance = np.full(len(points), parts.BIG)
    if inside.any():
        sub = q[inside]
        ij = np.minimum(np.floor(sub).astype(int), shape-2)
        t = sub-ij
        value = np.zeros(len(sub))
        for a in (0, 1):
            for b in (0, 1):
                value += ((t[:, 0] if a else 1-t[:, 0])
                          *(t[:, 1] if b else 1-t[:, 1])
                          *projected[ij[:, 0]+a, ij[:, 1]+b])
        distance[inside] = value
    weight = np.clip((edge-distance)/(2*edge), 0, 1)
    weight = weight*weight*(3-2*weight)
    center_y = origin[1]+offset[1]+voxel*(values.shape[1]-1)/2
    return weight*(points[:, 1] < center_y+.010)
