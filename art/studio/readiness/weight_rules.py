"""Authored surface weights and planted-surface measurements, independent of Blender."""
import numpy as np
import heapq


def attachment_fade(points, edges, mask, width=0.006):
    """Distance along a labeled surface from its attachment to the surrounding skin."""
    edge_mask = mask[edges]
    border = edges[edge_mask[:, 0] != edge_mask[:, 1]].ravel()
    border = border[mask[border]]
    distance = np.full(len(points), np.inf)
    distance[border] = 0
    adjacency = {}
    for a, b in edges[edge_mask.all(axis=1)]:
        length = float(np.linalg.norm(points[a]-points[b]))
        adjacency.setdefault(int(a), []).append((int(b), length))
        adjacency.setdefault(int(b), []).append((int(a), length))
    queue = [(0., int(i)) for i in np.unique(border)]
    heapq.heapify(queue)
    while queue:
        d, i = heapq.heappop(queue)
        if d > distance[i] or d >= width:
            continue
        for j, length in adjacency.get(i, []):
            if d+length < distance[j]:
                distance[j] = d+length
                heapq.heappush(queue, (d+length, j))
    t = np.clip(distance/width, 0, 1)
    return t*t*(3-2*t)


def part_chain_weights(points, weights, names, bones, part_ids, part_keys, edges=None, base_weights=None):
    """Bind labeled tongue skin to its chain, fading at its attached root.

    Labels come from the unchanged build, not a spatial guess that could include an upper lip.
    Bone weights interpolate along the chain's length. The root fades to its jaw parent.
    """
    out = weights.copy()
    for part in sorted({b['weightPart'] for b in bones if 'weightPart' in b}):
        chain = [b for b in bones if b.get('weightPart') == part]
        mask = part_ids == list(part_keys).index(part)
        if not mask.any():
            raise ValueError(f'No build vertices labeled {part}')
        root = np.asarray(chain[0]['head'], float)
        tip = np.asarray(chain[-1]['tail'], float)
        # A transferred rig provides the saved pre-authoring rows for an exact replacement.
        for b in chain:
            col = names.index(b['name'])
            out[:, names.index(chain[0]['parent'])] += out[:, col]
            out[:, col] = 0
        # Retraction fades from the back attachment, independent of the tongue's thickness.
        # A projection onto a sloping bone gives the underside weight ahead of the root.
        t = np.clip((points[mask, 1]-root[1])/(tip[1]-root[1]), 0, 1)
        fade = np.clip(t/0.25, 0, 1)
        fade = fade*fade*(3-2*fade)
        if edges is not None:
            fade *= attachment_fade(points, edges, mask)[mask]
        if base_weights is not None:
            out[mask] = base_weights[mask]
        out[mask] *= 1-fade[:, None]
        # Two bones form a short flexible chain rather than a rigid tongue paddle.
        mix = np.clip((t-0.25)/0.5, 0, 1) if len(chain) == 2 else np.zeros_like(t)
        for b, share in zip(chain, (1-mix, mix)):
            out[mask, names.index(b['name'])] += fade*share
    return out


def planted_surface(rest, posed, masks, offsets=None):
    """Maximum 3D contact-patch error from the intended stance offset, in meters."""
    return {name: float(np.max(np.linalg.norm(posed[mask]-rest[mask]
                                            -np.asarray((offsets or {}).get(name, [0, 0, 0])), axis=1)))
            for name, mask in masks.items() if np.any(mask)}


def ownership_summary(points, weights, names, part_ids, part_keys, regions, families):
    """Measure only the anatomy regions and bone families declared by the skeleton."""
    out = {}
    for region, definition in regions.items():
        mask = (part_ids == list(part_keys).index(definition['part']) if definition['part'] in part_keys
                else np.zeros(len(part_ids), bool))
        for axis, bounds in enumerate(definition.get('box', [])):
            if bounds[0] is not None:
                mask &= points[:, axis] >= bounds[0]
            if bounds[1] is not None:
                mask &= points[:, axis] <= bounds[1]
        out[region] = {'vertices': int(mask.sum())}
        for family, members in families.items():
            cols = [i for i, name in enumerate(names) if name in members]
            values = weights[mask][:, cols].sum(1)
            out[region][family+'Min'] = float(values.min()) if len(values) else None
            out[region][family+'Max'] = float(values.max()) if len(values) else None
    return out


def contact_masks(points, chain_weights, chain_names, stance_contacts):
    """Sample declared stance chains when they exist, without assuming quadruped anatomy."""
    out = {}
    for chain in sorted({c for cs in stance_contacts.values() for c in cs}):
        if chain not in chain_names:
            continue
        member = chain_weights[:, chain_names.index(chain)] > 0.8
        if member.any():
            out[chain] = member & (points[:, 2] < points[member, 2].min()+0.001)
    return out
