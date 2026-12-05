"""Smooth constrained single-crest falls in millimeter-based Bernstein controls."""
from math import comb
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, minimize


def fall_problem(degree, span_mm, half_width_mm, endpoint_height_mm, endpoint_slope,
                 endpoint_curvature_per_mm, height_mm=2.8, peak_control=None):
    """C2 crest/end, exact half-height, and a concave or unimodal-speed fall."""
    n, span, height = degree, span_mm, height_mm
    if n < 6 or not 0 < half_width_mm < span or not 0 <= endpoint_height_mm < height:
        raise ValueError('Invalid fall dimensions')
    fixed = {0:height, 1:height, 2:height, n:endpoint_height_mm,
             n-1:endpoint_height_mm-endpoint_slope*span/n,
             n-2:endpoint_height_mm-2*endpoint_slope*span/n+endpoint_curvature_per_mm*span**2/(n*(n-1))}
    d1 = np.diff(np.eye(n+1), axis=0)
    d2 = np.diff(np.eye(n+1), n=2, axis=0)
    if peak_control is None:
        shape = np.vstack([d1, d2])
    else:
        if not 1 <= peak_control < n-1: raise ValueError('Invalid speed peak control')
        shape = np.vstack([d1, d2[:peak_control], -d2[peak_control:]])
    t = half_width_mm/span
    basis = np.array([comb(n,j)*t**j*(1-t)**(n-j) for j in range(n+1)])
    equality = np.vstack([[np.eye(n+1)[j] for j in fixed], basis])
    target = np.append(list(fixed.values()), height*.5)
    return dict(fixed=fixed, equality=equality, target=target, shape=shape, height=height)


def feasible_controls(problem):
    """Return a feasible starting point, or None when width and end conflict."""
    count = len(problem['equality'][0])
    result = linprog(np.zeros(count), A_ub=problem['shape'], b_ub=np.zeros(len(problem['shape'])),
                     A_eq=problem['equality'], b_eq=problem['target'], bounds=[(0,problem['height'])]*count, method='highs')
    return result.x if result.success else None


def smooth_controls(problem, initial=None):
    """Choose a unique smooth solution instead of arbitrary LP corner controls.

    Eliminating fixed endpoints avoids redundant equality/bound constraints.
    The small positive identity term makes the quadratic strictly convex.
    """
    initial = feasible_controls(problem) if initial is None else np.asarray(initial)
    if initial is None: raise ValueError('Width and endpoint do not permit the required fall')
    count = len(initial); fixed = problem['fixed']
    free = np.array([j for j in range(count) if j not in fixed])
    constant = np.zeros(count)
    for j,value in fixed.items(): constant[j] = value
    def full(x):
        controls = constant.copy(); controls[free] = x; return controls
    d2 = np.diff(np.eye(count), n=2, axis=0); d3 = np.diff(np.eye(count), n=3, axis=0)
    quadratic = d3.T@d3+.05*d2.T@d2+1e-5*np.eye(count)
    shape, equality, target = [problem[k] for k in ['shape','equality','target']]
    af, ar = shape[:,free], -shape@constant
    active = np.linalg.norm(af, axis=1) > 1e-12
    if np.any(ar[~active] < -1e-7): raise ValueError('Fixed endpoint contradicts required shape')
    ef, er = equality[-1:,free], target[-1:]-equality[-1:]@constant
    result = minimize(lambda x:float(full(x)@quadratic@full(x)), initial[free],
                      jac=lambda x:(2*quadratic@full(x))[free],
                      constraints=[LinearConstraint(ef,er,er),LinearConstraint(af[active],-np.inf,ar[active])],
                      bounds=Bounds(0.,problem['height']),method='SLSQP',options=dict(ftol=1e-12,maxiter=1500))
    controls = full(result.x)
    if not result.success or np.max(abs(equality@controls-target)) > 1e-7 or np.max(shape@controls) > 1e-7:
        raise ValueError('Smooth fall optimization failed: '+result.message)
    return controls


def evaluate(controls, fraction):
    t = np.clip(np.asarray(fraction), 0., 1.); degree = len(controls)-1
    return sum(value*comb(degree,j)*t**j*(1-t)**(degree-j) for j,value in enumerate(controls))
