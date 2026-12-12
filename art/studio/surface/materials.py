"""Studio materials. All driver dependencies are native to the saved file."""

import json

import bpy
import numpy as np

from surface.binding import array, attr
from surface.coat import smooth, unit


class Graph:
    @classmethod
    def existing(cls, mat):
        g = cls.__new__(cls)
        g.mat = mat
        g.tree = mat.node_tree
        g.output = next(n for n in g.tree.nodes if n.type == "OUTPUT_MATERIAL")
        return g

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        # The coat, pearl and eye cards are visible material effects. Avoid
        # spending direct-light samples on millions of potential emitters.
        self.mat.cycles.emission_sampling = "NONE"
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.output = self.node("OutputMaterial")

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def node(self, kind, **kw):
        node = self.tree.nodes.new("ShaderNode" + kind)
        for key, value in kw.items():
            self.put(node.inputs[key.replace("_", " ")], value)
        return node

    def finish(self, surface):
        self.put(self.output.inputs[0], surface)
        columns = {}

        def layout(n, depth):
            if n in columns and columns[n] >= depth:
                return
            columns[n] = depth
            for socket in n.inputs:
                for link in socket.links:
                    layout(link.from_node, depth + 1)

        layout(self.output, 0)
        used = {}
        for node, d in columns.items():
            node.location = (-d * 285, used.get(d, 0))
            used[d] = node.location.y - 220 - 22 * len(node.inputs)
        return self.mat

    def attribute(self, name, output="Color"):
        node = self.node("Attribute")
        node.attribute_name = name
        return node.outputs[output]

    def math(self, op, a, b=0.0):
        n = self.node("Math")
        n.operation = op
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def mix(self, t, a, b):
        n = self.node("MixRGB")
        for i, v in enumerate((t, a, b)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def control(self, rig, name):
        node = self.node("Value")
        node.label = name
        curve = node.outputs[0].driver_add("default_value")
        d = curve.driver
        d.type = "AVERAGE"
        v = d.variables.new()
        v.type = "SINGLE_PROP"
        v.targets[0].id = rig
        v.targets[0].data_path = '["' + name + '"]'
        return node.outputs[0]

    def ramp(self, fac, stops):
        n = self.node("ValToRGB", Fac=fac)
        els = n.color_ramp.elements
        for j, (pos, col) in enumerate(stops):
            el = els[j] if j < 2 else els.new(pos)
            el.position = pos
            el.color = (*col, 1.0)
        return n.outputs[0]


def fiber(rig, trial="D", *, tufts=(), double_coat=False):
    g = Graph("Honey | brushed fibers")
    color = g.attribute("coat_color")
    facing = g.node("VectorMath")
    facing.operation = "DOT_PRODUCT"
    g.put(facing.inputs[0], g.attribute("skin_normal", "Vector"))
    g.put(facing.inputs[1], g.node("NewGeometry").outputs["Incoming"])
    edge = g.node(
        "MapRange",
        Value=g.math("ABSOLUTE", facing.outputs["Value"]),
        From_Min=0.36,
        From_Max=0.02,
        To_Min=0.0,
        To_Max=1.0,
    ).outputs[0]
    # Warm ends of ruff locks and toes that face the camera at the root.
    zone = g.attribute("zone", "Fac")
    if double_coat:
        # A lifted foreleg clears the shadow of the chest. Limit the
        # gold return there, easing in beyond the reach of the pile.
        arm = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 5)), .3)
        height = g.node("SeparateXYZ", Vector=g.node("NewGeometry").outputs["Position"]).outputs["Z"]
        rise = g.math("SUBTRACT", height, g.attribute("pile_root_height", "Fac"))
        lifted = g.node("MapRange", Value=rise, From_Min=.028, From_Max=.148).outputs[0]
        honey = g.node("MixRGB")
        honey.blend_type = "MULTIPLY"
        g.put(honey.inputs[0], g.math("MULTIPLY", arm, lifted))
        g.put(honey.inputs[1], color)
        honey.inputs[2].default_value = (.76, .69, .72, 1)
        color = honey.outputs[0]
    edge_zone = g.math(
        "MAXIMUM",
        g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 8)), 1.5),
        g.math("GREATER_THAN", zone, 16.5),
    )
    guard = g.math("POWER", g.node("HairInfo").outputs["Intercept"], 2.5)
    edge = g.math(
        "MAXIMUM", edge, g.math("MULTIPLY", edge_zone, g.math("MULTIPLY", guard, 0.47))
    )
    warm = g.node("MixRGB")
    warm.blend_type = "MULTIPLY"
    g.put(
        warm.inputs[0], g.math("MULTIPLY", edge, g.attribute("cream_fraction", "Fac"))
    )
    g.put(warm.inputs[1], color)
    warm.inputs[2].default_value = (0.52, 0.39, 0.30, 1)
    # Darken the exposed base of a guard lock without recoloring the plush.
    # Adjacent fibers share one pigment from the center of the patch.
    lock = g.attribute("guard_lock", "Fac")
    root_shade = lock
    if double_coat:
        # Keep the original shading on the pom. Compressed body guards
        # show their roots when the ears lift, so use full shaft color.
        root_shade = g.math("MULTIPLY", lock, g.math("GREATER_THAN", zone, 15.5))
    base = g.node(
        "MapRange",
        Value=g.node("HairInfo").outputs["Intercept"],
        From_Min=0.29,
        From_Max=0.92,
        To_Min=1.0,
        To_Max=0.0,
    ).outputs[0]
    depth = g.node("MixRGB")
    depth.blend_type = "MULTIPLY"
    g.put(depth.inputs[0], g.math("MULTIPLY", root_shade, base))
    g.put(depth.inputs[1], warm.outputs[0])
    depth.inputs[2].default_value = (0.86, 0.81, 0.74, 1)
    color = depth.outputs[0]
    if tufts:
        # Denser pigment below each crest and on the tucked outer fibers.
        # Zero depth leaves the original velvet and guard colors intact.
        density = g.attribute("tuft_depth", "Fac")
        rim_depth = g.math("MAXIMUM", 0, g.math("SUBTRACT", density, 0.69))
        extent = g.math("MULTIPLY", density, g.math("POWER", base, 1.3))
        root = g.math("MINIMUM", 1, g.math("ADD", extent, rim_depth))

        def stain(source, effect, rgb):
            layer = g.node("MixRGB")
            layer.blend_type = "MULTIPLY"
            g.put(layer.inputs[0], effect)
            g.put(layer.inputs[1], source)
            layer.inputs[2].default_value = (*rgb, 1)
            return layer.outputs[0]

        color = stain(color, root, (0.53, 0.34, 0.19))
        # Only long gold hair on the back and upper legs carries the
        # lighter tips. Keep the rig-controlled emission independent.
        end = g.node(
            "MapRange", Value=g.node("HairInfo").outputs["Intercept"],
            From_Min=0.63, From_Max=0.84, To_Min=0, To_Max=1,
        ).outputs[0]
        gloss = g.math("MULTIPLY", end, g.attribute("tuft_tip", "Fac"))
        color = stain(color, gloss, (1.22, 1.17, 1.13))
    h = g.node("BsdfHairPrincipled")
    h.model = "CHIANG"
    h.parametrization = "COLOR"
    h.inputs["Roughness"].default_value = 0.62
    h.inputs["Radial Roughness"].default_value = 0.68
    h.inputs["Coat"].default_value = 0.0
    g.put(h.inputs["Color"], color)
    if trial != "A":
        h.inputs["Roughness"].default_value = 0.79
        h.inputs["Radial Roughness"].default_value = 0.82
        boosted = g.node("VectorMath")
        boosted.operation = "SCALE"
        g.put(boosted.inputs[0], color)
        boosted.inputs["Scale"].default_value = 1.15
        g.put(h.inputs["Color"], boosted.outputs[0])
    # Broad secondary scattering lobe for the soft, high-albedo undercoat.
    blend = g.node("VectorMath")
    blend.operation = "ADD"
    g.put(blend.inputs[0], g.node("NewGeometry").outputs["Normal"])
    wrap = g.node("VectorMath")
    wrap.operation = "MULTIPLY_ADD"
    g.put(wrap.inputs[0], g.attribute("skin_normal", "Vector"))
    wrap.inputs[1].default_value = (0.255, 0.255, 0.255)
    wrap.inputs[2].default_value = (0.29, -0.20, 0.62)
    g.put(blend.inputs[1], wrap.outputs[0])
    norm = g.node("VectorMath")
    norm.operation = "NORMALIZE"
    g.put(norm.inputs[0], blend.outputs[0])
    # Indirect reflection is limited to suppress successive saturated bounces.
    brighter = g.node("VectorMath")
    brighter.operation = "SCALE"
    g.put(brighter.inputs[0], color)
    brighter.inputs["Scale"].default_value = 1.09
    scattered = g.mix(
        g.node("LightPath").outputs["Is Camera Ray"],
        (0.46, 0.41, 0.36, 1.0),
        brighter.outputs[0],
    )
    # Increase color separation down at the roots.
    deep = g.node("MixRGB")
    deep.blend_type = "MULTIPLY"
    g.put(
        deep.inputs[0], g.math("SUBTRACT", 1.0, g.node("HairInfo").outputs["Intercept"])
    )
    g.put(deep.inputs[1], scattered)
    deep.inputs[2].default_value = (0.80, 0.73, 0.66, 1.0)
    diffusion = g.node(
        "BsdfDiffuse", Color=deep.outputs[0], Roughness=0.7, Normal=norm.outputs[0]
    )
    shading = g.node("MixShader", Fac=0.16)
    g.put(shading.inputs[1], diffusion.outputs[0])
    g.put(shading.inputs[2], h.outputs[0])
    if trial in ("C", "D"):
        shading.inputs[0].default_value = 0.25
        # A smooth root frame makes adjacent shafts shade as one cushion.
        g.put(blend.inputs[0], g.attribute("skin_normal", "Vector"))
        wrap.inputs[1].default_value = (0.06,) * 3
        wrap.inputs[2].default_value = (0.15, -0.32, 1.55)
        if trial == "D":
            wrap_lobe = g.node("BsdfTranslucent", Color=deep.outputs[0])
            both = g.node("MixShader", Fac=0.10)
            g.put(both.inputs[1], shading.outputs[0])
            g.put(both.inputs[2], wrap_lobe.outputs[0])
            shading = both
    # Favor diffuse scattering on the pale regions. Gold keeps the studio blend.
    cream = g.attribute("cream_fraction", "Fac")
    # The pale belly field feathers over the inner haunch. Keep that
    # transition golden on the leg when the animal rears up.
    haunch = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 4)), 0.3)
    cream = g.math("MULTIPLY", cream, g.math("SUBTRACT", 1, haunch))
    t = g.node("HairInfo").outputs["Intercept"]
    inner = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 16)), 0.3)
    bib = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 9)), 0.3)
    cheek = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 11)), 0.3)
    nap = g.node("VectorMath")
    nap.operation = "MULTIPLY_ADD"
    g.put(nap.inputs[0], g.attribute("skin_normal", "Vector"))
    nap.inputs[1].default_value = (0.18, 0.18, 0.18)
    nap.inputs[2].default_value = (0.43, -0.47, 0.82)
    velvet_normal = g.node("VectorMath")
    velvet_normal.operation = "NORMALIZE"
    g.put(velvet_normal.inputs[0], nap.outputs[0])
    # Lift only ivory fibers. Keep ear velvet and the rest gold unchanged.
    sock = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 7)), 0.3)
    cap = g.math("MULTIPLY", cream, g.math("GREATER_THAN", zone, 16.5))
    toe = g.math(
        "MULTIPLY",
        cream,
        g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 6)), 0.3),
    )
    pale = g.math("MAXIMUM", cap, g.math("MAXIMUM", toe, sock))
    ivory = g.mix(inner, (1.085, 1.088, 1.058, 1), (1.15, 1.055, 0.90, 1))
    ivory = g.mix(cheek, ivory, (1.23, 1.265, 1.246, 1))
    ivory = g.mix(bib, ivory, (1.59, 1.678, 1.666, 1))
    ivory = g.mix(pale, ivory, (1.40, 1.44, 1.38, 1))
    # A broad return through pale fibers facing away from the studio key.
    incident = g.node("VectorMath")
    incident.operation = "DOT_PRODUCT"
    g.put(incident.inputs[0], g.attribute("skin_normal", "Vector"))
    incident.inputs[1].default_value = (0.53, -0.37, 0.77)
    shadow = g.node(
        "MapRange",
        Value=incident.outputs["Value"],
        From_Min=0.5,
        From_Max=-0.3,
        To_Min=0.0,
        To_Max=1.0,
    ).outputs[0]
    gain = g.math(
        "ADD",
        1.0,
        g.math("MULTIPLY", shadow, g.math("ADD", 0.13, g.math("MULTIPLY", inner, 0.5))),
    )
    # Limit the response of the standing ruff when it rotates up toward
    # the key. The fine velvet in a downward-facing fold needs more return.
    mask = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 12)), 0.3)
    down = g.node(
        "MapRange",
        Value=incident.outputs["Value"],
        From_Min=0.28,
        From_Max=-0.55,
        To_Min=0.0,
        To_Max=1.0,
    ).outputs[0]
    gain = g.math(
        "ADD",
        gain,
        g.math(
            "MULTIPLY",
            down,
            g.math(
                "ADD", g.math("MULTIPLY", mask, 0.56), g.math("MULTIPLY", cheek, 0.43)
            ),
        ),
    )
    up = g.node("SeparateXYZ", Vector=g.attribute("skin_normal", "Vector")).outputs["Z"]
    orientation = g.node(
        "MapRange", Value=up, From_Min=-0.48, From_Max=0.50, To_Min=0.32, To_Max=-0.15
    ).outputs[0]
    gain = g.math("ADD", gain, g.math("MULTIPLY", bib, orientation))
    boost = g.node("VectorMath")
    boost.operation = "SCALE"
    g.put(boost.inputs[0], ivory)
    g.put(boost.inputs["Scale"], gain)
    # The recessed side of the bib sees cool fill through the long fringe.
    tint = g.node("MixRGB")
    tint.blend_type = "MULTIPLY"
    g.put(tint.inputs[0], g.math("MULTIPLY", bib, shadow))
    g.put(tint.inputs[1], boost.outputs[0])
    tint.inputs[2].default_value = (1.09, 0.975, 0.90, 1)
    ivory = tint.outputs[0]
    milk = g.node("MixRGB")
    milk.blend_type = "MULTIPLY"
    g.put(
        milk.inputs[0],
        g.math("MAXIMUM", edge, g.math("MULTIPLY", edge_zone, g.math("POWER", t, 4))),
    )
    g.put(milk.inputs[1], ivory)
    milk.inputs[2].default_value = (0.65, 0.58, 0.53, 1)
    ivory = milk.outputs[0]
    if double_coat:
        ruff = g.math("MAXIMUM", bib, cheek)
        cream_mix = g.node("MixRGB")
        cream_mix.blend_type = "MULTIPLY"
        g.put(cream_mix.inputs[0], ruff)
        g.put(cream_mix.inputs[1], ivory)
        cream_mix.inputs[2].default_value = (1.015, 1.019, 1.028, 1)
        ivory = cream_mix.outputs[0]
        # Only the deeper ruff carries this warm return. Preserve the
        # original shader at the mouth, mask, ears and paws.
        shade = g.attribute("pile_shade", "Fac")
        shaft = g.node("MapRange", Value=t, From_Min=.02, From_Max=.34,
                       To_Min=1, To_Max=0).outputs[0]
        cream_tint = g.node("MixRGB")
        cream_tint.blend_type = "MULTIPLY"
        g.put(cream_tint.inputs[0], g.math("MULTIPLY", shade, shaft))
        g.put(cream_tint.inputs[1], ivory)
        cream_tint.inputs[2].default_value = (.78, .78, .76, 1)
        ivory = cream_tint.outputs[0]
    if tufts:
        ivory = stain(ivory, root, (0.74, 0.61, 0.48))
    lobe = g.node(
        "BsdfDiffuse", Color=ivory, Normal=velvet_normal.outputs[0], Roughness=0.0
    )
    selected = g.math(
        "MAXIMUM",
        inner,
        g.math(
            "MAXIMUM",
            bib,
            g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 12)), 0.3),
        ),
    )
    selected = g.math("MAXIMUM", selected, g.math("MULTIPLY", cream, 0.34))
    selected = g.math("MAXIMUM", selected, g.math("MAXIMUM", pale, cheek))
    velvet = g.node("MixShader", Fac=g.math("MULTIPLY", selected, 0.78))
    g.put(velvet.inputs[1], shading.outputs[0])
    g.put(velvet.inputs[2], lobe.outputs[0])
    # Camera-visible amber scattering. Reserve energy at the brightest tips.
    rim = g.node(
        "MapRange",
        Value=g.math("ABSOLUTE", facing.outputs["Value"]),
        From_Min=0.7,
        From_Max=0.05,
        To_Min=0.0,
        To_Max=1.0,
    ).outputs[0]
    tip = g.math(
        "MULTIPLY",
        g.math("ADD", 0.18, g.math("MULTIPLY", rim, 0.30)),
        g.math("POWER", t, 2),
    )
    gold = g.node(
        "MapRange", Value=cream, From_Min=0.03, From_Max=0.28, To_Min=1.0, To_Max=0.0
    ).outputs[0]
    level = g.control(rig, "fur_glow")
    gold = g.math("MULTIPLY", gold, g.math("SUBTRACT", 1.0, cheek))
    amount = g.math(
        "MULTIPLY", gold, g.math("MULTIPLY", g.math("MINIMUM", level, 1), 1 / 3)
    )
    if double_coat:
        pelt = g.math("MAXIMUM", g.math("LESS_THAN", zone, 5.5),
                      g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 14.5)), .8))
        crown = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", zone, 10)), .4)
        pelt = g.math("MAXIMUM", pelt, crown)
        base_tip = g.math("ADD", .11, g.math("MULTIPLY", rim, .21))
        tip = g.math("ADD", tip, g.math("MULTIPLY", pelt, g.math("SUBTRACT", base_tip, tip)))
    strength = g.math("MULTIPLY", amount, g.math("ADD", 0.10, tip))
    camera = g.node("LightPath").outputs["Is Camera Ray"]
    glow = g.node("Emission", Strength=3.34, Color=(1.0, 0.495, 0.055, 1))
    out = g.node("MixShader", Fac=g.math("MULTIPLY", strength, camera))
    g.put(out.inputs[1], velvet.outputs[0])
    g.put(out.inputs[2], glow.outputs[0])

    # Preserve idle. During the pulse, replace part of the shaded return
    # with radiance. Film exposure and white balance are fixed by the studio.
    active = g.node("MapRange", Value=level, From_Min=1, From_Max=3).outputs[0]
    pulse = g.math(
        "SUBTRACT", 1.0, g.math("POWER", g.math("SUBTRACT", 1.0, active), 1.9)
    )
    grazing = g.node(
        "MapRange",
        Value=g.math("ABSOLUTE", facing.outputs["Value"]),
        From_Min=0.49,
        From_Max=0.23,
    ).outputs[0]
    end = g.node("MapRange", Value=t, From_Min=0.20, From_Max=0.79).outputs[0]
    edge_heat = g.math(
        "MULTIPLY", grazing, g.math("ADD", 0.65, g.math("MULTIPLY", 0.35, end))
    )
    # Keep cooler planes, tucked thighs and the far pair of legs amber
    # even at full intensity. Use the deformed normal and the incident
    # camera direction so the bright edge follows the moving silhouette.
    slope = g.node("VectorMath")
    slope.operation = "DOT_PRODUCT"
    g.put(slope.inputs[0], g.attribute("skin_normal", "Vector"))
    slope.inputs[1].default_value = (0.085, -0.145, 0.982)
    incoming = g.node("SeparateXYZ", Vector=g.node("NewGeometry").outputs["Incoming"])
    side = incoming.outputs["X"]
    far = g.math("MULTIPLY", g.attribute("limb_side", "Fac"), side)
    far = g.math("MAXIMUM", 0, g.math("MULTIPLY", far, -0.35))
    edge_falloff = g.math("SUBTRACT", 1, g.math("ABSOLUTE", facing.outputs["Value"]))
    plane = g.math(
        "ADD",
        g.math("MULTIPLY", slope.outputs["Value"], 0.55),
        g.math("MULTIPLY", edge_falloff, 0.38),
    )
    heat = g.math("SUBTRACT", g.math("ADD", 0.29, plane), far)
    # Keep a grouped lock luminous at the end and deep in the trough.
    grain = g.math(
        "MULTIPLY",
        g.math("SUBTRACT", t, 0.62),
        g.math("ADD", 0.28, g.math("MULTIPLY", lock, 0.32)),
    )
    # Relative tilt limits the broad return on top-facing surfaces
    # when looking down into the nap. Keep the true rim independent.
    elevation = g.node(
        "MapRange",
        Value=incoming.outputs["Z"],
        From_Min=0,
        From_Max=0.42,
        To_Min=-0.031,
        To_Max=0.127,
    ).outputs[0]
    heat = g.math("SUBTRACT", g.math("ADD", heat, grain), elevation)
    if double_coat:
        # Carry the silhouette rim through the pulse. The exposed ends
        # now inherit almost the same heat as the core of each lock.
        heat = g.math("SUBTRACT", heat, g.math("MULTIPLY", grain, g.math("MULTIPLY", pelt, .93)))
        heat = g.math("SUBTRACT", heat, g.math("MULTIPLY", crown, .31))
        flat = g.math("MULTIPLY", grazing, .89)
        edge_heat = g.math("ADD", edge_heat, g.math("MULTIPLY", pelt, g.math("SUBTRACT", flat, edge_heat)))
    body_fire = g.ramp(
        heat,
        [
            (0, (2.18, 0.54, 0.014)),
            (0.27, (2.46, 0.702, 0.037)),
            (0.48, (3.19, 1.36, 0.094)),
            (0.715, (3.75, 2.14, 0.179)),
            (1, (4.41, 2.85, 0.52)),
        ],
    )
    amber = g.mix(edge_heat, body_fire, (5.5, 3.00, 0.87, 1))
    # Only gold fibers have a hot rim. Ivory takes a warm reflected hue.
    color = g.mix(gold, (4.06, 2.555, 0.935, 1), amber)
    energy = g.math("ADD", 0.402, g.math("MULTIPLY", gold, 0.545))
    effect = g.node(
        "MixShader", Fac=g.math("MULTIPLY", camera, g.math("MULTIPLY", pulse, energy))
    )
    g.put(effect.inputs[1], out.outputs[0])
    g.put(effect.inputs[2], g.node("Emission", Color=color, Strength=1).outputs[0])
    velvet = g.node(
        "BsdfDiffuse",
        Color=(0.125, 0.051, 0.019, 1),
        Roughness=0.75,
        Normal=velvet_normal.outputs[0],
    )
    smile = g.node("MixShader", Fac=g.attribute("smile_band", "Fac"))
    g.put(smile.inputs[1], effect.outputs[0])
    g.put(smile.inputs[2], velvet.outputs[0])
    return g.finish(smile.outputs[0])


def orbital_velvet(g, rig, gain, lash=0.0, *, lower_lid=False):
    """Short matte mask with local grain and the ivory fiber pulse."""
    geo = g.node("TexCoord")
    nap = g.node("TexNoise", Vector=geo.outputs["Object"], Scale=680, Detail=2)
    shade = g.node("MapRange", Value=nap.outputs["Fac"], From_Min=.17, From_Max=.82,
                   To_Min=.91, To_Max=1.09).outputs[0]
    ivory = g.mix(g.math("SUBTRACT", shade, .5), (.78, .76, .75, 1), (1.51, 1.52, 1.49, 1))
    adjust = g.node("VectorMath")
    adjust.operation = "SCALE"
    g.put(adjust.inputs[0], ivory)
    up = g.node("SeparateXYZ", Vector=g.node("NewGeometry").outputs["Normal"]).outputs["Z"]
    lower = g.node("MapRange", Value=up, From_Min=-.18, From_Max=-.81).outputs[0]
    shade_gain = g.math("ADD", 1, g.math("MULTIPLY", 1.55, g.math("POWER", lower, 2)))
    g.put(adjust.inputs["Scale"], g.math("MULTIPLY", gain, shade_gain))
    ivory = adjust.outputs[0]
    axis = g.node("VectorMath")
    axis.operation = "MULTIPLY_ADD"
    g.put(axis.inputs[0], g.node("NewGeometry").outputs["Normal"])
    axis.inputs[1].default_value = (.16, .16, .16)
    axis.inputs[2].default_value = (.43, -.47, .82)
    normal = g.node("VectorMath")
    normal.operation = "NORMALIZE"
    g.put(normal.inputs[0], axis.outputs[0])
    matte = g.node("BsdfDiffuse", Color=g.mix(lash, ivory, (.005, .001, .0005, 1)),
                   Normal=normal.outputs[0], Roughness=.12)
    level = g.node("MapRange", Value=g.control(rig, "fur_glow"), From_Min=1, From_Max=3).outputs[0]
    pulse = g.math("SUBTRACT", 1, g.math("POWER", g.math("SUBTRACT", 1, level), 1.9))
    strength = g.math("MULTIPLY", pulse, g.math("SUBTRACT", 1, lash))
    camera = g.node("LightPath").outputs["Is Camera Ray"]
    # The lower shell sees little of the key. Give it a larger share
    # of the same ivory return during the pulse.
    energy = .76 if lower_lid else .402
    mix = g.node("MixShader", Fac=g.math("MULTIPLY", camera, g.math("MULTIPLY", strength, energy)))
    g.put(mix.inputs[1], matte.outputs[0])
    reflected = (4.06, 3.06, 1.63, 1) if lower_lid else (4.06, 2.555, .935, 1)
    g.put(mix.inputs[2], g.node("Emission", Color=reflected, Strength=1).outputs[0])
    return mix.outputs[0]


def skin(rig, *, double_coat=False):
    g = Graph("Root pigment | nose, smile and pads")
    pigment = g.attribute("root_color")
    # Simulate occlusion as the sealed mouth covers the last sliver of tongue.
    closure = g.node(
        "MapRange", Value=g.control(rig, "mouth"), From_Min=0.62, From_Max=1.0
    )
    pigment = g.mix(
        g.math("MULTIPLY", closure.outputs[0], g.attribute("look_tongue", "Fac")),
        pigment,
        (0.035, 0.008, 0.003, 1.0),
    )
    pigment = g.mix(g.attribute("smile_band", "Fac"), pigment, (0.21, 0.079, 0.032, 1))
    rough = g.mix(g.attribute("look_nose", "Fac"), (0.72,) * 4, (0.23,) * 4)
    base = g.node(
        "BsdfPrincipled",
        Base_Color=pigment,
        Roughness=rough,
        Specular_IOR_Level=g.math(
            "MULTIPLY", 0.35, g.math("SUBTRACT", 1.0, g.attribute("smile_band", "Fac"))
        ),
    )
    # Soft scattering in the pigmented pads keeps the underside legible.
    pad = g.node("BsdfTranslucent", Color=pigment)
    outsole = g.node(
        "MixShader", Fac=g.math("MULTIPLY", 0.36, g.attribute("look_pads", "Fac"))
    )
    g.put(outsole.inputs[1], base.outputs[0])
    g.put(outsole.inputs[2], pad.outputs[0])
    phase = g.control(rig, "horn_phase")
    # The indicated phase selects one color. Narrow variation along the
    # ridge moves around that hue as the action turns the dial.
    scroll = g.math(
        "SUBTRACT", g.attribute("spiral", "Fac"), g.math("MULTIPLY", phase, 2)
    )
    wave = g.math("SINE", g.math("MULTIPLY", scroll, 6.2831853))
    wave = g.math("MULTIPLY", wave, g.math("MULTIPLY", wave, wave))
    hue = g.math("FRACT", g.math("ADD", phase, g.math("MULTIPLY", wave, 0.089)))
    colors = [
        (1.0, 0.135, 0.165),
        (1.0, 0.39, 0.115),
        (1.0, 0.86, 0.12),
        (0.48, 0.87, 0.12),
        (0.17, 0.87, 0.15),
        (0.194, 0.84, 0.37),
        (0.192, 0.85, 0.73),
        (0.19, 0.38, 0.83),
        (0.21, 0.15, 0.90),
        (0.49, 0.15, 0.86),
        (1.0, 0.15, 0.78),
        (1.0, 0.14, 0.38),
        (1.0, 0.135, 0.165),
    ]
    rainbow = g.ramp(hue, [(j / 12, c) for j, c in enumerate(colors)])
    glow = g.node("MapRange", Value=g.control(rig, "horn_glow"), From_Max=1).outputs[0]
    lit = g.math("POWER", glow, 0.8)
    pearl = g.ramp(
        g.math("FRACT", g.attribute("spiral", "Fac")),
        [
            (0.0, (1.44, 1.40, 1.38)),
            (0.15, (1.68, 1.05, 1.25)),
            (0.33, (1.05, 1.47, 1.94)),
            (0.47, (0.97, 1.00, 1.28)),
            (0.60, (1.11, 1.79, 1.51)),
            (0.80, (1.67, 1.43, 1.04)),
            (1.0, (1.44, 1.40, 1.38)),
        ],
    )
    angle = g.node("LayerWeight", Blend=0.37).outputs["Facing"]
    lustre = g.ramp(
        angle,
        [
            (0, (1.6, 1.3, 1.1)),
            (0.45, (1.17, 1.51, 1.78)),
            (0.78, (1.78, 1.41, 1.59)),
            (1, (1.42, 1.76, 1.53)),
        ],
    )
    pearl = g.mix(0.26, pearl, lustre)
    bright_pearl = g.node("VectorMath")
    bright_pearl.operation = "MULTIPLY"
    g.put(bright_pearl.inputs[0], pearl)
    bright_pearl.inputs[1].default_value = (0.88, 1.00, 1.116)
    # The spiral faces turn away from the main softbox at the groove.
    plane = g.node("VectorMath")
    plane.operation = "DOT_PRODUCT"
    g.put(plane.inputs[0], g.node("NewGeometry").outputs["Normal"])
    plane.inputs[1].default_value = (0.64, -0.08, 0.76)
    return_light = g.node(
        "MapRange",
        Value=plane.outputs["Value"],
        From_Min=0.70,
        From_Max=-0.36,
        To_Min=0.925,
        To_Max=1.86,
    )
    shell_color = g.node("VectorMath")
    shell_color.operation = "SCALE"
    g.put(shell_color.inputs[0], bright_pearl.outputs[0])
    g.put(shell_color.inputs["Scale"], return_light.outputs[0])
    bright_pearl = shell_color
    horn = g.node(
        "BsdfPrincipled",
        Base_Color=g.mix(lit, bright_pearl.outputs[0], rainbow),
        Roughness=0.35,
        Metallic=0.14,
        Coat_Weight=0.44,
        Coat_Roughness=0.14,
    )
    pearl_diffuse = g.node(
        "BsdfDiffuse",
        Color=g.mix(lit, bright_pearl.outputs[0], rainbow),
        Normal=(0.43, -0.47, 0.77),
        Roughness=0.0,
    )
    shell = g.node("MixShader", Fac=0.82)
    g.put(shell.inputs[1], horn.outputs[0])
    g.put(shell.inputs[2], pearl_diffuse.outputs[0])
    relief = g.node(
        "MapRange",
        Value=plane.outputs["Value"],
        From_Min=-0.42,
        From_Max=0.94,
        To_Min=1.66,
        To_Max=3.55,
    ).outputs[0]
    gleam = g.math("POWER", g.math("MAXIMUM", 0.0, plane.outputs["Value"]), 16.0)
    radiance = g.mix(g.math("MULTIPLY", 0.62, gleam), rainbow, (1.0, 0.92, 0.85, 1))
    lit_horn = g.node("MixShader", Fac=g.math("MULTIPLY", lit, 0.79))
    g.put(lit_horn.inputs[1], shell.outputs[0])
    g.put(
        lit_horn.inputs[2],
        g.node("Emission", Color=radiance, Strength=relief).outputs[0],
    )
    horn = lit_horn
    mix = g.node("MixShader", Fac=g.attribute("look_horn", "Fac"))
    g.put(mix.inputs[1], outsole.outputs[0])
    g.put(mix.inputs[2], horn.outputs[0])
    haze = g.math(
        "MAXIMUM",
        g.attribute("look_inner_ear", "Fac"),
        g.attribute("look_outer_ear", "Fac"),
    )
    front = g.math(
        "MAXIMUM", g.attribute("look_mask", "Fac"), g.attribute("look_cheek", "Fac")
    )
    front = g.math("MAXIMUM", front, g.attribute("look_muzzle", "Fac"))
    scattering = g.math(
        "MAXIMUM", g.math("MULTIPLY", 0.22, haze), g.math("MULTIPLY", 0.15, front)
    )
    opacity = g.math("ADD", 0.72, scattering)
    shadow = g.node(
        "MixShader",
        Fac=g.math("MULTIPLY", opacity, g.node("LightPath").outputs["Is Shadow Ray"]),
    )
    surface = mix.outputs[0]
    if double_coat:
        up = g.node("SeparateXYZ", Vector=g.node("NewGeometry").outputs["Normal"]).outputs["Z"]
        gain = g.node("MapRange", Value=up, From_Min=.18, From_Max=-.65, To_Min=1.2, To_Max=2.7)
        ring = g.node("MixShader", Fac=g.attribute("orbital_mask", "Fac"))
        g.put(ring.inputs[1], surface)
        g.put(ring.inputs[2], orbital_velvet(g, rig, gain.outputs[0]))
        surface = ring.outputs[0]
    g.put(shadow.inputs[1], surface)
    g.put(shadow.inputs[2], g.node("BsdfTransparent").outputs[0])
    return g.finish(shadow.outputs[0])


def eye(ob):
    p = unit(array(ob.data.vertices, "co"))
    gaze = unit(np.array(ob["gaze"]))
    angle = np.degrees(np.arccos(np.clip(p @ gaze, -1, 1)))
    amber = smooth(p[:, 2], 0.14, -0.42) ** 2
    iris = np.array([0.055, 0.012, 0.003]) + amber[:, None] * np.array(
        [1.55, 0.72, 0.086]
    )
    iris *= (
        1
        + 0.08 * np.sin(74 * np.arctan2(p[:, 2] - gaze[2], p[:, 0] - gaze[0]))[:, None]
    )
    width = (smooth(angle, 29.0, 30.0) * smooth(angle, 46, 44))[:, None]
    color = np.array([0.006, 0.0025, 0.0015]) * (1 - width) + iris * width
    white = smooth(angle, 48.0, 50.0)[:, None]
    color = color * (1 - white) + np.array([0.94, 0.9, 0.84]) * white
    attr(ob.data, "iris", np.c_[color, np.ones(len(p))], "FLOAT_COLOR")
    g = Graph("Glazed amber | " + ob.name)
    normal = g.node("VectorTransform")
    normal.vector_type = "NORMAL"
    normal.convert_from = "WORLD"
    normal.convert_to = "CAMERA"
    g.put(normal.inputs[0], g.node("NewGeometry").outputs["Normal"])
    # Two reflected studio cards in camera space. They stay round in the side view.
    forward = g.node("VectorTransform")
    forward.vector_type = "NORMAL"
    forward.convert_from = "OBJECT"
    forward.convert_to = "CAMERA"
    forward.inputs[0].default_value = tuple(gaze)

    def card(x, y, r):
        direction = g.node("VectorMath")
        direction.operation = "MULTIPLY_ADD"
        g.put(direction.inputs[0], forward.outputs[0])
        direction.inputs[1].default_value = (0.62, 0.62, 0.62)
        direction.inputs[2].default_value = (x, y, -0.38)
        axis = g.node("VectorMath")
        axis.operation = "NORMALIZE"
        g.put(axis.inputs[0], direction.outputs[0])
        dot = g.node("VectorMath")
        dot.operation = "DOT_PRODUCT"
        g.put(dot.inputs[0], normal.outputs[0])
        g.put(dot.inputs[1], axis.outputs[0])
        return g.node(
            "MapRange",
            Value=dot.outputs["Value"],
            From_Min=1 - r * r * 0.65,
            From_Max=1 - r * r * 0.35,
        ).outputs[0]

    catch = g.math("MAXIMUM", card(-0.23, 0.22, 0.143), card(0.13, -0.36, 0.057))
    pigment = g.attribute("iris")
    b = g.node(
        "BsdfPrincipled",
        Base_Color=pigment,
        Roughness=0.18,
        Specular_IOR_Level=0.16,
        Emission_Color=g.mix(catch, pigment, (7.0, 7.0, 7.0, 1.0)),
        Emission_Strength=0.56,
    )
    ob.data.materials[0] = g.finish(b.outputs[0])


def lid(ob, rig, *, double_coat=False):
    profile = json.loads(ob["lidRig"])["profileMotion"]
    axes = np.array([profile[k] for k in ("axis", "forward", "up")])
    u, f, h = (array(ob.data.vertices, "co") @ axes.T).T
    rows = np.array(profile["profile"])
    latitude = np.interp(u, rows[:, 0], rows[:, 1])
    dist = abs(np.arctan2(h, f) - latitude) * np.hypot(f, h) * 1000
    width = 5.3 if "upper" in ob.name else 2.8
    lash = smooth(dist, width + 0.9, width - 0.75)
    attr(ob.data, "look_lids", np.ones(len(u), "f"))
    attr(ob.data, "lash", lash)
    g = Graph("Cream velvet | " + ob.name)
    if double_coat:
        head = g.node("VectorTransform", Vector=tuple(axes[1]))
        head.vector_type = "VECTOR"
        head.convert_from = "OBJECT"
        head.convert_to = "WORLD"
        down = g.node("SeparateXYZ", Vector=head.outputs[0]).outputs["Z"]
        low = "lower" in ob.name
        gain = g.node("MapRange", Value=down, From_Min=-.20, From_Max=-.74,
                      To_Min=1.93 if low else 1.22, To_Max=2.12 if low else 1.22)
        lash = g.attribute("lash", "Fac")
        result = orbital_velvet(g, rig, gain.outputs[0], lash, lower_lid=low)
        # The fur beside the lid admits light through the pile. The
        # closed shell needs comparable transmission at the lower margin.
        shadow = g.node("MixShader", Fac=g.math("MULTIPLY", .79, g.node("LightPath").outputs["Is Shadow Ray"]))
        g.put(shadow.inputs[1], result)
        g.put(shadow.inputs[2], g.node("BsdfTransparent").outputs[0])
        ob.data.materials[0] = g.finish(shadow.outputs[0])
        return
    # Match the warm reflected tint of the surrounding mask during a
    # pulse. The dark lash pigment stays independent of the pulse.
    ivory = (1.29, 1.34, 1.30, 1) if "upper" in ob.name else (1.78, 1.845, 1.84, 1)
    amount = g.node(
        "MapRange", Value=g.control(rig, "fur_glow"), From_Min=1, From_Max=2.7
    ).outputs[0]
    shade = g.mix(
        g.attribute("lash", "Fac"),
        g.mix(
            amount,
            ivory,
            tuple(a * b for a, b in zip(ivory, (1.065, 1.015, 0.83, 1), strict=True)),
        ),
        (0.005, 0.001, 0.0005, 1.0),
    )
    # Compensate for missing diffuse return when the whole mask faces
    # down. The lid shells sit in the shadow of the brow and muzzle.
    head = g.node("VectorTransform", Vector=tuple(axes[1]))
    head.vector_type = "VECTOR"
    head.convert_from = "OBJECT"
    head.convert_to = "WORLD"
    orient = g.node("VectorMath")
    orient.operation = "NORMALIZE"
    g.put(orient.inputs[0], head.outputs[0])
    z = g.node("SeparateXYZ", Vector=orient.outputs[0]).outputs["Z"]
    dark = g.node(
        "MapRange", Value=z, From_Min=-0.25, From_Max=-0.7, To_Min=1.0, To_Max=1.85
    )
    tint = g.node("VectorMath")
    tint.operation = "SCALE"
    g.put(tint.inputs[0], shade)
    g.put(tint.inputs["Scale"], dark.outputs[0])
    shade = tint.outputs[0]
    # A broad velvet lobe reduces the dark band on the underside at full blink.
    adjust = g.node("VectorMath")
    adjust.operation = "ADD"
    g.put(adjust.inputs[0], g.node("NewGeometry").outputs["Normal"])
    adjust.inputs[1].default_value = (0.82, -0.87, 1.84)
    normal = g.node("VectorMath")
    normal.operation = "NORMALIZE"
    g.put(normal.inputs[0], adjust.outputs[0])
    b = g.node(
        "BsdfPrincipled",
        Base_Color=shade,
        Roughness=0.82,
        Sheen_Weight=0.08,
        Normal=normal.outputs[0],
    )
    ob.data.materials[0] = g.finish(b.outputs[0])
