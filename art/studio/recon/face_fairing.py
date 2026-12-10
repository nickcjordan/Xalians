"""Constrained thin-plate fairing of one face chart, with exact held anatomy."""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve


def fair_depth(depth, free, spacing_mm, length_mm, max_fill_mm=None, max_retraction_mm=None):
    """Minimize squared Laplacian plus a physical screened data term.

    Fixed chart samples supply both position and tangent boundary conditions.
    All unknowns are solved together, so the bridge is one saddle and there is
    no independently terminated eye, cheek, or muzzle patch.
    """
    depth = np.asarray(depth, float)
    free = np.asarray(free, bool)
    if depth.shape != free.shape or not np.isfinite(depth).all():
        raise ValueError('A finite depth chart and matching free mask are required')
    if spacing_mm <= 0 or length_mm <= 0:
        raise ValueError('Spacing and fairing length must be positive')
    nx, nz = depth.shape
    def second(n):
        return sparse.diags([np.ones(n-1), -2*np.ones(n), np.ones(n-1)], [-1, 0, 1], format='csr')
    lap = sparse.kronsum(second(nz), second(nx), format='csr')
    indices = np.flatnonzero(free.ravel())
    result = depth.copy()
    if not len(indices):
        return result
    # Rows next to the free domain measure curvature on both sides of a join.
    active = np.asarray(abs(lap[:, indices]).sum(axis=1)).ravel() > 0
    a = lap[active][:, indices]
    alpha = (spacing_mm/length_mm)**4
    residual = lap[active]@depth.ravel()
    matrix = (a.T@a+sparse.eye(len(indices), format='csc')*alpha).tocsc()
    rhs = -a.T@residual
    delta = spsolve(matrix, rhs)
    if max_fill_mm is not None or max_retraction_mm is not None:
        from scipy.sparse.linalg import factorized
        lower = -max_fill_mm if max_fill_mm is not None else -np.inf
        upper = max_retraction_mm if max_retraction_mm is not None else np.inf
        rho = 1.
        solve = factorized(matrix+sparse.eye(len(indices), format='csc')*rho)
        bounded = np.clip(delta, lower, upper)
        dual = np.zeros_like(delta)
        for iteration in range(5000):
            delta = solve(rhs+rho*(bounded-dual))
            previous = bounded
            bounded = np.clip(delta+dual, lower, upper)
            dual += delta-bounded
            primal = abs(delta-bounded).max()
            dual_residual = rho*abs(bounded-previous).max()
            if max(primal, dual_residual) < 2e-4:
                break
            if iteration % 50 == 49:
                scale = 2. if primal > 10*dual_residual else (.5 if dual_residual > 10*primal else 1.)
                if scale != 1.:
                    rho *= scale
                    dual /= scale
                    solve = factorized(matrix+sparse.eye(len(indices), format='csc')*rho)
        else:
            raise ValueError(f'Bounded face fairing did not converge: {primal}, {dual_residual}')
        delta = bounded
    result.ravel()[indices] += delta
    return result


def graph_mean_curvature(depth_mm, spacing_mm, sigma_mm=.75):
    """Mean curvature of a smoothed measured graph, in inverse millimeters."""
    from scipy.ndimage import gaussian_filter
    d = gaussian_filter(np.asarray(depth_mm, float), sigma_mm/spacing_mm)
    fx, fz = np.gradient(d, spacing_mm)
    fxx, fxz = np.gradient(fx, spacing_mm)
    _, fzz = np.gradient(fz, spacing_mm)
    return ((1+fz*fz)*fxx-2*fx*fz*fxz+(1+fx*fx)*fzz)/(2*(1+fx*fx+fz*fz)**1.5)
