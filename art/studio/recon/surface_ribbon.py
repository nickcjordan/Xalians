"""Distances and normal offsets on an existing front surface, without reseating it."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter


def surface_distance(depth, owner, step):
    """Shortest eight-neighbor 3D surface paths from a visible eye boundary.

    Owner 1 is skin/lid and owner 2 is the eye aperture. Depth jumps over 2 mm
    do not connect, preventing a path from crossing a nose occlusion or a hole.
    """
    shape = depth.shape
    ids = np.arange(depth.size).reshape(shape)
    rows, cols, costs = [], [], []
    for di, dj in [(1, 0), (0, 1), (1, 1), (1, -1)]:
        ai = slice(0, shape[0]-di)
        bi = slice(di, shape[0])
        aj = slice(max(0, -dj), min(shape[1], shape[1]-dj))
        bj = slice(max(0, dj), min(shape[1], shape[1]+dj))
        a, b = ids[ai, aj], ids[bi, bj]
        dz = depth[ai, aj]-depth[bi, bj]
        valid = (owner[ai, aj] == 1) & (owner[bi, bj] == 1) & (abs(dz) < .002)
        rows.extend([a[valid], b[valid]])
        cols.extend([b[valid], a[valid]])
        cost = np.sqrt((di*di+dj*dj)*step*step+dz[valid]**2)
        costs.extend([cost, cost])
    boundary = (owner == 1) & binary_dilation(owner == 2)
    seeds = ids[boundary]
    if not len(seeds):
        raise ValueError('The held surface has no eye boundary')
    # A virtual source makes this one shortest-path solve, rather than one
    # output array per seed. Surface distances remain in physical units.
    rows += [np.full(len(seeds), depth.size), seeds]
    cols += [seeds, np.full(len(seeds), depth.size)]
    costs += [np.zeros(len(seeds)), np.zeros(len(seeds))]
    graph = coo_matrix((np.concatenate(costs), (np.concatenate(rows), np.concatenate(cols))),
                       shape=(depth.size+1, depth.size+1)).tocsr()
    distance = dijkstra(graph, indices=depth.size, directed=False)[:-1].reshape(shape)
    return np.where(np.isfinite(distance), distance, .2)


def ribbon_offsets(distance, width, height, groove_depth, groove_width):
    """One soft bulge and one shallow outside crease in surface distance."""
    t = np.clip(distance/width, 0., 1.)
    bulge = height*np.sin(np.pi*t)**2
    # The inner contact remains fixed; the bulge starts with zero slope there.
    groove = groove_depth*np.exp(-((distance-width)/groove_width)**2)
    return bulge, groove


def smooth_distance(distance, owner, step, sigma=1.5):
    """Smooth supported skin only and retain exact zero-distance eye contacts."""
    mask = (owner == 1) & (distance < .025)
    weight = gaussian_filter(mask.astype(float), sigma)
    mean = gaussian_filter(np.where(mask, distance, 0.), sigma)/np.maximum(weight, 1e-9)
    result = np.where(mask, mean, .025)
    result[(owner == 1) & binary_dilation(owner == 2)] = 0.
    result[owner == 2] = -distance_transform_edt(owner == 2)[owner == 2]*step
    return result
