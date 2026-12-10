"""Carry approved section-blink shells and their construction frames on the head."""
import json

import numpy as np


def profile_handedness(motion):
    """Convert latitude motion to axis-angle for either mirrored iris frame."""
    basis = np.asarray([motion['axis'], motion['forward'], motion['up']], float)
    if not np.allclose(basis@basis.T, np.eye(3), atol=1e-6):
        raise ValueError('Section blink requires an orthonormal iris frame')
    return float(np.sign(np.linalg.det(basis)))


def lid_target(local, matrix, definition, amount):
    """Evaluate the stored blink in its authored frame, then return local vertices."""
    from recon.eyelids import rotate_lid, section_lid_motion
    matrix = np.asarray(matrix, float)
    world = local@matrix[:3, :3].T+matrix[:3, 3]
    if definition.get('profileMotion'):
        target = section_lid_motion(world, definition['pivot'], definition['profileMotion'], amount)
    else:
        target = rotate_lid(world, definition['pivot'], definition['axis'], definition['closedDegrees'], amount)
    inverse = np.linalg.inv(matrix)
    return target@inverse[:3, :3].T+inverse[:3, 3]


def install_blink(rig, objects):
    """Evaluate the original latitude rotation with native nodes and a blink driver."""
    import bpy
    from readiness.mouth_rig import property_driver
    rig['blink'] = 0.
    rig.id_properties_ui('blink').update(min=0., max=1., default=0., description='Approved remaining lid blink')
    records = {}
    for obj in objects:
        if not obj.get('lidRig'):
            continue
        definition = json.loads(obj['lidRig'])
        local = np.empty(len(obj.data.vertices)*3)
        obj.data.vertices.foreach_get('co', local)
        local = local.reshape(-1, 3)
        rest = np.asarray(obj.matrix_world).copy()
        linear = rest[:3, :3]
        if not np.allclose(linear.T@linear, np.eye(3), atol=1e-6):
            raise ValueError('Blink shells require an orthonormal object frame')
        inverse = np.linalg.inv(rest)
        pivot = inverse[:3, :3]@definition['pivot']+inverse[:3, 3]
        motion = definition.get('profileMotion')
        axis = inverse[:3, :3]@np.asarray(motion['axis'] if motion else definition['axis'])
        group = bpy.data.node_groups.new(obj.name+' approved blink', 'GeometryNodeTree')
        group.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        group.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        control = group.interface.new_socket(name='Blink', in_out='INPUT', socket_type='NodeSocketFloat')
        control.default_value = 0.; control.min_value = 0.; control.max_value = 1.
        nodes, links = group.nodes, group.links
        source, output = nodes.new('NodeGroupInput'), nodes.new('NodeGroupOutput')
        position = nodes.new('GeometryNodeInputPosition')
        rotation = nodes.new('ShaderNodeVectorRotate')
        rotation.rotation_type = 'AXIS_ANGLE'
        rotation.inputs['Center'].default_value = pivot
        rotation.inputs['Axis'].default_value = axis*(profile_handedness(motion) if motion else 1.)
        links.new(position.outputs['Position'], rotation.inputs['Vector'])
        angle = nodes.new('ShaderNodeMath'); angle.operation = 'MULTIPLY'
        links.new(source.outputs['Blink'], angle.inputs[1])
        if motion:
            profile = np.asarray(motion['profile'], float)
            relative = nodes.new('ShaderNodeVectorMath'); relative.operation = 'SUBTRACT'
            relative.inputs[1].default_value = pivot
            links.new(position.outputs['Position'], relative.inputs[0])
            horizontal = nodes.new('ShaderNodeVectorMath'); horizontal.operation = 'DOT_PRODUCT'
            horizontal.inputs[1].default_value = axis
            links.new(relative.outputs['Vector'], horizontal.inputs[0])
            delta = profile[:, 2]-profile[:, 1]
            initial = nodes.new('ShaderNodeValue'); initial.outputs[0].default_value = delta[0]
            previous = initial.outputs[0]
            # CurveMapping has a uniform lookup table that misses the tightly
            # spaced pole samples. Clamped linear ramps reproduce np.interp.
            for i in range(len(profile)-1):
                ramp = nodes.new('ShaderNodeMapRange'); ramp.clamp = True
                ramp.inputs['From Min'].default_value = profile[i, 0]
                ramp.inputs['From Max'].default_value = profile[i+1, 0]
                difference = delta[i+1]-delta[i]
                ramp.inputs['To Min'].default_value = 0.
                ramp.inputs['To Max'].default_value = 1.
                links.new(horizontal.outputs['Value'], ramp.inputs['Value'])
                scale = nodes.new('ShaderNodeMath'); scale.operation = 'MULTIPLY'
                scale.inputs[1].default_value = difference
                links.new(ramp.outputs['Result'], scale.inputs[0])
                add = nodes.new('ShaderNodeMath'); add.operation = 'ADD'
                links.new(previous, add.inputs[0]); links.new(scale.outputs[0], add.inputs[1])
                previous = add.outputs[0]
            links.new(previous, angle.inputs[0])
        else:
            angle.inputs[0].default_value = np.radians(definition['closedDegrees'])
        links.new(angle.outputs[0], rotation.inputs['Angle'])
        result = nodes.new('GeometryNodeSetPosition')
        links.new(source.outputs['Geometry'], result.inputs['Geometry'])
        links.new(rotation.outputs['Vector'], result.inputs['Position'])
        links.new(result.outputs['Geometry'], output.inputs['Geometry'])
        modifier = obj.modifiers.new('Approved section blink', 'NODES'); modifier.node_group = group
        if hasattr(modifier, 'properties'):
            socket = getattr(modifier.properties.inputs, control.identifier)
            socket.value = 0.
            curve = socket.driver_add('value')
        else:
            modifier[control.identifier] = 0.
            curve = modifier.driver_add('["'+control.identifier+'"]')
        property_driver(curve, rig, 'blink', 'max(0,min(1,control))')
        # Retain the authored construction frame in head rest space. Its world
        # pivot and axes are obtained by the head's current rest-to-pose matrix.
        obj['blinkFrameBone'] = 'head'
        records[obj.name] = {'definition': definition, 'restMatrix': rest.tolist(),
                             'basisMaximumChange': float(np.max(abs(local-np.array([v.co[:] for v in obj.data.vertices]))))}
    return records


def head_motion(rig):
    return rig.matrix_world@rig.pose.bones['head'].matrix@rig.data.bones['head'].matrix_local.inverted()


def set_blink(rig, amount):
    """Synchronize scripted control edits with native driver and geometry evaluation."""
    import bpy
    rig['blink'] = float(amount)
    rig.update_tag()
    scene = bpy.context.scene
    scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)
    bpy.context.view_layer.update()
