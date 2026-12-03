"""Probe a transient tongue-root lift without changing either closed endpoint."""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness.rig_test import mesh_arrays, overlaps
from recon.mouth_tongue import clearance_weights, clearance_amount


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rig', type=Path, required=True)
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--attachment-width', type=float, default=.003)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    bpy.ops.wm.open_mainfile(filepath=str(a.rig))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    for driver in body.data.shape_keys.animation_data.drivers:
        if 'Partial closure tongue clearance' in driver.data_path:
            driver.mute = True
    if body.data.shape_keys.key_blocks.get('Partial closure tongue clearance'):
        body.data.shape_keys.key_blocks['Partial closure tongue clearance'].value = 0.
    source = np.load(a.build/'blockout.npz')
    p, labels, keys = source['vertices'].astype(float), source['part_id'], list(source['partKeys'])
    body.data.calc_loop_triangles()
    t = np.empty(len(body.data.loop_triangles)*3, np.int32)
    body.data.loop_triangles.foreach_get('vertices', t)
    t = t.reshape(-1, 3)
    local = ((abs(p[:, 0]) < .095) & (p[:, 1] < -.140) & (p[:, 2] > .280) & (p[:, 2] < .415))
    tris = t[local[t].all(1)]
    ids = np.unique(tris)
    index = np.full(len(p), -1, int)
    index[ids] = np.arange(len(ids))
    polys = index[tris].tolist()
    baseline = overlaps(p[ids], polys)
    edge = np.empty(len(body.data.edges)*2, np.int32)
    body.data.edges.foreach_get('vertices', edge)
    weight = clearance_weights(p, edge.reshape(-1, 2), labels, keys, a.attachment_width)
    key = body.shape_key_add(name='Transient tongue clearance', from_mix=False)
    report = {}
    for amount in [0., -.00025, -.0001, .00005]:
        q = p.copy()
        q[:, 2] += amount*weight
        key.data.foreach_set('co', q.ravel())
        rows = {}
        states = [(float(c), 0.) for c in np.linspace(.5, 1., 21)]+[(.75, .1), (.75, .2)]
        for c, tension in states:
            rig['mouth'], rig['mouthTension'] = c, tension
            key.value = clearance_amount(c, tension)
            rig.update_tag()
            bpy.context.view_layer.update()
            ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            mesh = ev.to_mesh()
            v = mesh_arrays(mesh)
            ev.to_mesh_clear()
            pairs = overlaps(v[ids], polys)-baseline
            if amount == 0. and c == .65:
                hit = tris[np.array(list(pairs)).ravel()].ravel()
                print('ROOT PAIR', [(int(i), str(keys[labels[i]]), p[i].tolist(),
                                     v[i].tolist(), float(weight[i])) for i in hit], flush=True)
            rows[f'{c:.3f}/{tension:.2f}'] = len(pairs)
        report[str(amount)] = rows
        print('CLEARANCE', amount, rows, flush=True)
    a.out.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
