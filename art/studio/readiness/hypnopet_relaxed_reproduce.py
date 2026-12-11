"""Check selected mouth5 key recipes against their saved float32 targets."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from readiness import rig_test as rt
from recon.mouth_rest_options import sculpt_target, OPTIONS


def coordinates(key):
    q = np.empty((len(key.data), 3), np.float32)
    key.data.foreach_get('co', q.ravel())
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    bpy.ops.wm.open_mainfile(filepath=str(a.run.parent/'mouth4/audit-14/rigged.blend'))
    body = bpy.data.objects['body']
    rest = rt.mesh_arrays(body.data)
    edges = np.array([list(e.vertices) for e in body.data.edges], np.int32)
    closed = coordinates(body.data.shape_keys.key_blocks['Relaxed closed mouth'])
    tense = coordinates(body.data.shape_keys.key_blocks['Closed mouth tension'])
    build = np.load(a.run.parents[1]/'sculpt-654/build/blockout.npz')
    report = {'constructionSha256': hashlib.sha256(
        (Path(__file__).resolve().parents[1]/'recon/mouth_rest_options.py').read_bytes()).hexdigest(), 'options': {}}
    for name, number in json.loads((a.run/'selected-options.json').read_text()).items():
        target = sculpt_target(rest, closed, edges, build['part_id'], build['partKeys'], OPTIONS[name])
        # Builder buffers use float64, including the first addition. Retain
        # that order so the reproduction check is bitwise, not approximate.
        expected_tense = (tense.astype(float)+closed.astype(float)-target).astype(np.float32)
        target = target.astype(np.float32)
        bpy.ops.wm.open_mainfile(filepath=str(a.run/f'audit-{number}/rigged.blend'))
        body = bpy.data.objects['body']
        actual = coordinates(body.data.shape_keys.key_blocks['Relaxed closed mouth'])
        actual_tense = coordinates(body.data.shape_keys.key_blocks['Closed mouth tension'])
        report['options'][name] = {
            'relaxedBitwiseEqual': np.array_equal(actual, target),
            'tenseKeyBitwiseEqual': np.array_equal(actual_tense, expected_tense),
            'relaxedMaximumErrorMeters': float(abs(actual-target).max()),
            'tenseKeyMaximumErrorMeters': float(abs(actual_tense-expected_tense).max())}
        print(name, report['options'][name], flush=True)
    report['passes'] = all(r['relaxedBitwiseEqual'] and r['tenseKeyBitwiseEqual']
                           for r in report['options'].values())
    (a.run/'reproduction-verification.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
