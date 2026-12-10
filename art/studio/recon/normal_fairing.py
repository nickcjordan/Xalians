"""Bounded normal fairing against a reference normal-variation field."""
import numpy as np
from scipy import sparse


class NormalVariationObjective:
    """Differentiate connected area normals and two diffusion scales exactly."""

    def __init__(self, faces, count, cells, baseline, allowance_deg=.45, fine=8, coarse=128):
        self.faces = np.asarray(faces, int)
        self.cells = np.asarray(cells, int)
        self.baseline = np.radians(np.asarray(baseline))
        self.allowance = np.radians(allowance_deg)
        self.fine, self.coarse = fine, coarse
        f = self.faces
        edges = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1), axis=0)
        a, b = edges.T
        graph = sparse.coo_matrix((np.ones(2*len(a)), (np.r_[a, b], np.r_[b, a])), shape=(count, count)).tocsr()
        average = sparse.diags(1/np.maximum(np.asarray(graph.sum(axis=1)).ravel(), 1))@graph
        self.diffuse = .5*(sparse.eye(count)+average)
        self.transpose = self.diffuse.T.tocsr()
        valid = self.cells >= 0
        self.valid = valid
        self.counts = np.bincount(self.cells[valid])

    @staticmethod
    def normalize(value):
        length = np.maximum(np.linalg.norm(value, axis=1, keepdims=True), 1e-15)
        return value/length, length

    @staticmethod
    def normalize_gradient(gradient, normalized, length):
        return (gradient-normalized*np.sum(gradient*normalized, axis=1, keepdims=True))/length

    def value_gradient(self, points):
        p = np.asarray(points, float)
        a, b, c = self.faces.T
        u, v = p[b]-p[a], p[c]-p[a]
        normals = np.zeros_like(p)
        cross = np.cross(u, v)
        for ids in (a, b, c):
            np.add.at(normals, ids, cross)
        unit, normal_length = self.normalize(normals)
        current = unit
        for _ in range(self.fine):
            current = self.diffuse@current
        nf, lf = self.normalize(current)
        for _ in range(self.coarse-self.fine):
            current = self.diffuse@current
        nc, lc = self.normalize(current)
        dot = np.clip(np.sum(nf*nc, axis=1), -1+1e-14, 1-1e-14)
        angle = np.arccos(dot)
        valid = self.valid
        mean = np.bincount(self.cells[valid], weights=(angle-self.baseline)[valid], minlength=len(self.counts))/np.maximum(self.counts, 1)
        excess = np.maximum(mean-self.allowance, 0.)
        value = .5*np.sum(excess**2)
        derivative = np.zeros(len(p))
        derivative[valid] = excess[self.cells[valid]]/self.counts[self.cells[valid]]
        scalar = -derivative/np.sqrt(1-dot**2)
        gf = self.normalize_gradient(scalar[:, None]*nc, nf, lf)
        gc = self.normalize_gradient(scalar[:, None]*nf, nc, lc)
        for _ in range(self.coarse-self.fine):
            gc = self.transpose@gc
        gradient = gf+gc
        for _ in range(self.fine):
            gradient = self.transpose@gradient
        gradient = self.normalize_gradient(gradient, unit, normal_length)
        face_gradient = gradient[a]+gradient[b]+gradient[c]
        gb, gd = np.cross(v, face_gradient), np.cross(face_gradient, u)
        result = np.zeros_like(p)
        for ids, g in ((a, -gb-gd), (b, gb), (c, gd)):
            np.add.at(result, ids, g)
        return float(value), result


def bounded_normal_fairing(points_mm, faces, normals, support, cells, baseline,
                          maximum_mm=.5, allowance_deg=.45, iterations=150, callback=None,
                          smoothing_steps=32, fine=8, coarse=128, additional_scales=()):
    """Optimize bounded normal relief, optionally against several scales together."""
    from scipy.optimize import minimize
    p = np.asarray(points_mm, float)
    n = np.array(normals, float, copy=True)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
    support = np.asarray(support)
    ids = np.flatnonzero(support > 1e-6)
    if not len(ids):
        return p.copy(), dict(iterations=0, success=True, message='Exact held domain',
                              objective=0., maximumCorrectionMm=0.)
    objective = NormalVariationObjective(faces, len(p), cells, baseline, allowance_deg,
                                         fine=fine, coarse=coarse)
    objectives = [objective]+[
        NormalVariationObjective(faces, len(p), cells, scale['baseline'],
                                 scale.get('allowance_deg', allowance_deg),
                                 fine=scale['fine'], coarse=scale['coarse'])
        for scale in additional_scales]
    def field(value):
        full = np.zeros(len(p))
        full[ids] = value
        for _ in range(smoothing_steps):
            full = objective.diffuse@full
        return full*support
    def evaluate(value):
        amount = field(value)
        q = p+n*amount[:, None]
        loss, gradient = objective.value_gradient(q)
        for other in objectives[1:]:
            other_loss, derivative = other.value_gradient(q)
            loss += other_loss
            gradient += derivative
        # This tiny motion cost selects a small correction among smooth fits.
        loss += 1e-8*np.mean(value**2)
        gradient = np.sum(gradient*n, axis=1)*support
        for _ in range(smoothing_steps):
            gradient = objective.transpose@gradient
        gradient = gradient[ids]+2e-8*value/len(ids)
        return loss, gradient
    upper = np.full(len(ids), maximum_mm)
    result = minimize(evaluate, np.zeros(len(ids)), jac=True, method='L-BFGS-B',
                      bounds=list(zip(-upper, upper)), callback=callback,
                      options=dict(maxiter=iterations, ftol=1e-13, gtol=1e-8, maxcor=12))
    amount = field(result.x)
    q = p+n*amount[:, None]
    return q, dict(iterations=int(result.nit), success=bool(result.success), message=str(result.message),
                   objective=float(result.fun), smoothingSteps=smoothing_steps,
                   maximumCorrectionMm=float(abs(amount).max(initial=0)))
