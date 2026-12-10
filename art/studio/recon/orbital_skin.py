"""Local contact adaptation on a frozen skin, with geodesic support."""
import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from recon.subtractive_fairing import smoothstep
from recon.mesh_fairing import curvature_operator


def mirrored_contact_displacement(points, center, forward):
    """Shrink and seat a contact with an odd, smooth medial continuation."""
    p = np.asarray(points, float)
    folded = p.copy()
    folded[:, 0] = abs(folded[:, 0])
    center = np.asarray(center)
    displacement = -.1*(folded-center)-np.asarray(forward)*.002
    odd = np.sign(p[:, 0])*smoothstep(abs(p[:, 0])/.015)
    displacement[:, 0] = -.1*p[:, 0]+.1*center[0]*odd
    return displacement


def contact_ring(points, faces, reference, width_mm=24.):
    """Measure the connected skin distance from the authored contact margin."""
    p = np.asarray(points)
    f = np.asarray(faces, int)
    center, axis, forward, up = [np.asarray(reference[k]) for k in ('center', 'axis', 'forward', 'up')]
    phi = np.arange(len(reference['contactRadius']))*2*np.pi/len(reference['contactRadius'])
    radial = np.cos(phi)[:, None]*axis+np.sin(phi)[:, None]*up
    margin = (center+radial*np.asarray(reference['contactRadius'])[:, None]
              +forward*np.asarray(reference['contactDepth'])[:, None]+up*reference['offset'])
    margin = np.concatenate([margin, margin*[-1, 1, 1]])
    seeds = np.unique(cKDTree(p).query(margin)[1])
    edges = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1), axis=0)
    a, b = edges.T
    length = np.linalg.norm(p[a]-p[b], axis=1)*1000
    graph = sparse.coo_matrix((np.r_[length, length], (np.r_[a, b], np.r_[b, a])),
                              shape=(len(p), len(p))).tocsr()
    distance = dijkstra(graph, directed=False, indices=seeds, min_only=True)
    folded = p.copy()
    folded[:, 0] = abs(folded[:, 0])
    rel = folded-center
    h, v = rel@axis, rel@up-reference['offset']
    angle = np.arctan2(v, h) % (2*np.pi)
    radius = np.interp(angle, np.r_[phi, 2*np.pi], np.r_[reference['contactRadius'], reference['contactRadius'][0]])
    inside = ((np.hypot(h, v) < radius)&(rel@forward > -.018)&(p[:, 1] < -.14)
              &np.isfinite(distance))
    return distance, inside


def adapt_contact(points, faces, reference, hold, width_mm=38., fair_length_mm=12.):
    """Hold concealed anchors and minimize curvature variation in a C2 ring."""
    p = np.asarray(points, float)
    distance, inside = contact_ring(p, faces, reference, width_mm)
    w = 1-smoothstep(np.maximum(distance-1., 0)/(width_mm-1.))
    w[inside] = 1.
    anatomy_taper = smoothstep(np.asarray(hold))
    w *= anatomy_taper
    # Both medial supports overlap. Their lateral field must be a smooth odd
    # function, with exactly zero displacement on the symmetry plane.
    displacement = mirrored_contact_displacement(p, reference['center'], reference['forward'])
    q = p+displacement*w[:, None]
    # Solve total surface curvature with exact transformed contact and fixed
    # native outer anatomy. Adjoining fixed rows constrain boundary tangents.
    core = inside & (distance > 20.) & (w > .99999)
    free = (w > 1e-7)&~core
    ids = np.flatnonzero(free)
    lap, mass, _ = curvature_operator(p*1000, faces)
    # Minimize variation of curvature, so a smooth source curvature can
    # continue through a fixed boundary instead of ending in a plateau.
    f = np.asarray(faces, int)
    edges = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1), axis=0)
    a0, b0 = edges.T
    spacing = np.maximum(np.linalg.norm((p[a0]-p[b0])*1000, axis=1), .2)
    gradient = sparse.coo_matrix((np.r_[1/spacing, -1/spacing],
                                 (np.r_[np.arange(len(edges)), np.arange(len(edges))], np.r_[a0, b0])),
                                shape=(len(edges), len(p))).tocsr()
    lap = gradient@sparse.diags(1/np.sqrt(mass))@lap
    rows = np.asarray(abs(lap[:, ids]).sum(axis=1)).ravel() > 0
    # Include the terminal taper in the optimization basis. Tapering a solved
    # correction afterward would reintroduce curvature at the falloff collar.
    taper = smoothstep((width_mm-distance[ids])/10.)
    taper[inside[ids]] = 1.
    taper *= anatomy_taper[ids]
    a = lap[rows][:, ids].multiply(taper[None, :])
    fidelity = mass[ids]/fair_length_mm**6
    matrix = (a.T@a+sparse.diags(fidelity)).tocsc()
    delta = splu(matrix).solve(-a.T@(lap[rows]@(q*1000)))
    # A quintic terminal collar gives zero displacement and two zero
    # derivatives at the outer support boundary.
    q[ids] += delta*taper[:, None]/1000
    outside = ~inside & (distance >= width_mm)
    return q, dict(widthMm=width_mm, fairLengthMm=fair_length_mm,
                   ringVertices=int((w > 0).sum()), coreVertices=int(core.sum()),
                   concealedSocketVertices=int(inside.sum()),
                   externalRingVertices=int(((w > 0)&~inside).sum()),
                   concealedSocketMaximumMoveMm=float(np.linalg.norm(q[inside]-p[inside], axis=1).max(initial=0)*1000),
                   maximumMoveMm=float(np.linalg.norm(q-p, axis=1).max()*1000),
                   outsideRingMaximumMoveMm=float(np.linalg.norm(q[outside]-p[outside], axis=1).max(initial=0)*1000)), distance, w
