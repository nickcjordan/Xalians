"""Adapt the pinned meter-space studio to Akinza construction coordinates."""
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'pipeline/render'))
import studio_light


def ground(scale, offset):
    """Reproduce the inspected final Luceras bounce plane in source coordinates."""
    ob = bpy.data.objects.get('lookdev_ground')
    if ob is None:
        bpy.ops.mesh.primitive_plane_add(size=40/scale, location=tuple(offset))
        ob = bpy.context.object
        ob.name = 'lookdev_ground'
        material = bpy.data.materials.new('atlas studio ground')
        material.use_nodes = True
        bsdf = material.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = (.45, .45, .45, 1)
        bsdf.inputs['Roughness'].default_value = .95
        ob.data.materials.append(material)
    ob.visible_camera = False
    ob.hide_render = False
    return dict(name=ob.name, location=list(ob.location), visibleCamera=ob.visible_camera,
                baseColor=list(ob.data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value),
                roughness=ob.data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value)


def apply(scene, center_m, scale, offset):
    log = studio_light.apply(scene, creature_center=center_m, facing=(0, -1, 0), camera_side=(1, 0, 0))
    # A uniformly enlarged scene needs power scaled by area to retain irradiance.
    for name in ('studio_key', 'studio_fill', 'studio_rim'):
        light = bpy.data.objects[name]
        light.location = tuple(float(v)/scale+float(o) for v, o in zip(light.location, offset))
        light.data.size /= scale
        light.data.energy /= scale**2
    view = scene.view_settings
    log.update(sourceScale=scale, sourceOffset=list(offset), centerMeters=list(center_m),
               effectiveView={k: getattr(view, k, None) for k in
                              ('view_transform', 'look', 'exposure', 'gamma', 'use_white_balance',
                               'white_balance_temperature', 'white_balance_tint')},
               sourceLights={n: dict(location=list(bpy.data.objects[n].location),
                                     size=bpy.data.objects[n].data.size, energy=bpy.data.objects[n].data.energy)
                             for n in ('studio_key', 'studio_fill', 'studio_rim')})
    return log
