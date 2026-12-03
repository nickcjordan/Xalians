"""Add rigid-lid action views to rejected endpoint comparison sheets.

These are endpoint previews. The selected candidate still needs mouth_test's
actual armature, control-path, carrier and intersection verification.
"""
import argparse
import json
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', type=Path, required=True)
    ap.add_argument('--lids', type=Path, required=True)
    ap.add_argument('--cameras', type=Path, required=True)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    lids = json.loads(a.lids.read_text())['geometry']['rig']['lids']
    renderer = Path(__file__).resolve().parents[1]/'packet_render.py'
    for folder in json.loads(a.manifest.read_text()):
        folder = Path(folder)
        for name, amount in [('attack', .5), ('hit', 1.)]:
            bpy.ops.wm.open_mainfile(filepath=str(folder/'closed.blend'))
            for lid in lids:
                obj = bpy.data.objects[lid['object']]
                pivot = Vector(lid['pivot'])
                rotation = Matrix.Rotation(np.radians(lid['closedDegrees'])*amount, 4, Vector(lid['axis']))
                obj.matrix_world = Matrix.Translation(pivot)@rotation@Matrix.Translation(-pivot)@obj.matrix_world
            output = folder/'actions'/name
            output.mkdir(parents=True, exist_ok=True)
            scene = output/'endpoint.blend'
            bpy.ops.wm.save_as_mainfile(filepath=str(scene))
            sys.argv = [str(renderer), '--', '--scene', str(scene), '--cameras', str(a.cameras),
                        '--out', str(output), '--only', 'head-front,head-threequarter-left', '--samples', '24']
            runpy.run_path(str(renderer), run_name='__main__')


if __name__ == '__main__':
    main()
