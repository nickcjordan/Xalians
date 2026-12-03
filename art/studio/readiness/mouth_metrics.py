"""Dense facial deformation measurements using the readiness rig thresholds."""
import numpy as np


def measure(rest, posed, triangles, part_id=None, part_keys=None):
    from readiness.rig_test import overlaps
    p, q, tris = np.asarray(rest), np.asarray(posed), np.asarray(triangles)
    # The complete moving region has a static halo larger than any displacement.
    local = ((abs(p[:, 0]) < .095) & (p[:, 1] < -.140)
             & (p[:, 2] > .280) & (p[:, 2] < .415))
    local_tris = tris[local[tris].all(axis=1)]
    ids = np.unique(local_tris)
    index = np.full(len(p), -1, int)
    index[ids] = np.arange(len(ids))
    polys = index[local_tris].tolist()
    baseline = overlaps(p[ids], polys)
    pairs = overlaps(q[ids], polys)-baseline
    area = lambda v: np.linalg.norm(np.cross(v[tris[:, 1]]-v[tris[:, 0]],
                                             v[tris[:, 2]]-v[tris[:, 0]]), axis=1)/2
    before, after = area(p), area(q)
    ratio = after/np.maximum(before, 1e-15)
    report = {'verticesMoved': int((np.max(abs(q-p), axis=1) > 1e-10).sum()),
              'newIntersectingPairs': len(pairs), 'sourceLocalPairs': len(baseline),
              'crushedShare': float(before[ratio < .25].sum()/before.sum()),
              'stretchedShare': float(before[ratio > 4].sum()/before.sum())}
    if pairs:
        bad = np.unique(np.array(list(pairs)).ravel())
        hit_ids = np.unique(local_tris[bad])
        report['intersectionBounds'] = [q[hit_ids].min(0).tolist(), q[hit_ids].max(0).tolist()]
        if part_id is not None:
            report['intersectingVerticesByPart'] = {
                str(part_keys[k]): int((part_id[hit_ids] == k).sum())
                for k in np.unique(part_id[hit_ids])}
            from collections import Counter
            types = Counter()
            for first, second in pairs:
                vertex = local_tris[[first, second]].ravel()
                types['/'.join(sorted(set(str(part_keys[k]) for k in part_id[vertex])))] += 1
            report['pairPartTypes'] = dict(types)
    return report, {'vertices': p[ids], 'target': q[ids], 'triangles': index[local_tris],
                    'ids': ids, 'pairs': np.array(sorted(pairs), dtype=int).reshape(-1, 2)}


def main():
    import argparse
    import json
    from pathlib import Path
    import sys
    import bpy
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--scene', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    z = np.load(a.build/'blockout.npz')
    bpy.ops.wm.open_mainfile(filepath=str(a.scene))
    skin = bpy.data.objects['skin']
    q = np.empty(len(skin.data.vertices)*3)
    skin.data.vertices.foreach_get('co', q)
    skin.data.calc_loop_triangles()
    tris = np.empty(len(skin.data.loop_triangles)*3, np.int32)
    skin.data.loop_triangles.foreach_get('vertices', tris)
    report, arrays = measure(z['vertices'], q.reshape(-1, 3), tris.reshape(-1, 3), z['part_id'], z['partKeys'])
    from readiness.mouth_visibility import visible_tongue
    report['visibility'] = visible_tongue(arrays['target'], arrays['triangles'], z['part_id'][arrays['ids']],
                                         list(z['partKeys']).index('tongue'))
    np.savez_compressed(a.out/'surface.npz', **arrays, part_id=z['part_id'][arrays['ids']], part_keys=z['partKeys'])
    (a.out/'metrics.json').write_text(json.dumps(report, indent=2))
    print('METRICS', report, flush=True)


if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
