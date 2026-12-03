"""Export a saved rig's actual evaluated surface and triangulation for review."""
import argparse
from pathlib import Path
import sys

import bpy
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scene', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--mouth', type=float)
    ap.add_argument('--tension', type=float, default=0.)
    a = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    bpy.ops.wm.open_mainfile(filepath=str(a.scene))
    rig = bpy.data.objects.get('rig')
    if rig:
        print('SAVED JAW AXIS', tuple(rig.pose.bones['jaw'].rotation_axis_angle), flush=True)
    if rig and a.mouth is not None:
        rig['mouth'], rig['mouthTension'] = a.mouth, a.tension
        rig.update_tag()
        bpy.context.view_layer.update()
    body = bpy.data.objects.get('body') or bpy.data.objects['skin']
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    mesh.calc_loop_triangles()
    v = np.empty(len(mesh.vertices)*3)
    mesh.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    t = np.empty(len(mesh.loop_triangles)*3, np.int32)
    mesh.loop_triangles.foreach_get('vertices', t)
    t = t.reshape(-1, 3)
    local = (v[t, 0].min(1) <= 0) & (v[t, 0].max(1) > 0)
    t = t[local]
    ids = np.unique(t)
    index = np.full(len(v), -1, int)
    index[ids] = np.arange(len(ids))
    np.savez_compressed(a.out, target=v[ids], triangles=index[t], ids=ids)
    print('Exported evaluated section', a.out, flush=True)
    ev.to_mesh_clear()


if __name__ == '__main__':
    main()
