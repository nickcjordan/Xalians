"""Fair a bounded posterior skin patch while retaining a measured held domain."""
import hashlib
from pathlib import Path

import numpy as np


def bounded_fairing(points_mm, faces, support, length_mm=7., maximum_mm=3.,
                    outward_mm=.35):
    """Fit connected curvature, then bound motion with a smooth support collar.

    Bound normal relief smoothly rather than rescaling a vector at its zero
    crossing. A separate exact volume and silhouette check remains necessary.
    Reserve .15 mm of the displacement budget for tangential motion.
    """
    from recon.mesh_fairing import fair_mesh_cotangent, curvature_operator
    p = np.asarray(points_mm, float)
    w = np.asarray(support, float)
    if w.shape != (len(p),) or not np.isfinite(w).all() or np.any((w < 0) | (w > 1)):
        raise ValueError('Support must contain one finite unit weight per vertex')
    if not 0 <= outward_mm <= maximum_mm-.15 or maximum_mm <= .15 or length_mm <= 0:
        raise ValueError('Positive scale and ordered displacement bounds required')
    free = w > 1e-8
    if not free.any():
        return p.copy(), dict(maximumMoveMm=0., movedVertices=0)
    q, report = fair_mesh_cotangent(p, faces, free, length_mm)
    _, _, normals = curvature_operator(p, faces)
    from scipy import sparse
    f = np.asarray(faces, int)
    edges = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]],
                                              f[:, [2, 0]]]), axis=1), axis=0)
    a, b = edges.T
    graph = sparse.coo_matrix((np.ones(2*len(a)), (np.r_[a, b], np.r_[b, a])),
                              shape=(len(p), len(p))).tocsr()
    average = sparse.diags(1/np.maximum(np.asarray(graph.sum(axis=1)).ravel(), 1))@graph
    for _ in range(16):
        normals = .5*(normals+average@normals)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-15)
    delta = q-p
    signed = np.einsum('ij,ij->i', delta, normals)
    tangent = delta-normals*signed[:, None]
    tangent_length = np.linalg.norm(tangent, axis=1)
    tangent *= (.15*np.tanh(tangent_length/.15)/np.maximum(tangent_length, 1e-15))[:, None]
    limit = np.where(signed > 0, max(outward_mm, 1e-15), maximum_mm-.15)
    normal = limit*np.tanh(signed/limit)
    delta = (normals*normal[:, None]+tangent)*w[:, None]
    q = p+delta
    report.update(maximumMoveMm=float(np.linalg.norm(delta, axis=1).max()),
                  movedVertices=int((np.linalg.norm(delta, axis=1) > 1e-10).sum()),
                  maximumOutwardNormalMm=float(np.maximum(np.einsum('ij,ij->i', delta, normals), 0).max(initial=0)))
    return q, report


def apply_patch(points, faces, config):
    """Apply an exact hash-bound native patch after all earlier skin repairs."""
    path = Path(config['file'])
    if hashlib.sha256(path.read_bytes()).hexdigest() != config['sha256']:
        raise ValueError('Posterior skin patch hash changed')
    p = np.asarray(points)
    with np.load(path) as patch:
        ids, source, target = patch['indices'], patch['source'], patch['target']
        if (ids.ndim != 1 or not np.issubdtype(ids.dtype, np.integer)
                or len(np.unique(ids)) != len(ids) or np.any(ids < 0) or np.any(ids >= len(p))
                or source.shape != (len(ids), 3) or target.shape != source.shape
                or not np.isfinite(source).all() or not np.isfinite(target).all()):
            raise ValueError('Invalid posterior skin patch')
        if hashlib.sha256(p.astype(np.float32).tobytes()).hexdigest() != config['sourceVerticesSha256']:
            raise ValueError('Posterior patch requires its exact source skin')
        if hashlib.sha256(np.asarray(faces, np.int32).tobytes()).hexdigest() != config['sourceFacesSha256']:
            raise ValueError('Posterior patch requires its exact source topology')
        if not np.array_equal(p[ids].astype(np.float32), source.astype(np.float32)):
            raise ValueError('Posterior patch source vertices changed')
        result = p.copy()
        result[ids] = target
    return result
