"""Local normal retraction from a connected smoothing target, with fixed holds."""
import hashlib
import json
from pathlib import Path

import numpy as np


def smoothstep(value):
    t = np.clip(value, 0., 1.)
    return t*t*t*(t*(t*6-15)+10)


def retract(points, normals, faces, weights, iterations=200, maximum_mm=3., strength=1., direction=None):
    """Smooth on the existing connected surface, then retain only inward motion."""
    from scipy.sparse import coo_matrix, diags
    p = np.asarray(points, float)
    n = np.asarray(normals, float)
    n = n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
    f = np.asarray(faces, int)
    edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    edges = np.unique(np.sort(edges, axis=1), axis=0)
    a, b = edges.T
    graph = coo_matrix((np.ones(2*len(a)), (np.r_[a, b], np.r_[b, a])), shape=(len(p), len(p))).tocsr()
    average = diags(1/np.maximum(np.asarray(graph.sum(axis=1)).ravel(), 1))@graph
    target = p.copy()
    for _ in range(iterations):
        target = .5*target+.5*(average@target)
    movement = n if direction is None else np.broadcast_to(np.asarray(direction, float), p.shape)
    # A fixed outward direction avoids folding a dense voxel mesh along noisy normals.
    signed = np.einsum('ij,ij->i', target-p, movement)
    depth = np.minimum(np.maximum(-signed*strength, 0.), maximum_mm/1000)
    for _ in range(30):
        depth = .5*depth+.5*(average@depth)
    depth *= np.asarray(weights)
    result = p-depth[:, None]*movement
    return result, dict(movedVertices=int((depth > 1e-12).sum()), maximumRetractionMm=float(depth.max()*1000),
                        maximumOutwardNormalMm=float(np.maximum(np.einsum('ij,ij->i', result-p, n), 0).max()*1000))


def region_weights(points, oral, config):
    from scipy.spatial import cKDTree
    p = np.asarray(points)
    x, y, z = p.T
    # Only anterior lower-face skin; eyes, nose, upper pads and body are fixed.
    w = smoothstep((z-config.get('minZ', .325))/.009)*smoothstep((.395-z)/.008)
    w *= smoothstep((.083-abs(x))/.012)*smoothstep((-.195-y)/.018)
    kind = config.get('region', 'lip')
    if kind == 'lip':
        w *= smoothstep((.382-z)/.006)
    elif kind == 'corners':
        w *= smoothstep((abs(x)-.040)/.008)*smoothstep((z-.356)/.008)
    elif kind == 'chin':
        w *= smoothstep((.358-z)/.008)
    elif kind != 'lower':
        raise ValueError('Unknown lower-face region')
    if config.get('externalOnly'):
        # Below the inner U of the existing opening. The tongue and upper pads
        # lie inside this protected footprint and cannot enter the free mask.
        rho = np.sqrt((x/.055)**2+((z-.383)/config.get('openingHeight', .041))**2)
        w *= smoothstep((rho-1.02)/.16)*smoothstep((.384-z)/.006)
    # Distance to all oral vertices prevents a crease solve from moving the aperture.
    oral_points = p[np.asarray(oral) > .15]
    if not len(oral_points):
        raise ValueError('A bound oral attribute is required')
    distance = cKDTree(oral_points).query(p, workers=-1)[0]
    w *= smoothstep((distance-config.get('holdMm', 2.)/1000)/(config.get('fadeMm', 4.)/1000))
    return w


def anatomy_weights(points, spec, fade_mm=2.):
    """Hold the actual source tongue and a collar, independently of its pigment."""
    import parts
    from recon.snout_fit import inverse, prepared_source
    cfg = spec['oralReview']
    source = prepared_source(json.loads(Path(cfg['sourceSpec']).read_text()), cfg)
    tongue = parts.instances(dict(parts=[p for p in source['parts'] if p['part'] == 'tongue']))
    distance = parts.union_at(tongue, inverse(points, cfg))
    return smoothstep((distance-.0015)/(fade_mm/1000))


def chart_retract(points, normals, weights, sigma_mm=7., maximum_mm=4., strength=1.):
    """Carve front relief toward a filtered depth chart; never fill its grooves."""
    from scipy.ndimage import gaussian_filter, distance_transform_edt, map_coordinates
    p = np.asarray(points)
    origin = np.array([-.10, .305]); step = .0005; shape = (401, 181)
    ij = np.rint((p[:, [0, 2]]-origin)/step).astype(int)
    valid = ((ij >= 0)&(ij < shape)).all(axis=1)&(p[:, 1] < -.19)&(normals[:, 1] < -.05)
    depth = np.full(shape, np.inf)
    np.minimum.at(depth, (ij[valid, 0], ij[valid, 1]), p[valid, 1])
    missing = ~np.isfinite(depth)
    nearest = distance_transform_edt(missing, return_distances=False, return_indices=True)
    depth[missing] = depth[tuple(nearest[:, missing])]
    target = gaussian_filter(depth, sigma_mm/1000/step)
    coordinates = ((p[:, [0, 2]]-origin)/step).T
    sampled = map_coordinates(target, coordinates, order=3, mode='nearest')
    delta = sampled-p[:, 1]
    # C1 positive-part approximation has no hard clipping ridge at zero relief.
    epsilon = .0005
    positive = np.where(delta <= 0, 0, np.where(delta < epsilon, delta**2/(2*epsilon), delta-epsilon/2))
    amount = np.minimum(positive*strength, maximum_mm/1000)*weights
    q = p.copy();q[:, 1] += amount
    return q, dict(movedVertices=int((amount > 1e-12).sum()), maximumRetractionMm=float(amount.max()*1000),
                   construction='Filtered front depth chart with inward-only C1 relief and source tongue hold')


def bounded_retract(points, normals, faces, weights, length_mm=7., maximum_mm=3., prior_mm=0., direction='depth'):
    """Minimize surface curvature with a nonnegative, bounded retraction field."""
    from scipy import sparse
    from scipy.sparse.linalg import splu
    from recon.mesh_fairing import curvature_operator
    p = np.asarray(points)*1000
    w = np.asarray(weights)
    if direction == 'depth':
        w = w*smoothstep(-np.asarray(normals)[:, 1]/.25)
    elif direction != 'normal':
        raise ValueError('Retraction direction must be depth or normal')
    ids = np.flatnonzero(w > 1e-5)
    if not len(ids):
        return np.asarray(points).copy(), dict(movedVertices=0, maximumRetractionMm=0., solverIterations=0,
                                              direction=direction, construction='Empty protected domain')
    lap, mass, current_normals = curvature_operator(p, faces)
    outward = current_normals if direction == 'normal' else np.broadcast_to([0., -1., 0.], p.shape)
    rows = np.asarray(abs(lap[:, ids]).sum(axis=1)).ravel() > 0
    a = lap[rows][:, ids]
    residual = lap[rows]@p
    matrix = sparse.diags(mass[ids]/length_mm**4, format='csc')
    rhs = (mass[ids]/length_mm**4)*(prior_mm*w[ids])
    for k in range(3):
        component = a.multiply(outward[ids, k][None, :])
        matrix = matrix+component.T@component
        rhs += component.T@residual[:, k]
    scale = float(np.median(matrix.diagonal()));matrix /= scale;rhs /= scale
    rho = .1;solve = splu(matrix+sparse.eye(len(ids), format='csc')*rho).solve
    value = np.zeros(len(ids));dual = value.copy();upper = maximum_mm*w[ids]
    for iteration in range(4000):
        delta = solve(rhs+rho*(value-dual));old = value
        relaxed = 1.6*delta-.6*old
        value = np.clip(relaxed+dual, 0., upper);dual += relaxed-value
        primal = float(abs(delta-value).max());dual_residual = float(rho*abs(value-old).max())
        if max(primal, dual_residual) < .001:
            break
        if iteration%50 == 49:
            change = 2. if primal > 10*dual_residual else (.5 if dual_residual > 10*primal else 1.)
            if change != 1.:
                rho *= change;dual /= change
                solve = splu(matrix+sparse.eye(len(ids), format='csc')*rho).solve
    if max(primal, dual_residual) >= .001:
        raise ValueError('Bounded retraction did not converge')
    q = np.asarray(points).copy();q[ids] -= outward[ids]*value[:, None]/1000
    return q, dict(movedVertices=int((value > 1e-9).sum()), maximumRetractionMm=float(value.max()),
                   solverIterations=iteration+1, primalResidualMm=primal, dualResidualMm=dual_residual,
                   direction=direction, construction='Bounded curvature minimization on the connected native surface, retraction only')


def apply_bound_patch(spec, points):
    selected = spec.get('subtractiveFacePatch')
    if not selected:
        return points
    path = Path(selected['file'])
    if hashlib.sha256(path.read_bytes()).hexdigest() != selected['sha256']:
        raise ValueError('Subtractive face patch hash changed')
    patch = np.load(path)
    ids = patch['indices']
    if (ids.ndim != 1 or not np.issubdtype(ids.dtype, np.integer) or
            len(np.unique(ids)) != len(ids) or np.any(ids < 0) or np.any(ids >= len(points)) or
            patch['source'].shape != (len(ids), 3) or patch['target'].shape != (len(ids), 3) or
            not np.isfinite(patch['source']).all() or not np.isfinite(patch['target']).all()):
        raise ValueError('Subtractive patch contains invalid vertices')
    if np.max(np.linalg.norm(points[ids]-patch['source'], axis=1)) > 2e-7:
        raise ValueError('Subtractive patch does not match the native 603 source')
    result = points.copy()
    result[ids] = patch['target']
    return result
