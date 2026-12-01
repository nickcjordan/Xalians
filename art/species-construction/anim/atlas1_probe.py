"""Blender preflight for atlas 1. Invoked exclusively through run_blender.py."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
O = Path(sys.argv[sys.argv.index('--')+1])
mode = sys.argv[sys.argv.index('--')+2]

if mode == 'light-properties':
    bpy.ops.wm.open_mainfile(filepath='/mnt/c/dev/art-data/pipeline/codex-stream/luceras-final/final/scene.blend')
    props = ('type', 'energy', 'shape', 'size', 'normalize', 'exposure', 'diffuse_factor', 'specular_factor', 'transmission_factor', 'volume_factor', 'use_shadow')
    existing = {ob.name: {k: getattr(ob.data, k, None) for k in props} for ob in bpy.context.scene.objects if ob.type == 'LIGHT'}
    fresh = bpy.data.lights.new('fresh studio probe', 'AREA')
    report = dict(finalLuceras=existing, freshDefaults={k: getattr(fresh, k, None) for k in props})
    (O/'light-properties.json').write_text(json.dumps(report, indent=2))
    print('LIGHT_PROPERTIES', json.dumps(report), flush=True)
elif mode == 'baseline':
    args = sys.argv[sys.argv.index('--')+3:]
    sys.argv = [str(HERE/'clip_frames.py'), '--', *args]
    exec(compile((O/'clip_frames.before.py').read_text(), str(HERE/'clip_frames.py'), 'exec'),
         {'__file__': str(HERE/'clip_frames.py'), '__name__': '__main__'})
elif mode == 'inspect':
    bpy.ops.wm.open_mainfile(filepath='/mnt/c/dev/art-data/pipeline/codex-stream/luceras-final/final/scene.blend')
    grounds = []
    for ob in bpy.context.scene.objects:
        if ob.name.startswith('lookdev_ground'):
            grounds.append(dict(name=ob.name, location=list(ob.location), scale=list(ob.scale),
                                bounds=[list(ob.matrix_world@Vector(v)) for v in ob.bound_box],
                                visibleCamera=ob.visible_camera, hideRender=ob.hide_render,
                                materials=[dict(name=m.name, inputs={i.name: list(i.default_value) if hasattr(i.default_value, '__len__') else i.default_value
                                                                   for i in m.node_tree.nodes.get('Principled BSDF').inputs
                                                                   if i.name in ('Base Color', 'Roughness', 'Metallic')})
                                           for m in ob.data.materials]))
    (O/'luceras-ground.json').write_text(json.dumps(grounds, indent=2))
    print('GROUND', json.dumps(grounds), flush=True)
    assert len(grounds) == 1
    from atlas_projection import project
    sc = bpy.context.scene
    cam = bpy.data.objects.new('projection test', bpy.data.cameras.new('projection test'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = 'ORTHO'
    cam.location = (10, 0, 0)
    cam.rotation_euler = Vector((-1, 0, 0)).to_track_quat('-Z', 'Y').to_euler()
    points = np.array([[0, -.4, -.957], [0, .1, .45], [.5, -.2, .7], [0, 1, -.2]])
    rows, square = [], {}
    for w, h in ((192, 192), (208, 192), (384, 384), (416, 384)):
        sc.render.resolution_x, sc.render.resolution_y = w, h
        cam.data.sensor_fit = 'AUTO'
        o0 = 2.21648
        cam.data.ortho_scale = o0*w/h
        cam.data.shift_x = (.032*o0-(w-h)/2*o0/h)/cam.data.ortho_scale
        cam.data.shift_y = -.015*o0/cam.data.ortho_scale
        bpy.context.view_layer.update()
        uv = project(sc, cam, points)
        ref = np.array([[v.x, 1-v.y] for v in [world_to_camera_view(sc, cam, Vector(p)) for p in points]])
        err = float(np.abs(uv-ref).max())
        assert err < 1e-6, err
        px = uv*[w, h]
        if w == h:
            square[h] = px
        else:
            delta = px-square[h]
            assert np.max(np.abs(delta-[w-h, 0])) < 1e-4, delta
        rows.append(dict(w=w, h=h, maxUvError=err, pixels=px.tolist(), expectedLeftPadding=w-h))
    (O/'projection-proof.json').write_text(json.dumps(rows, indent=2))
    print('PROJECTION', json.dumps(rows), flush=True)
elif mode == 'calibrate':
    import atlas_studio
    sc = bpy.context.scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 64
    sc.cycles.seed = 0
    sc.cycles.use_animated_seed = False
    sc.cycles.filter_width = 2
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.render.resolution_x = sc.render.resolution_y = 192
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    rig = json.loads((O/'inventory.json').read_text())
    rigpath = next(p for p in rig['inputs'] if p.replace('\\', '/').endswith('/rig-p8b/rig.json'))
    rig = json.loads(Path('/mnt/c'+rigpath[2:].replace('\\', '/')).read_text())
    scale, offset = rig['transform']['scale'], rig['transform']['offset']
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=.3, location=(0, 0, .6))
    patch = bpy.context.object
    mat = bpy.data.materials.new('calibration gray')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.18, .18, .18, 1)
    mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .8
    patch.data.materials.append(mat)
    ground = atlas_studio.ground(1, (0, 0, 0))
    plane = bpy.data.objects['lookdev_ground']
    camera = bpy.data.objects.new('calibration camera', bpy.data.cameras.new('calibration camera'))
    sc.collection.objects.link(camera)
    sc.camera = camera
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 1.4
    camera.location = (4, 0, .6)
    camera.rotation_euler = Vector((-1, 0, 0)).to_track_quat('-Z', 'Y').to_euler()
    logs, arrays = {}, []
    for name in ('meters', 'source'):
        if name == 'source':
            for ob in (patch, plane):
                for vertex in ob.data.vertices:
                    vertex.co /= scale
                ob.location = tuple(float(v)/scale+o for v, o in zip(ob.location, offset))
            camera.location = tuple(float(v)/scale+o for v, o in zip(camera.location, offset))
            camera.data.ortho_scale /= scale
        logs[name] = atlas_studio.apply(sc, (0, 0, .6), 1 if name == 'meters' else scale,
                                      (0, 0, 0) if name == 'meters' else offset)
        bpy.context.view_layer.update()
        sc.render.filepath = str(O/f'calibration-{name}.png')
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(sc.render.filepath, check_existing=False)
        arrays.append(np.array(img.pixels[:]))
    delta = np.abs(arrays[0]-arrays[1])
    proof = dict(maxLinearDifference=float(delta.max()), meanLinearDifference=float(delta.mean()),
                 tolerance=.01, lights=logs, ground=ground)
    (O/'calibration-proof.json').write_text(json.dumps(proof, indent=2))
    assert delta.max() <= .01 and delta.mean() < .001, proof
    print('CALIBRATION', json.dumps(proof), flush=True)
