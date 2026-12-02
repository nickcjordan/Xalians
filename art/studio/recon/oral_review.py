"""Tag mouth interior faces without changing the retained mesh or eye objects."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recon.oral_material import interior_faces
from recon.snout_fit import prepared_source


ap = argparse.ArgumentParser()
ap.add_argument('--build', type=Path, required=True)
ap.add_argument('--spec', type=Path, required=True)
ap.add_argument('--cameras', type=Path, required=True)
args = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
config = json.loads(args.spec.read_text())['oralReview']
raw = Path(config['sourceSpec']).read_bytes()
if hashlib.sha256(raw).hexdigest() != config['sourceSha256']:
    raise ValueError('Oral review source changed since the geometry was sampled')
source = prepared_source(json.loads(raw), config)
bpy.ops.wm.open_mainfile(filepath=str((args.build/'blockout.blend').resolve()))
skin = bpy.data.objects['skin']
points = np.array([p.center[:] for p in skin.data.polygons])
selected = interior_faces(points, source, config)
clay = json.loads(args.cameras.read_text())['render']['clay']
oral_color = config.get('oralColor', [.038, .028, .023])
mesh = skin.data
vertices = np.empty(len(mesh.loops), dtype=np.int32)
mesh.loops.foreach_get('vertex_index', vertices)
counts = np.array([p.loop_total for p in mesh.polygons])
starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
weights = np.bincount(vertices, weights=np.repeat(selected, counts), minlength=len(mesh.vertices))
degree = np.maximum(np.bincount(vertices, minlength=len(mesh.vertices)), 1)
weights /= degree
# Interpolation over mesh corners softens the face-sized pigment steps at the rim.
attribute = mesh.attributes.get('_oral_mask') or mesh.attributes.new('_oral_mask', 'FLOAT', 'POINT')
attribute.data.foreach_set('value', weights)
transition = np.maximum.reduceat(weights[vertices], starts) > 1e-6
mat = bpy.data.materials.get('oral interior') or bpy.data.materials.new('oral interior')
mat.use_nodes = True
shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
shader.inputs['Base Color'].default_value = (*oral_color, 1.)
shader.inputs['Roughness'].default_value = clay['roughness']
mask = mat.node_tree.nodes.new('ShaderNodeAttribute')
mask.attribute_name = '_oral_mask'
mix = mat.node_tree.nodes.new('ShaderNodeMixRGB')
mix.inputs[1].default_value = (*clay['color'], 1.)
mix.inputs[2].default_value = (*oral_color, 1.)
mat.node_tree.links.new(mask.outputs['Fac'], mix.inputs[0])
mat.node_tree.links.new(mix.outputs['Color'], shader.inputs['Base Color'])
if mat.name not in skin.data.materials:
    skin.data.materials.append(mat)
index = skin.data.materials.find(mat.name)
for poly, chosen in zip(skin.data.polygons, transition):
    poly.material_index = index if chosen else 0
if config.get('noseReview'):
    from recon.nose_material import nose_weights
    nose = next(p for p in source['parts'] if p['part'] == 'nose'
                and p.get('op') == 'add-after' and p['kind'] == 'grid')
    vertex_points = np.array([v.co[:] for v in mesh.vertices])
    nose_weight = nose_weights(vertex_points, nose)
    attribute = mesh.attributes.get('_nose_mask') or mesh.attributes.new('_nose_mask', 'FLOAT', 'POINT')
    attribute.data.foreach_set('value', nose_weight)
    nose_mat = bpy.data.materials.new('nose review')
    nose_mat.use_nodes = True
    shader = next(n for n in nose_mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = config['noseReview'].get('roughness', .5)
    pigment = nose_mat.node_tree.nodes.new('ShaderNodeAttribute')
    pigment.attribute_name = '_nose_mask'
    nose_mix = nose_mat.node_tree.nodes.new('ShaderNodeMixRGB')
    nose_mix.inputs[1].default_value = (*clay['color'], 1.)
    nose_mix.inputs[2].default_value = (*config['noseReview']['color'], 1.)
    nose_mat.node_tree.links.new(pigment.outputs['Fac'], nose_mix.inputs[0])
    nose_mat.node_tree.links.new(nose_mix.outputs['Color'], shader.inputs['Base Color'])
    mesh.materials.append(nose_mat)
    nose_index = len(mesh.materials)-1
    nose_faces = np.maximum.reduceat(nose_weight[vertices], starts) > 1e-6
    for poly, chosen in zip(mesh.polygons, nose_faces):
        if chosen:
            poly.material_index = nose_index
    (args.build/'nose-material.json').write_text(json.dumps({
        'faces': int(nose_faces.sum()), 'color': config['noseReview']['color'],
        'geometryChanged': False, 'sourcePart': nose}, indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str((args.build/'blockout.blend').resolve()))
for old, new in [('part_id', '_part_id'), ('part_weight', '_part_weight')]:
    attribute = skin.data.attributes.get(old)
    if attribute:
        attribute.name = new
bpy.ops.export_scene.gltf(filepath=str((args.build/'blockout.glb').resolve()),
                         export_format='GLB', export_attributes=True,
                         export_apply=False, export_extras=True)
(args.build/'oral-material.json').write_text(json.dumps({
    'faces': int(selected.sum()), 'totalFaces': len(selected),
    'color': oral_color, 'geometryChanged': False}, indent=2))
print('ORAL MATERIAL', int(selected.sum()), 'faces')
