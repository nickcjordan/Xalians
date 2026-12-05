"""Opt-in removal of tiny closed extraction slivers from independent meshes."""
from collections import Counter
import numpy as np


def prune_closed_slivers(points, faces, max_vertices, max_span):
    """Keep the largest component and every component outside explicit limits.

    Open pieces are retained so the ordinary topology gate still rejects them.
    No retained point is moved and no retained face is retriangulated.
    """
    if max_vertices < 1 or not np.isfinite(max_span) or max_span <= 0.:
        raise ValueError('Sliver limits must be positive')
    points = np.asarray(points)
    parent = np.arange(len(points))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return int(i)
    for face in faces:
        anchor = root(face[0])
        for vertex in face[1:]:
            other = root(vertex)
            if anchor != other:parent[other] = anchor
    labels = np.array([root(i) for i in range(len(points))])
    ids, counts = np.unique(labels, return_counts=True)
    largest = ids[np.argmax(counts)]
    keep = np.ones(len(points), bool)
    removed = []
    for component, count in zip(ids, counts):
        if component == largest or count > max_vertices:continue
        vertices = np.flatnonzero(labels == component)
        span = np.ptp(points[vertices], axis=0)
        if span.max() > max_span:continue
        component_faces = [face for face in faces if labels[face[0]] == component]
        edges = Counter(tuple(sorted((face[i], face[(i+1) % len(face)]))) for face in component_faces for i in range(len(face)))
        if not edges or any(count != 2 for count in edges.values()):continue
        keep[vertices] = False
        removed.append(dict(vertices=int(len(vertices)), faces=len(component_faces), span=span.tolist(),
                            minimum=points[vertices].min(axis=0).tolist(), maximum=points[vertices].max(axis=0).tolist()))
    mapping = np.cumsum(keep)-1
    retained_faces = [tuple(int(mapping[i]) for i in face) for face in faces if keep[face[0]]]
    report = dict(originalComponents=len(ids), removedClosedSlivers=removed, retainedComponents=int(len(ids)-len(removed)),
                  removedVertices=int(np.count_nonzero(~keep)), maxVertices=int(max_vertices), maxSpan=float(max_span))
    return points[keep], retained_faces, report
