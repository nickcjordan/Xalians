"""Helpers used inside Blender only."""
import bpy
import numpy as np

CONTROLS = ("mouth", "blink", "breath", "fur_glow", "horn_glow", "horn_phase")


def array(data, key="value", width=1, dtype="f"):
    flat = np.empty(len(data) * width, dtype)
    data.foreach_get(key, flat)
    return flat.reshape(-1, width) if width > 1 else flat


def pose(scene, name, index):
    rig = scene.objects["rig"]
    anim = rig.animation_data_create()
    action = bpy.data.actions[name]
    if anim.action != action:
        anim.action = action
        anim.action_slot = action.slots[0]
        rig.update_tag()
    scene.frame_set(index + 1)
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


def add_horn_pass(scene):
    """Record the visible horn coverage without changing any shader closure."""
    layer = bpy.context.view_layer
    if any(a.name == "HornMask" for a in layer.aovs):
        raise ValueError("HornMask AOV is already present")
    aov = layer.aovs.add()
    aov.name = "HornMask"
    aov.type = "VALUE"
    count = 0
    # Several body slots can point at one material. Each AOV writer adds its value.
    for mat in dict.fromkeys(scene.objects["body"].data.materials):
        if not mat or not mat.node_tree:
            continue
        tree = mat.node_tree
        attr = next((n for n in tree.nodes if n.type == "ATTRIBUTE"
                     and n.attribute_name == "look_horn"), None)
        if attr:
            output = tree.nodes.new("ShaderNodeOutputAOV")
            output.aov_name = aov.name
            output.location = (attr.location.x + 240, attr.location.y - 240)
            tree.links.new(attr.outputs["Fac"], output.inputs["Value"])
            count += 1
    if not count:
        raise ValueError("Missing look_horn material attribute")
    layer.update()
    if not aov.is_valid:
        raise ValueError("HornMask render pass unavailable")


def add_eye_pass(scene):
    """Use the same camera samples and occluders as the visible horn pass."""
    layer = bpy.context.view_layer
    if any(a.name == "EyeMask" for a in layer.aovs):
        raise ValueError("Duplicate EyeMask")
    eyes = [scene.objects[name] for name in ("eye-left", "eye-right")]
    materials = {slot.material for ob in eyes for slot in ob.material_slots}
    if any(not ob.material_slots for ob in eyes) or not all(m and m.node_tree for m in materials):
        raise ValueError("Missing eye shader")
    if any(slot.material in materials for ob in scene.objects if ob not in eyes for slot in ob.material_slots):
        raise ValueError("Another surface uses an eye shader")
    aov = layer.aovs.add()
    aov.name = "EyeMask"
    aov.type = "VALUE"
    for mat in materials:
        output = mat.node_tree.nodes.new("ShaderNodeOutputAOV")
        output.aov_name = aov.name
        output.inputs["Value"].default_value = 1
    layer.update()
    if not aov.is_valid:
        raise ValueError("EyeMask render pass unavailable")


def use_device(scene, device):
    """CPU, or the one OptiX GPU. No fallback: frames from different devices differ by a small fixed offset."""
    if device == "CPU":
        scene.cycles.device = "CPU"
        return
    if device != "OPTIX":
        raise ValueError(f"Unknown render device {device}")
    bpy.context.preferences.use_preferences_save = False
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.refresh_devices()
    prefs.compute_device_type = "OPTIX"
    for entry in prefs.devices:
        entry.use = entry.type == "OPTIX"
    active = [entry.name for entry in prefs.devices if entry.use]
    if len(active) != 1 or not prefs.has_active_device():
        raise RuntimeError(f"Expected exactly one OptiX GPU, got {active}")
    scene.cycles.device = "GPU"
    print("Render device OPTIX", active[0], flush=True)


def render_settings(scene, threads):
    scene.render.engine = "CYCLES"
    c, r = scene.cycles, scene.render
    c.device = "CPU"
    c.use_denoising = c.use_adaptive_sampling = c.use_animated_seed = False
    c.seed = 654
    r.use_persistent_data = True
    r.threads_mode = "FIXED"
    r.threads = threads
    r.use_border = r.use_motion_blur = False
    r.film_transparent = True
    r.resolution_percentage = 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 15
