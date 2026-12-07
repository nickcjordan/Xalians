"""Apply regenerated face fairing directly to the current native mesh."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_implementations(expected):
    if not expected:
        raise ValueError('Native face fairing requires bound solver implementations')
    for path, digest in expected.items():
        if sha256(path) != digest:
            raise ValueError('Native face fairing implementation changed: '+Path(path).name)


def triangles(faces):
    result = []
    for face in faces:
        if len(face) not in (3, 4):
            raise ValueError('Native fairing requires triangular or quad faces')
        result.append(face[:3])
        if len(face) == 4:
            result.append((face[0], face[2], face[3]))
    return np.asarray(result, np.int32)


def crop_surface(points, faces):
    """A fixed collar encloses the entire possible free facial domain."""
    p = np.asarray(points)
    inside = (abs(p[:, 0]) < .145)&(p[:, 1] < -.080)&(p[:, 2] > .295)&(p[:, 2] < .555)
    f = np.asarray(faces, int)
    f = f[np.all(inside[f], axis=1)]
    ids = np.unique(f)
    remap = np.full(len(p), -1, int)
    remap[ids] = np.arange(len(ids))
    return ids, p[ids], remap[f]


def apply_native_fairing(spec, points, faces, folder):
    """Blender entry point. The host solver uses only this new mesh and recipe."""
    selected = spec.get('faceConstruction', {}).get('surfaceFairing')
    if not selected:
        return points
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if sha256(selected['context']) != selected['sha256']:
        raise ValueError('Current face fairing context changed after source construction')
    verify_implementations(selected.get('implementationHashes'))
    source, target = folder/'face-before-fairing.npz', folder/'face-after-fairing.npz'
    triangulated = triangles(faces)
    visible = np.zeros(len(points), bool)
    context = json.loads(Path(selected['context']).read_text())
    if context['config'].get('mouthHoldMode') == 'aperture':
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        from recon.mouth_aperture import candidates, visible_edges
        ids, head, head_faces = crop_surface(points, triangulated)
        tree = BVHTree.FromPolygons(points.tolist(), triangulated.tolist(), all_triangles=True)
        def ray_cast(origin, direction):
            point, _, _, _ = tree.ray_cast(Vector(origin), Vector(direction), 1.)
            return None if point is None else np.array(point)
        directions = context['config'].get('apertureDirections', [[0, 1, 0], [1, 1, 0], [-1, 1, 0], [1, 0, 0]])
        for direction, edges in candidates(head, head_faces, context['facial'], context['mouth'], directions):
            accepted = visible_edges(head, edges, direction, ray_cast)
            visible[ids[np.unique(accepted)]] = True
        print('VISIBLE CURRENT APERTURE', int(visible.sum()), 'vertices', flush=True)
    np.savez(source, points=points, faces=triangulated, visibleApertureVertices=visible)
    command = [selected['python'], str(Path(__file__).resolve()), '--context', selected['context'],
               '--input', str(source), '--output', str(target)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError('Native face fairing failed: '+result.stdout+result.stderr)
    print(result.stdout, flush=True)
    current = np.load(target)['points']
    if current.shape != points.shape or not np.isfinite(current).all():
        raise ValueError('Native fairing returned invalid coordinates')
    return current


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--context', type=Path, required=True)
    ap.add_argument('--input', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    context = json.loads(args.context.read_text())
    verify_implementations(context.get('implementationHashes'))
    from recon.face_construction import fair_surface
    native = np.load(args.input)
    points, faces = native['points'], native['faces']
    ids, head, head_faces = crop_surface(points, faces)
    visible = native['visibleApertureVertices'][ids] if 'visibleApertureVertices' in native else None
    target, info, state = fair_surface(head, head_faces, context['reference'], context['facial'],
                                      context['mouth'], context['config'], context['base'], visible_aperture=visible)
    result = points.copy()
    result[ids] = target
    verify_implementations(context['implementationHashes'])
    np.savez(args.output, points=result)
    remote = np.ones(len(points), bool)
    remote[ids[state['free']]] = False
    if not np.array_equal(result[remote], points[remote]):
        raise ValueError('Native fairing moved a protected or remote vertex')
    info.update(inputSha256=sha256(args.input), outputSha256=sha256(args.output),
                contextSha256=sha256(args.context), implementationSha256=sha256(__file__),
                currentVertices=len(points), currentHeadVertices=len(head),
                exactProtectedVertices=int(remote.sum()),
                maximumDisplacementMm=float(np.linalg.norm(result-points, axis=1).max()*1000),
                construction='Direct connected solves on the regenerated native mesh; no inverse field bake or old geometry')
    (args.output.parent/'face-native-fairing.json').write_text(json.dumps(info, indent=2))
    print('NATIVE FACE FAIRING', json.dumps(info), flush=True)


if __name__ == '__main__':
    main()
