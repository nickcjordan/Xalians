"""Localize raw saved-rig face pairs by source part and dominant weight chain."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import rig_test as rt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--audit', type=Path, required=True)
    ap.add_argument('--skeleton', type=Path, required=True)
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--poses', nargs='+', required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    spec = json.loads(a.skeleton.read_text())
    bpy.ops.wm.open_mainfile(filepath=str(a.audit/'rigged.blend'))
    body, rig = bpy.data.objects['body'], bpy.data.objects['rig']
    bones = rt.mirrored(spec['bones']); names = [b['name'] for b in bones]
    weights = rt.weight_matrix(body, names)
    polygons = np.asarray([list(p.vertices) for p in body.data.polygons], np.int32)
    points = rt.mesh_arrays(body.data)
    labels = np.load(a.build/'blockout.npz')
    keys, ids = list(labels['partKeys']), labels['part_id']
    chains = [rt.chain_of(b) for b in bones]
    unique = sorted(set(chains))
    cw = np.stack([weights[:, [i for i, c in enumerate(chains) if c == name]].sum(1) for name in unique], axis=1)
    dominant = np.asarray(unique)[cw[polygons].sum(1).argmax(1)]
    # Keep the complete pair list outside the repository for repeat diagnosis.
    rt.pose(rig, bones, [])
    rest = rt.overlaps(rt.evaluated(body)[0], polygons.tolist())
    results, arrays = {}, {}
    for name in a.poses:
        rt.pose(rig, bones, spec['poses'].get(name, []))
        posed, _ = rt.evaluated(body)
        pairs = sorted(rt.overlaps(posed, polygons.tolist())-rest)
        chain_counts, part_counts = Counter(), Counter()
        details = []
        for first, second in pairs:
            pair_chain = '+'.join(sorted([str(dominant[first]), str(dominant[second])]))
            chain_counts[pair_chain] += 1
            parts = [keys[int(np.bincount(ids[polygons[face]]).argmax())] for face in [first, second]]
            part_counts['+'.join(sorted(parts))] += 1
            if len(details) < 100:
                details.append({'faces': [first, second], 'chains': pair_chain, 'parts': parts,
                    'sourceCentroids': points[polygons[[first, second]]].mean(1).tolist(),
                    'posedCentroids': posed[polygons[[first, second]]].mean(1).tolist()})
        results[name] = {'pairs': len(pairs), 'byChainPair': dict(chain_counts), 'byPartPair': dict(part_counts),
                         'firstPairs': details}
        arrays[name] = np.asarray(pairs, np.int32)
        print(name, len(pairs), dict(chain_counts), dict(part_counts), flush=True)
    (a.audit/'pair-details.json').write_text(json.dumps(results, indent=2))
    np.savez_compressed(a.audit/'pair-identities.npz', **arrays)


if __name__ == '__main__':
    main()
