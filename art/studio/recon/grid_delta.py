"""Drop one step from a chain of grid edits by subtracting that step's own change.

A chain of body grids (each saved whole) can hold an edit the owner later rejects. When the rejected step's change
does not overlap the steps kept after it, the kept result without it is the later grid minus the rejected step's
difference, voxel by voxel. The overlap is measured and reported so a caller can refuse or re-run the later steps.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def drop(before, after, later, tolerance=1e-6):
    """Return later with the change from before to after removed, and the voxels where later steps also changed it."""
    step = after.astype(np.float64)-before.astype(np.float64)
    rest = later.astype(np.float64)-after.astype(np.float64)
    overlap = int(np.count_nonzero((np.abs(step) > tolerance) & (np.abs(rest) > tolerance)))
    return (later.astype(np.float64)-step).astype(np.float32), overlap


def load(path):
    data = np.load(path)
    return data['origin'], float(data['voxel']), data['values']


def prepare(before, after, later, out, max_overlap=0):
    paths = [Path(before), Path(after), Path(later)]
    grids = [load(p) for p in paths]
    for origin, voxel, values in grids[1:]:
        if values.shape != grids[0][2].shape or voxel != grids[0][1] or not np.allclose(origin, grids[0][0]):
            raise ValueError('Grids must share origin, voxel and shape')
    values, overlap = drop(grids[0][2], grids[1][2], grids[2][2])
    if overlap > max_overlap:
        raise ValueError(f'The dropped step overlaps later edits in {overlap} voxels')
    record = {'droppedStep': {'before': paths[0].as_posix(), 'after': paths[1].as_posix()},
              'later': paths[2].as_posix(),
              'sha256': [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths], 'overlap': overlap}
    np.savez_compressed(out, origin=grids[0][0], voxel=np.float64(grids[0][1]), values=values,
                        record=json.dumps(record))
    return record


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--before', required=True)
    ap.add_argument('--after', required=True)
    ap.add_argument('--later', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--max-overlap', type=int, default=0)
    a = ap.parse_args()
    print(json.dumps(prepare(a.before, a.after, a.later, a.out, a.max_overlap)))
