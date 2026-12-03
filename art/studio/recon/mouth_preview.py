"""Fast dense-skin previews before installing the mouth corrective on a rig."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recon.mouth_corrective import closed_target


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--config', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--cameras', type=Path, required=True)
    ap.add_argument('--samples', default=12, type=int)
    ap.add_argument('--source-scene', type=Path)
    ap.add_argument('--target-patch', type=Path)
    ap.add_argument('--views', default='head-front,head-threequarter-left,head-side-left')
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    config = json.loads(a.config.read_text())
    bpy.ops.wm.open_mainfile(filepath=str(a.build/'blockout.blend'))
    skin = bpy.data.objects['skin']
    p = np.empty(len(skin.data.vertices)*3)
    skin.data.vertices.foreach_get('co', p)
    p = p.reshape(-1, 3)
    target = closed_target(p, config)
    if config.get('regenerateSurface'):
        from recon.mouth_surface import generate
        labels = np.load(a.build/'blockout.npz')
        edges = np.empty(len(skin.data.edges)*2, np.int32)
        skin.data.edges.foreach_get('vertices', edges)
        target = generate(p, edges.reshape(-1, 2), labels['part_id'], labels['partKeys'], config)
    if a.source_scene:
        with bpy.data.libraries.load(str(a.source_scene)) as (src, dst):
            dst.meshes = ['skin']
        kept = dst.meshes[0]
        if len(kept.vertices) != len(p):
            raise ValueError('Surface fairing requires the same dense build topology')
        kept.vertices.foreach_get('co', target.ravel())
        bpy.data.meshes.remove(kept)
    if config.get('surfaceFairing') and not config.get('regenerateSurface'):
        ids = np.load(a.build/'blockout.npz')
        from recon.mouth_corrective import smoothstep
        x, y, z = p.T
        mask = (smoothstep((.060-abs(x))/.015)*smoothstep((-.195-y)/.025)
                *smoothstep((z-.323)/.012)*smoothstep((.395-z)/.008))
        mask[ids['part_id'] == list(ids['partKeys']).index('nose')] = 0.
        edge = np.empty(len(skin.data.edges)*2, np.int32)
        skin.data.edges.foreach_get('vertices', edge)
        edge = edge.reshape(-1, 2)
        selected = mask > 0
        edge = edge[selected[edge].any(axis=1)]
        degree = np.maximum(np.bincount(edge.ravel(), minlength=len(p)), 1)
        for step in range(config['surfaceFairing']):
            neighbor = np.stack([np.bincount(edge[:, 0], weights=target[edge[:, 1], k], minlength=len(p))
                                 +np.bincount(edge[:, 1], weights=target[edge[:, 0], k], minlength=len(p))
                                 for k in range(3)], axis=1)/degree[:, None]
            target += (neighbor-target)*mask[:, None]*.5
    if a.target_patch:
        patch = np.load(a.target_patch)
        target[patch['ids']] = patch['target']
    if config.get('tongueDrop') and not config.get('regenerateSurface'):
        from recon.mouth_tongue import retract
        edge = np.empty(len(skin.data.edges)*2, np.int32)
        skin.data.edges.foreach_get('vertices', edge)
        labels = np.load(a.build/'blockout.npz')
        target = retract(p, target, edge.reshape(-1, 2), labels['part_id'], labels['partKeys'], config)
    from mathutils.bvhtree import BVHTree
    from readiness.rig_test import overlaps
    skin.data.calc_loop_triangles()
    tris = np.empty(len(skin.data.loop_triangles)*3, np.int32)
    skin.data.loop_triangles.foreach_get('vertices', tris)
    tris = tris.reshape(-1, 3)
    moving = np.max(abs(target-p), axis=1) > 1e-10
    local = ((abs(p[:, 0]) < .095) & (p[:, 1] < -.140)
             & (p[:, 2] > .280) & (p[:, 2] < .415))
    chosen = local[tris].all(axis=1)
    local_tris = tris[chosen]
    ids = np.unique(local_tris)
    index = np.full(len(p), -1, int)
    index[ids] = np.arange(len(ids))
    polys = index[local_tris].tolist()
    rest_pairs = overlaps(p[ids], polys)
    posed_pairs = overlaps(target[ids], polys)-rest_pairs
    areas = lambda v: np.linalg.norm(np.cross(v[tris[:, 1]]-v[tris[:, 0]],
                                             v[tris[:, 2]]-v[tris[:, 0]]), axis=1)/2
    before, after = areas(p), areas(target)
    ratio = after/np.maximum(before, 1e-15)
    report = {'verticesMoved': int(moving.sum()), 'newIntersectingPairs': len(posed_pairs),
              'sourceLocalPairs': len(rest_pairs), 'crushedShare': float(before[ratio < .25].sum()/before.sum()),
              'stretchedShare': float(before[ratio > 4].sum()/before.sum())}
    if config.get('regenerateSurface'):
        from readiness.mouth_visibility import visible_tongue
        labels = np.load(a.build/'blockout.npz')
        report['visibility'] = visible_tongue(target[ids], index[local_tris], labels['part_id'][ids],
                                             list(labels['partKeys']).index('tongue'))
        np.savez_compressed(a.out/'preview-surface.npz', vertices=p[ids], target=target[ids],
                            triangles=index[local_tris], ids=ids)
        if posed_pairs:
            from collections import Counter
            roles = Counter()
            for first, second in posed_pairs:
                vertices = local_tris[[first, second]].ravel()
                roles['/'.join(sorted(set(str(labels['partKeys'][i]) for i in labels['part_id'][vertices])))] += 1
            report['pairPartTypes'] = dict(roles)
            hit = np.unique(local_tris[np.unique(np.array(list(posed_pairs)).ravel())])
            report['intersectionBounds'] = [target[hit].min(0).tolist(), target[hit].max(0).tolist()]
    (a.out/'preview-metrics.json').write_text(json.dumps(report, indent=2))
    print('METRICS', report, flush=True)
    skin.data.vertices.foreach_set('co', target.ravel())
    skin.data.update()
    skin.data['mouthSourceVerticesSha256'] = hashlib.sha256(p.astype(np.float32).tobytes()).hexdigest()
    source_edge = np.empty(len(skin.data.edges)*2, np.int32)
    skin.data.edges.foreach_get('vertices', source_edge)
    skin.data['mouthSourceEdgesSha256'] = hashlib.sha256(source_edge.tobytes()).hexdigest()
    skin.data['mouthConfigSha256'] = hashlib.sha256(a.config.read_bytes()).hexdigest()
    scene = a.out/'closed.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(scene))
    renderer = Path(__file__).resolve().parents[1]/'packet_render.py'
    sys.argv = [str(renderer), '--', '--scene', str(scene), '--cameras', str(a.cameras),
                '--out', str(a.out/'renders'), '--only', a.views, '--samples', str(a.samples)]
    runpy.run_path(str(renderer), run_name='__main__')


if __name__ == '__main__':
    main()
