"""Authored surface weights and planted-surface measurements, independent of Blender."""
import numpy as np
import heapq


def weight_batches(column, precision=10000):
    """Group positive equal weights once instead of scanning all vertices per level."""
    levels = np.round(column*precision).astype(np.int32) if precision else np.asarray(column)
    indices = np.flatnonzero(levels > 0)
    if not len(indices):
        return
    order = indices[np.argsort(levels[indices], kind='stable')]
    start = np.r_[0, np.flatnonzero(np.diff(levels[order]))+1]
    end = np.r_[start[1:], len(order)]
    for first, last in zip(start, end):
        value = levels[order[first]]
        yield float(value/precision if precision else value), order[first:last].tolist()


def rigid_head_weights(points, weights, names, region):
    """Anchor the orbital skin to the same head frame as separate eyes and lids."""
    alpha = np.ones(len(points))
    for axis, key in enumerate(('x', 'y', 'z')):
        coordinate = abs(points[:, axis]) if key == 'x' else points[:, axis]
        lo, hi = region[key]
        t = np.clip((coordinate-lo)/(hi-lo), 0, 1)
        alpha *= t*t*(3-2*t)
    out = weights*(1-alpha[:, None])
    out[:, names.index('head')] += weights.sum(1)*alpha
    return out


def jaw_ownership(points, config=None):
    """Parameterize the existing mouth ownership for a rig-only refit."""
    from recon.mouth_corrective import smoothstep
    config = config or {}
    x, y, z = np.asarray(points).T
    lip = np.interp(y, [-.4, -.255, -.237, -.226, -.212, -.200, -.150, .2],
                    [.360, .362, .370, .382, .374, .367, .3604, .355])
    lip = np.minimum(lip, .370)
    floor = np.interp(y, [-.4, -.235, -.200, -.160, .2], [.295, .312, .3278, .3428, .35])
    return (smoothstep((lip-z+.007)/config.get('jawRamp', .014))*smoothstep((z-floor+.005)/.010)
            *smoothstep((config.get('jawHalfWidth', .070)-abs(x))/config.get('jawSideFade', .035))
            *smoothstep((-.170-y)/.045))


def authored_jaw_weights(points, weights, names, box, config=None):
    """Use the current mouth construction's ownership without installing a corrective."""
    lower, upper = np.asarray(box, float).T
    active = ((points >= lower) & (points <= upper)).all(1)
    values = jaw_ownership(points[active], config)
    out = weights.copy()
    distance = np.minimum(points[active]-lower, upper-points[active])
    t = np.clip(distance/np.array([.015, .025, .02]), 0, 1)
    alpha = np.prod(t*t*(3-2*t), axis=1)
    family = [names.index(name) for name in ['head', 'skull', 'occiput', 'jaw', 'tongue1', 'tongue2'] if name in names]
    mass = weights[active][:, family].sum(1)
    for col in family:
        out[active, col] *= 1-alpha
    out[active, names.index('head')] += alpha*mass*(1-values)
    out[active, names.index('jaw')] += alpha*mass*values
    return out


def root_blend_weights(points, weights, names, fields, transferred=False):
    """Replace a root's heat-weight boundary with a broad continuous skin blend.

    Each field partitions only its declared chain and parent weight. Other anatomy
    keeps its weights, and a smooth activation region protects distal joints.
    Reversed ranges make a descending smoothstep without a separate cutoff rule.
    Transferred weights already contain the field, so require a fresh solve instead
    of accumulating another blend in its partial activation region.
    """
    if fields and transferred:
        raise ValueError('Root weight fields require fresh weights, not --weights-from')
    def envelope(ramps):
        value = np.ones(len(points))
        for ramp in ramps:
            coordinate = points[:, ramp['axis']]*ramp.get('scale', 1)
            if ramp.get('absolute'):
                coordinate = np.abs(coordinate)
            lo, hi = ramp['range']
            t = np.clip((coordinate-lo)/(hi-lo), 0, 1)
            value *= t*t*(3-2*t)
        return value

    out = weights.copy()
    for field in fields:
        cols = [names.index(name) for name in field['chain']]
        parent = names.index(field['parent'])
        root = names.index(field['root']) if field.get('root') else None
        alpha = envelope(field['blend'])
        share = envelope(field['field']) if root is not None else np.zeros(len(points))
        chain_mass = out[:, cols].sum(1)
        mass = chain_mass+out[:, parent]
        if field.get('preserveChain'):
            # A root taper may release skin to its parent without recruiting new
            # skin or changing the distal joints' existing relative influences.
            share = np.minimum(share, chain_mass/np.maximum(mass, 1e-12))
            ratio = mass*share/np.maximum(chain_mass, 1e-12)
            out[:, cols] *= (1-alpha+alpha*ratio)[:, None]
        else:
            out[:, cols] *= 1-alpha[:, None]
            if root is not None:
                out[:, root] += alpha*mass*share
        out[:, parent] = (1-alpha)*out[:, parent]+alpha*mass*(1-share)
    return out


def smooth_region_weights(points, weights, names, edges, regions):
    """Diffuse root weights over surface edges, with fixed weights outside each box.

    Only the declared chain and parent partition changes. The box has a smooth
    border, and its outer rows supply fixed boundary values for the diffusion.
    """
    out = weights.copy()
    for region in regions:
        lower, upper = np.asarray(region['box'], float).T
        inside = ((points >= lower) & (points <= upper)).all(1)
        rows = np.flatnonzero(inside)
        if not len(rows):
            continue
        selected = edges[inside[edges].any(1)]
        local_rows = np.unique(np.concatenate([rows, selected.ravel()]))
        index = np.full(len(points), -1, int)
        index[local_rows] = np.arange(len(local_rows))
        e = index[selected]
        active = inside[local_rows]
        degree = np.bincount(e.ravel(), minlength=len(local_rows))
        active &= degree > 0
        degree = np.maximum(degree, 1)
        cols = [names.index(name) for name in region['chain']]
        parent = names.index(region['parent'])
        mass = out[local_rows][:, cols].sum(1)+out[local_rows, parent]
        value = out[local_rows][:, cols]/np.maximum(mass[:, None], 1e-12)
        before = value.copy()
        for _ in range(region['iterations']):
            for col in range(len(cols)):
                v = value[:, col]
                total = (np.bincount(e[:, 0], weights=v[e[:, 1]], minlength=len(v))
                         +np.bincount(e[:, 1], weights=v[e[:, 0]], minlength=len(v)))
                value[active, col] = .5*v[active]+.5*total[active]/degree[active]
        side = region.get('sideFade')
        if side:
            for col, name in enumerate(region['chain']):
                sign = side['signs'].get(name)
                if sign is not None:
                    t = np.clip(sign*points[local_rows, 0]/side['width'], 0, 1)
                    value[:, col] *= t*t*(3-2*t)
        distance = np.minimum(points[local_rows]-lower, upper-points[local_rows]).min(1)
        t = np.clip(distance/region['fade'], 0, 1)
        blend = t*t*(3-2*t)
        value = before+(value-before)*blend[:, None]
        out[np.ix_(local_rows, cols)] = mass[:, None]*value
        out[local_rows, parent] = mass*(1-value.sum(1))
    return out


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
