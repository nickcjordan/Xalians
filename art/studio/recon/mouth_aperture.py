"""Current-mesh aperture holds leave the external lip and chin free to blend."""
import numpy as np
import parts
from parts.common import smax
from recon.snout_fit import inverse


def silhouette_edges(points, faces, directions):
    """Edges separating opposite-facing triangles in any requested view."""
    p, f = np.asarray(points), np.asarray(faces, int)
    normals = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
    edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    owners = np.tile(np.arange(len(f)), 3)
    edges = np.sort(edges, axis=1)
    order = np.lexsort((edges[:, 1], edges[:, 0]))
    edges, owners = edges[order], owners[order]
    pair = np.flatnonzero(np.all(edges[1:] == edges[:-1], axis=1))
    chosen = np.zeros(len(pair), bool)
    for direction in directions:
        sign = normals@np.asarray(direction)
        a, b = sign[owners[pair]], sign[owners[pair+1]]
        chosen |= (a*b <= 0)&((abs(a)+abs(b)) > 1e-20)
    return edges[pair[chosen]]


def candidates(points, faces, facial, mouth_config, directions):
    """Current silhouettes in aperture air, before any visibility decision."""
    p = np.asarray(points)
    result = []
    cavity = parts.instances(dict(parts=[dict(a, op='add') for a in facial['parts']
                                        if a['part'] == 'mouth' and a.get('op') == 'carve']))
    pads = parts.instances(dict(parts=[a for a in facial['parts']
                                      if a.get('role') == 'aperture-roof-support']))
    for direction in directions:
        edges = silhouette_edges(p, faces, [direction])
        mid = p[edges].mean(axis=1)
        roi = ((abs(mid[:, 0]) < .055)&(mid[:, 1] < -.205)
               &(mid[:, 2] > .333)&(mid[:, 2] < .395))
        edges, mid = edges[roi], mid[roi]
        query = inverse(mid, mouth_config)
        air = parts.union_at(cavity, query)
        if pads:
            air = smax(air, -parts.union_at(pads, query), .003)
        result.append((direction, edges[air < .0015]))
    return result


def visible_edges(points, edges, direction, ray_cast, tolerance=.00035):
    """Reject contours hidden behind another part of the current skin."""
    p = np.asarray(points)
    d = np.asarray(direction, float)
    d /= np.linalg.norm(d)
    keep = []
    for edge in edges:
        mid = p[edge].mean(axis=0)
        hit = ray_cast(mid-d*.5, d)
        if hit is not None and np.linalg.norm(np.asarray(hit)-mid) <= tolerance:
            keep.append(edge)
    return np.asarray(keep, int).reshape(-1, 2)


def aperture_vertices(points, faces, facial, mouth_config, directions, visible_vertices=None):
    """Hold the current inner opening instead of the entire old lip roll."""
    from recon.oral_material import interior_faces
    p = np.asarray(points)
    if visible_vertices is None or np.shape(visible_vertices) != (len(p),):
        raise ValueError('Aperture holds require a current-mesh visibility mask')
    oral = interior_faces(p, facial, mouth_config)
    sets = candidates(p, faces, facial, mouth_config, directions)
    edges = np.concatenate([e for _, e in sets])
    # The external chin silhouette lies outside the aperture volume and cannot
    # become a hold simply because it is close to the opening in projection.
    contour = np.zeros(len(p), bool)
    contour[np.unique(edges)] = True
    contour &= np.asarray(visible_vertices, bool)
    return oral|contour, dict(oralVertices=int(oral.sum()), apertureVertices=int(contour.sum()),
                              candidateEdges=len(edges), method='Visible current inner-air silhouettes plus explicit oral-wall holds; external lip flank free')
