"""Closed targets and controls on Hypnopet's approved sculpt-654 binding.

The closed field moves the bound skin without replacing weights or blink nodes.
Jaw rotation is reserved for opening. Zero controls leave every modifier input
identical to the approved rig, including its floating-point rest evaluation.
"""
import copy
import json
import math

import numpy as np

from recon.mouth_surface import generate


def closed_targets(rest, edges, labels, keys, recipe, articulated=None):
    """Regenerate both targets; measured front width is a separate audit gate."""
    if recipe.get('method') == 'articulated-seal':
        from recon.mouth_seal import seal
        if articulated is None:
            raise ValueError('The residual seal requires this binding\'s articulated surface')
        relaxed = seal(articulated, recipe)
        tense = seal(articulated, recipe['tenseRecipe'])
    else:
        relaxed = generate(rest, edges, labels, keys, recipe)
        tense = generate(rest, edges, labels, keys, copy.deepcopy(recipe['tenseRecipe']))
    if recipe.get('initialWidthClamp'):
        for target in [relaxed, tense]:
            target[:, 0] = np.sign(rest[:, 0])*np.minimum(abs(rest[:, 0]), abs(target[:, 0]))
    if recipe.get('restoreCheeks'):
        from recon.mouth_relaxed import curvature_fade as fade
        outer = fade((abs(rest[:, 0])-.030)/.025)*fade((rest[:, 1]+.255)/.025)
        for target in [relaxed, tense]:
            target[:] = rest+(target-rest)*(1.-outer[:, None])
    if recipe.get('creaseFinish'):
        from recon.mouth_surface import fair
        from recon.mouth_relaxed import curvature_fade as fade
        for target, config in [(relaxed, recipe), (tense, recipe['tenseRecipe'])]:
            x, y, z = target.T
            chart = np.column_stack([abs(x), z])
            line = np.array(recipe.get('creaseLine', [[.026, .366], [.045, .352], [.038, .338], [0., .330]]))
            if recipe.get('creaseLineAtSeam'):
                line[0, 1] = config['seamHeight']
            distance = np.full(len(rest), np.inf)
            for a, b in zip(line[:-1], line[1:]):
                t = np.clip(((chart-a)@(b-a))/np.sum((b-a)**2), 0., 1.)
                distance = np.minimum(distance, np.linalg.norm(chart-a-t[:, None]*(b-a), axis=1))
            mask = 1.-fade(distance/recipe.get('creaseBandWidth', .004))
            mask *= fade((-.195-y)/.030)
            mask *= fade((abs(z-config['seamHeight'])-.004)/.003)
            # Preserve center-plane chin and pad landmarks exactly.
            mask *= fade((abs(x)-.006)/.008)
            mask[(np.asarray(labels) == list(keys).index('nose'))
                 |(np.asarray(labels) == list(keys).index('tongue'))] = 0.
            target[:] = rest+fair(target-rest, edges, mask, recipe['creaseFinish'])
    if recipe.get('surfaceFinish'):
        from recon.mouth_surface import fair
        from recon.mouth_relaxed import curvature_fade as fade
        nose = np.asarray(labels) == list(keys).index('nose')
        tongue = np.asarray(labels) == list(keys).index('tongue')
        for target, config in [(relaxed, recipe), (tense, recipe['tenseRecipe'])]:
            x, y, z = target.T
            mask = (fade((.085-abs(x))/.035)*fade((-.175-y)/.040)
                    *fade((z-.300)/.025)*fade((.420-z)/.025))
            # Retain the front lip margins, smoothing each side into its mass.
            lip = fade(abs(z-config['seamHeight'])/.004)
            mask *= lip
            mask[nose|tongue] = 0.
            target[:] = fair(target, edges, mask, recipe['surfaceFinish'])
    if recipe.get('deltaFinish'):
        from recon.mouth_surface import fair
        from recon.mouth_relaxed import curvature_fade as fade
        x, y, z = rest.T
        nose = np.asarray(labels) == list(keys).index('nose')
        tongue = np.asarray(labels) == list(keys).index('tongue')
        for target, config in [(relaxed, recipe), (tense, recipe['tenseRecipe'])]:
            mask = (fade((.095-abs(x))/.035)*fade((-.170-y)/.045)
                    *fade((z-.292)/.035)*fade((.420-z)/.025))
            mask *= fade((abs(target[:, 2]-config['seamHeight'])
                          -recipe.get('pinnedSeamHalfHeight', 0.))/recipe.get('seamFade', .004))
            mask[nose|tongue] = 0.
            target[:] = rest+fair(target-rest, edges, mask, recipe['deltaFinish'])
    if recipe.get('preserveSourceX', True):
        for target in [relaxed, tense]:
            target[:, 0] = rest[:, 0]
    if recipe.get('innerCornerFairing'):
        from recon.mouth_surface import fair
        from recon.mouth_relaxed import curvature_fade as fade
        folded = np.column_stack([abs(tense[:, 0]), tense[:, 1], tense[:, 2]])
        distance = np.linalg.norm((folded-[.031, -.2445, .371])/[.0035, .0063, .0035], axis=1)
        mask = (1.-fade(distance))*fade((tense[:, 1]+.253)/.003)
        tense = fair(tense, edges, mask, recipe['innerCornerFairing'])
    if recipe.get('tongueFoldFairing'):
        from recon.mouth_surface import fair
        from recon.mouth_relaxed import curvature_fade as fade
        mask = 1.-fade(np.linalg.norm((tense-[0., -.232, .3625])/[.003, .004, .003], axis=1))
        mask[np.asarray(labels) != list(keys).index('tongue')] = 0.
        tense = fair(tense, edges, mask, recipe['tongueFoldFairing'])
    return relaxed, tense


def install(body, rig, rest, relaxed, tense, recipe):
    """Add two local keys, preserving the entire approved binding and lids."""
    from mathutils import Vector
    from readiness.mouth_rig import property_driver

    if body.data.shape_keys:
        raise ValueError('Install on the untouched rig4 binding, without existing mouth keys')
    body.shape_key_add(name='Approved sculpt-654 rest', from_mix=False)
    key = body.shape_key_add(name='Relaxed closed mouth', from_mix=False)
    key.data.foreach_set('co', relaxed.ravel())
    rig['mouth'] = 0.
    rig.id_properties_ui('mouth').update(min=-1., max=1., default=0.,
        description='-1 wide, 0 approved open smile, 1 closed')
    rig['mouthTension'] = 0.
    rig.id_properties_ui('mouthTension').update(min=0., max=1., default=0.,
        description='Closed mouth: 0 casually shut, 1 pressed')
    property_driver(key.driver_add('value'), rig, 'mouth', 'max(0,min(1,control))')
    key = body.shape_key_add(name='Closed mouth tension', from_mix=False)
    key.data.foreach_set('co', (rest+tense-relaxed).ravel())
    curve = key.driver_add('value')
    property_driver(curve, rig, 'mouth', 'max(0,min(1,control))*max(0,min(1,tension))')
    var = curve.driver.variables.new()
    var.name, var.type = 'tension', 'SINGLE_PROP'
    var.targets[0].id, var.targets[0].data_path = rig, '["mouthTension"]'
    jaw = rig.pose.bones['jaw']
    jaw.rotation_mode = 'AXIS_ANGLE'
    axis = jaw.bone.matrix_local.to_3x3().inverted()@Vector((1., 0., 0.))
    jaw.rotation_axis_angle = (0., *axis)
    property_driver(jaw.driver_add('rotation_axis_angle', 0), rig, 'mouth',
                    f'max(0,min(1,-control))*{math.radians(15.)}')
    rig['mouth4Recipe'] = json.dumps(recipe)


def install_breath(rig):
    """Native cyclic phase drivers on existing jaw, spine and chest bones."""
    from mathutils import Vector
    from readiness.mouth_rig import property_driver
    from readiness.hypnopet_actions import (BREATH_JAW_DEGREES, BREATH_SPINE_DEGREES,
                                           BREATH_CHEST_DEGREES)
    rig['breath'] = 0.
    rig.id_properties_ui('breath').update(min=0., max=1., default=0.,
        description='Cyclic breath phase: 0 exhale, .5 inhale, 1 exhale; idle cycle 2.5 seconds')
    wave = '(0.5*(1-cos(6.283185307179586*phase)))'
    jaw = rig.pose.bones['jaw']
    curve = jaw.driver_add('rotation_axis_angle', 0)
    driver = curve.driver
    while driver.variables:
        driver.variables.remove(driver.variables[0])
    driver.type = 'SCRIPTED'
    for name, prop in [('mouth', 'mouth'), ('phase', 'breath')]:
        var = driver.variables.new(); var.name = name; var.type = 'SINGLE_PROP'
        var.targets[0].id, var.targets[0].data_path = rig, '["'+prop+'"]'
    driver.expression = (f'{math.radians(15.)}*max(0,min(1,-mouth))+'
                        f'{math.radians(BREATH_JAW_DEGREES)}*{wave}*max(0,1-abs(mouth))')
    for name, degrees in [('spine', BREATH_SPINE_DEGREES), ('chest', BREATH_CHEST_DEGREES)]:
        bone = rig.pose.bones[name]
        bone.rotation_mode = 'AXIS_ANGLE'
        axis = bone.bone.matrix_local.to_3x3().inverted()@Vector((1., 0., 0.))
        bone.rotation_axis_angle = (0., *axis)
        property_driver(bone.driver_add('rotation_axis_angle', 0), rig, 'breath',
                        f'{math.radians(degrees)}*(0.5*(1-cos(6.283185307179586*control)))')
    rig['mouth4BreathInstalled'] = True


def idle_cycle(rig):
    """Install a playable native idle demonstration; direct posing detaches it."""
    import bpy
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    existing = bpy.data.actions.get('Hypnopet calm breathing idle')
    if existing:
        rig.animation_data.action = existing
        rig.animation_data.action_slot = existing.slots[0]
    for frame, value in [(1, 0.), (31, 1.)]:
        rig['breath'] = value
        rig.keyframe_insert(data_path='["breath"]', frame=frame)
    action = rig.animation_data.action
    action.name = 'Hypnopet calm breathing idle'
    action.use_fake_user = True
    action['hypnopetMouth4Idle'] = True
    bag = action_get_channelbag_for_slot(action, rig.animation_data.action_slot)
    for curve in bag.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = 'LINEAR'
        if not any(modifier.type == 'CYCLES' for modifier in curve.modifiers):
            curve.modifiers.new('CYCLES')
    scene = bpy.context.scene
    scene.render.fps = 12
    scene.frame_start, scene.frame_end = 1, 90
    scene.frame_set(1)


def apply(rig, bones, steps=(), *, mouth=0., blink=0., breath=0., **legacy):
    """Pose with the driven axis restored after matrix_basis resets."""
    import bpy
    from mathutils import Vector
    from readiness import rig_test as rt
    from readiness.blink_rig import set_blink

    animation = rig.animation_data
    if animation and animation.action and (animation.action.get('hypnopetMouth4Idle')
                                           or animation.action.name == 'Hypnopet calm breathing idle'):
        animation.action = None
    rig['mouth'] = 0.
    if rig.get('mouth4BreathInstalled'):
        rig['breath'] = 0.
    rig.update_tag(); bpy.context.view_layer.update()
    rt.pose(rig, bones, [s for s in steps if s[0] not in ('jaw', 'tongue1', 'tongue2')])
    for name in ['jaw', *(['spine', 'chest'] if rig.get('mouth4BreathInstalled') else [])]:
        bone = rig.pose.bones[name]
        axis = bone.bone.matrix_local.to_3x3().inverted()@Vector((1., 0., 0.))
        bone.rotation_axis_angle[1:] = axis
    rig['mouth'] = float(mouth)
    if 'mouthTension' in rig:  # Historical two-key candidate scenes only.
        rig['mouthTension'] = float(legacy.get('mouthTension', 0.))
    if rig.get('mouth4BreathInstalled'):
        rig['breath'] = float(breath)
    set_blink(rig, blink)
    bpy.context.view_layer.update()


LOOK_CONTROLS = {
    'fur_glow': (1., 'Fur glow intensity when the look is applied.'),
    'horn_glow': (0., 'Horn glow intensity when the look is applied.'),
    'horn_phase': (0., 'Normalized horn effect phase when the look is applied.'),
}


def install_look_controls(rig):
    """Reserve float channels for look development without adding drivers."""
    for name, (value, description) in LOOK_CONTROLS.items():
        rig[name] = value
        rig.id_properties_ui(name).update(min=0., max=1., soft_min=0., soft_max=1.,
                                          default=value, description=description)


def v39_key(raw, bound, target):
    """Transfer the evaluated displacement into the pre-armature basis."""
    if raw.shape != bound.shape or bound.shape != target.shape:
        raise ValueError('V39 and both rest surfaces must share vertex IDs')
    return (raw+(target-bound)).astype(np.float32)
