"""Jaw-driven dense corrective with the existing rigid eye-shell blink."""
import json
import math

import numpy as np

from recon.mouth_corrective import jaw_weights


def inverse_jaw(points, weights, degrees, hinge=(0., -.172, .385)):
    """Invert the exact two-transform dual-quaternion jaw blend."""
    p = np.asarray(points, float)
    w = np.asarray(weights)
    half = math.radians(degrees)/2
    angle = -2*np.arctan2(w*np.sin(half), 1-w+w*np.cos(half))
    q = p-np.asarray(hinge)
    c, s = np.cos(angle), np.sin(angle)
    result = q.copy()
    result[:, 1] = c*q[:, 1]-s*q[:, 2]
    result[:, 2] = s*q[:, 1]+c*q[:, 2]
    return result+np.asarray(hinge)


def property_driver(fcurve, rig, name, expression):
    driver = fcurve.driver
    driver.type = 'SCRIPTED'
    variable = driver.variables.new()
    variable.name = 'control'
    variable.type = 'SINGLE_PROP'
    variable.targets[0].id = rig
    variable.targets[0].data_path = '["'+name+'"]'
    driver.expression = expression


def install(body, rig, rest, closed, config, lids, part_id=None, part_keys=None, tense=None):
    """Keep the rest key exact; compensate the closed key for jaw rotation."""
    import bpy
    from mathutils import Matrix, Vector
    from readiness.rig_test import weight_matrix
    previous = weight_matrix(body, ['head', 'jaw', 'tongue1', 'tongue2'])
    dropped = previous[:, 1:].sum(axis=1)
    inherited = np.flatnonzero(dropped > 0)
    # Transferred jaw weights outside this new mouth must not survive the refit.
    for name in ['jaw', 'tongue1', 'tongue2']:
        group = body.vertex_groups.get(name)
        if group:
            group.remove(inherited.tolist())
    head = body.vertex_groups.get('head') or body.vertex_groups.new(name='head')
    levels = np.round((previous[:, 0]+dropped)*100000).astype(int)
    for level in np.unique(levels[inherited]):
        if level:
            head.add(inherited[levels[inherited] == level].tolist(), float(level/100000), 'REPLACE')
    weights = jaw_weights(rest, config)
    region = ((abs(rest[:, 0]) < .080) & (rest[:, 1] < -.165)
              & (rest[:, 2] > .290) & (rest[:, 2] < .415))
    ids = np.flatnonzero(region).tolist()
    for group in body.vertex_groups:
        group.remove(ids)
    for name, values in [('jaw', weights), ('head', 1-weights)]:
        group = body.vertex_groups.get(name) or body.vertex_groups.new(name=name)
        levels = np.round(values*10000).astype(int)
        for level in np.unique(levels[region]):
            if level:
                group.add(np.flatnonzero(region & (levels == level)).tolist(), float(level/10000), 'REPLACE')
    # Match the precision actually stored in Blender's groups.
    weights = np.round(weights*10000)/10000
    if part_id is not None and 'tongue' in list(part_keys):
        from recon.mouth_tongue import split_jaw_weights
        tongue = np.asarray(part_id) == list(part_keys).index('tongue')
        body.vertex_groups['jaw'].remove(np.flatnonzero(tongue).tolist())
        first, second = split_jaw_weights(rest, weights, tongue)
        for name, values in [('tongue1', first), ('tongue2', second)]:
            group = body.vertex_groups.get(name) or body.vertex_groups.new(name=name)
            for index in np.flatnonzero(values > 0):
                group.add([int(index)], float(values[index]), 'REPLACE')
    degrees = config.get('jawDegrees', -12.)
    body.shape_key_add(name='Standby smile', from_mix=False)
    key = body.shape_key_add(name='Relaxed closed mouth' if tense is not None else 'Closed mouth corrective', from_mix=False)
    key.data.foreach_set('co', inverse_jaw(closed, weights, degrees).ravel())
    rig['mouth'] = 0.
    rig.id_properties_ui('mouth').update(min=-1., max=1., default=0.,
        description='-1 wide open, 0 sculpted standby smile, 1 relaxed closed')
    property_driver(key.driver_add('value'), rig, 'mouth', 'max(0,min(1,control))')
    if tense is not None:
        # Both targets compensate the same barely closed jaw. The tension
        # delta therefore blends exactly without changing the standby basis.
        key = body.shape_key_add(name='Closed mouth tension', from_mix=False)
        key.data.foreach_set('co', (rest+inverse_jaw(tense, weights, degrees)
                                   -inverse_jaw(closed, weights, degrees)).ravel())
        rig['mouthTension'] = 0.
        rig.id_properties_ui('mouthTension').update(min=0., max=1., default=0.,
            description='Closed lips: 0 relaxed resting, 1 braced candidate11')
        curve = key.driver_add('value')
        property_driver(curve, rig, 'mouth', 'max(0,min(1,control))*max(0,min(1,tension))')
        variable = curve.driver.variables.new()
        variable.name, variable.type = 'tension', 'SINGLE_PROP'
        variable.targets[0].id = rig
        variable.targets[0].data_path = '["mouthTension"]'
    if config.get('tongueClearanceLift'):
        from recon.mouth_tongue import clearance_weights
        edges = np.empty(len(body.data.edges)*2, np.int32)
        body.data.edges.foreach_get('vertices', edges)
        lift = clearance_weights(rest, edges.reshape(-1, 2), part_id, part_keys,
                                 config.get('tongueClearanceAttachmentWidth', .003))
        target = rest.copy()
        target[:, 2] += config['tongueClearanceLift']*lift
        key = body.shape_key_add(name='Partial closure tongue clearance', from_mix=False)
        key.data.foreach_set('co', target.ravel())
        curve = key.driver_add('value')
        property_driver(curve, rig, 'mouth',
                        '4*max(0,min(1,control))*(1-max(0,min(1,control)))*(1-max(0,min(1,tension)))')
        variable = curve.driver.variables.new()
        variable.name, variable.type = 'tension', 'SINGLE_PROP'
        variable.targets[0].id = rig
        variable.targets[0].data_path = '["mouthTension"]'
    jaw = rig.pose.bones['jaw']
    jaw.rotation_mode = 'AXIS_ANGLE'
    axis = jaw.bone.matrix_local.to_3x3().inverted()@Vector((1., 0., 0.))
    jaw.rotation_axis_angle = (0., *axis)
    property_driver(jaw.driver_add('rotation_axis_angle', 0), rig, 'mouth',
                    f'control*({math.radians(degrees)} if control>=0 else {-math.radians(15.)})')
    rig['blink'] = 0.
    rig.id_properties_ui('blink').update(min=0., max=1., default=0., description='Rigid eyelids: open to shut')
    # One control drives the exact pivots and angles from the retained blink proof.
    for lid in lids:
        obj = bpy.data.objects[lid['object']]
        matrix = obj.matrix_world.copy()
        anchor = bpy.data.objects.new('head-frame-'+obj.name, None)
        bpy.context.scene.collection.objects.link(anchor)
        anchor.parent, anchor.parent_type, anchor.parent_bone = rig, 'BONE', 'head'
        anchor.matrix_world = Matrix.Identity(4)
        pivot = bpy.data.objects.new('blink-pivot-'+obj.name, None)
        bpy.context.scene.collection.objects.link(pivot)
        pivot.parent = anchor
        pivot.matrix_world = Matrix.Translation(Vector(lid['pivot']))
        obj.parent = pivot
        obj.matrix_world = matrix
        pivot.rotation_mode = 'AXIS_ANGLE'
        pivot.rotation_axis_angle = (0., *lid['axis'])
        property_driver(pivot.driver_add('rotation_axis_angle', 0), rig, 'blink',
                        f'control*{math.radians(lid["closedDegrees"])}')
    rig['mouthRecipe'] = json.dumps(config)
    bpy.context.view_layer.update()
    return weights
