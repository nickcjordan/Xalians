"""Resolve a tongue clearance experiment on the saved dense mouth patch."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness.rig_test import overlaps
from recon.mouth_tongue import retract


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--surface', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    a.out.mkdir(parents=True, exist_ok=True)
    z = np.load(a.surface)
    p, q, tris = z['vertices'], z['target'], z['triangles']
    edges = np.unique(np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1), axis=0)
    baseline = overlaps(p, tris.tolist())
    report = {}
    for drop in [.002, .004, .006]:
        target = retract(p, q, edges, z['part_id'], z['part_keys'], {'tongueDrop': drop})
        row = {}
        for amount in np.linspace(0., 1., 21):
            pair = overlaps(p+(target-p)*amount, tris.tolist())-baseline
            row[f'{amount:.2f}'] = len(pair)
        report[str(drop)] = row
        np.savez_compressed(a.out/f'target-drop-{drop}.npz', ids=z['ids'], target=target)
        print('TONGUE', drop, row, flush=True)
    (a.out/'clearance.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
