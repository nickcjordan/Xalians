"""Compare mesoscale skin normal variation on matching native topologies."""
import numpy as np
from scipy import sparse


def normal_variation(points, faces, fine_steps=8, coarse_steps=128):
    """Return a per-vertex shading-break map in degrees, above voxel noise.

    Area normals are diffused on the connected triangle graph at two scales.
    The angle between those normals measures small ridges and terraces while
    suppressing submillimeter triangulation noise. No candidate is used to
    define regions, scales, or the reference map.
    """
    p = np.asarray(points, float)
    f = np.asarray(faces, int)
    edges = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]],
                                              f[:, [2, 0]]]), axis=1), axis=0)
    a, b = edges.T
    graph = sparse.coo_matrix((np.ones(2*len(a)), (np.r_[a, b], np.r_[b, a])),
                              shape=(len(p), len(p))).tocsr()
    average = sparse.diags(1/np.maximum(np.asarray(graph.sum(axis=1)).ravel(), 1))@graph
    normals = np.zeros_like(p)
    cross = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
    for k in range(3):
        np.add.at(normals, f[:, k], cross)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-15)
    for _ in range(fine_steps):
        normals = .5*(normals+average@normals)
    fine = normals/np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-15)
    for _ in range(coarse_steps-fine_steps):
        normals = .5*(normals+average@normals)
    coarse = normals/np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-15)
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(fine, coarse), axis=1),
                                np.sum(fine*coarse, axis=1)))


def face_regions(points):
    x, y, z = np.asarray(points).T
    anterior = y < -.17
    return {
        'forehead': anterior & (abs(x) < .077) & (z > .481) & (z < .532),
        'bridge': anterior & (abs(x) < .019) & (z > .432) & (z < .491),
        'lower_cheeks': anterior & (abs(x) > .025) & (abs(x) < .106) & (z > .391) & (z < .414),
        'outer_cheeks': (y < -.13) & (abs(x) > .079) & (abs(x) < .123) & (z > .405) & (z < .472),
        'muzzle_sides': anterior & (abs(x) > .055) & (abs(x) < .11) & (z > .372) & (z < .401),
    }


def compare_maps(source, baseline, candidate, regions, cell_mm=5., allowance_deg=.75):
    """Fail a coherent 5 mm region with excess mean normal variation.

    A cell needs 12 samples. The fixed angular allowance prevents a few noisy
    triangles from failing a smooth surface. Summary and worst cells retain
    physical coordinates so every failure can be inspected in the renders.
    """
    p = np.asarray(source)
    base, value = np.asarray(baseline), np.asarray(candidate)
    cells = np.floor(p*1000/cell_mm).astype(int)
    report = dict(passGate=True, allowanceDegrees=allowance_deg, cellMm=cell_mm, regions={})
    for name, mask in regions.items():
        ids = np.flatnonzero(mask)
        if not len(ids):
            continue
        unique, inverse, count = np.unique(cells[ids], axis=0, return_inverse=True, return_counts=True)
        excess = np.bincount(inverse, weights=(value-base)[ids])/count
        valid = count >= 12
        order = np.argsort(np.where(valid, excess, -np.inf))[-5:][::-1]
        worst = [dict(centerMm=((unique[k]+.5)*cell_mm).tolist(),
                      excessDegrees=float(excess[k]), samples=int(count[k])) for k in order if valid[k]]
        maximum = max((c['excessDegrees'] for c in worst), default=0.)
        allowance = allowance_deg[name] if isinstance(allowance_deg, dict) else allowance_deg
        ok = maximum <= allowance
        report['regions'][name] = dict(baselineP95Degrees=float(np.percentile(base[ids], 95)),
                                      candidateP95Degrees=float(np.percentile(value[ids], 95)),
                                      maximumCellExcessDegrees=maximum, allowanceDegrees=float(allowance),
                                      passGate=ok, worstCells=worst)
        report['passGate'] &= ok
    report['worstRegionExcessDegrees'] = max((v['maximumCellExcessDegrees']
                                              for v in report['regions'].values()), default=0.)
    return report


def calibrated_allowances(points, baseline, rebuilt, regions, margin_deg=.75):
    """Bind each regional tolerance to an actual unchanged rebuild plus margin."""
    noise = compare_maps(points, baseline, rebuilt, regions, allowance_deg=0.)
    allowances = {name: max(0., value['maximumCellExcessDegrees'])+margin_deg
                  for name, value in noise['regions'].items()}
    return allowances, noise
