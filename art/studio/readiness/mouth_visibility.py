"""Measure exposed labeled tongue in a dense front orthographic mouth crop."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from mathutils.bvhtree import BVHTree


def visible_tongue(q, tris, labels, tongue):
    tree = BVHTree.FromPolygons(q.tolist(), tris.tolist(), all_triangles=True)
    report = {'views': {}, 'visibleTongueSamples': 0}
    for name, offset, horizontal, vertical in [
            ('front', [0., -1., 0.], np.linspace(-.035, .035, 141), np.linspace(-.015, .015, 121)),
            ('threequarter', [2.0947, -2.0947, .5985], np.linspace(-.035, .035, 141), np.linspace(-.015, .015, 121)),
            ('fine-front-seal', [0., -1., 0.], np.linspace(-.030, .030, 241), np.linspace(-.001, .001, 201))]:
        direction = -np.asarray(offset)/np.linalg.norm(offset)
        right = np.cross(direction, [0., 0., 1.])
        right /= np.linalg.norm(right)
        up = np.cross(right, direction)
        hits, majority = [], 0
        for u in horizontal:
            for v in vertical:
                origin = np.array([0., -.255, .3753])+right*u+up*v-direction*.15
                point, normal, index, distance = tree.ray_cast(tuple(origin), tuple(direction), .30)
                if point is not None:
                    count = (labels[tris[index]] == tongue).sum()
                    if count:
                        hits.append(list(point))
                        majority += count >= 2
        row = {'anyTongueSamples': len(hits), 'majorityTongueSamples': int(majority),
               'sampleCount': len(horizontal)*len(vertical)}
        if hits:
            hits = np.array(hits)
            row['bounds'] = [hits.min(0).tolist(), hits.max(0).tolist()]
        report['views'][name] = row
        report['visibleTongueSamples'] += len(hits)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--surface', type=Path, required=True)
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    z = np.load(a.surface)
    source = np.load(a.build/'blockout.npz')
    q, tris = z['target'], z['triangles']
    labels = source['part_id'][z['ids']]
    tongue = list(source['partKeys']).index('tongue')
    report = visible_tongue(q, tris, labels, tongue)
    a.out.write_text(json.dumps(report, indent=2))
    print('VISIBILITY', report, flush=True)


if __name__ == '__main__':
    main()
