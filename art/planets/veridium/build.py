"""Veridium as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Veridium):
- the metal ground: "a silvered world formed almost entirely of metal. The surface is largely coated in titanium and aluminum"
  (p1), its "dull, metallic crust" (p1) and "gunmetal surface" (p5): silver and steel-blue plated uplands, lit as one height
  field, with worn ranges on the high ground.
- the soil: "iron-rich soil, which is filled with valuable ores" (p1): dark warm gunmetal lowlands with bronze ore in them.
- the veins: "veins of heavy metals striking their way deep into the dull, metallic crust" (p1): dark lead and bronze threads in
  the crust, running out in places.
- the rivers: "Liquid metal rivers carve chrome tracks through iron-rich soil" (p1): chrome threads that follow the land's own
  drainage (a flow model over the height field), branching and gathering into level pools in the deep basins; they carry the
  sheen when the sun's reflection passes over them.
- the vegetation: "silvery, mineral-plated vegetation" (p1), "shining metallic trees and silvery underbrush" (p5): a dull
  iridescent canopy in the lowlands, brass to steel blue to lilac.
- the factoryscape: "its factories coming to coat nearly the entirety of its surface" (p5): a fine granular mottle over the land,
  as built-up ground looks from far off (no grid).
- the worldship: "the planet may not be a planet at all, but rather an alien superstructure" (p3): only the faintest large-scale
  regularity, a few very long straight worn ridges along great circles and plains that step down in low terraces. Never resolved.
- the metal's sheen: a broad soft gloss where the sun's reflection falls on the disc, strongest on the rivers and the plating,
  sliding over the metal as it turns.
- steam and smoke: "a planet of supermassive hissing pistons, roaring forges" (p5): thin pale veils off the industrial lowlands,
  on their own, faster turn.
- night: "glowing furnaces" (p5), but "The planet now lies eerily silent" and "the demand for Veridium's factories has troughed"
  (p10): a sparse scatter of faint warm points, with three brighter knots where "a few select factories have been commandeered by
  King Kozrak ... in the planet's shipyards" (p10).
- the forges firing: "a low rumble that vibrates across the surface, slowly building into a crescendo over the centuries as its
  Xalian inhabitants work to revitalize its once booming industrial sector" (p10), "roaring forges, and glowing furnaces" (p5):
  once a turn, as each of the three shipyard districts comes round toward evening, a wave of heat runs outward from the forge down
  the liquid metal channels, the rivers glowing orange as it passes, then cooling back to chrome. A ring-shaped window onto a map of
  the rivers' own material (forge.png), heated.

Run from the repo root after textures.py: python art/planets/veridium/build.py
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
SPIN, STEAM = 151.3, 103.7  # seconds per turn: the ground, and the steam and smoke blowing over it
FORGES = [tuple(float(v) for v in ln.split()) for ln in open(os.path.join(KIT.out, 'forges.txt')) if ln.strip()]
FORGE_XY = [(lo / (2 * math.pi) * WT, (la / math.pi + .5) * HT) for lo, la in FORGES]
OFFSET = -.05  # where across the disc (in radii, + toward the evening side) the wave starts: it runs as the district turns toward dusk


def forge_times():
    """When each forge fires, seconds into the ground's turn."""
    return [((1.25 - (x - OFFSET * R) / WT) % 1.0) * SPIN for x, _ in FORGE_XY]


def planet(p, width=None):
    small = width is not None
    d = KIT.base_defs(p, air=('#c4d0e0', '#b4c2d6', '#7a88a8'), haze=('#c8d2de', '#bcc8d8', '#d4dce8'))
    d.append(KIT.map_image(p, 'ground', 'surface.png', 84, width, 1.2 if small else 1.0))
    d.append(KIT.map_image(p, 'steam', 'steam.png', 78, width))
    d.append(KIT.map_image(p, 'sheen', 'sheen.png', 80, width))
    d.append(KIT.map_image(p, 'lights', 'lights.png', 80, width, 1.4 if small else 1.0))
    d.append(KIT.map_image(p, 'forge', 'forge.png', 82, width))
    # the sun's reflection on the disc, in screen space: the sheen map shows only through it
    d.append('<mask id="%s-lobe" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('lobe.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    d.append('<mask id="%s-deep" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('deepnight.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<radialGradient id="%s-limbdark" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".6" stop-color="#fff"/><stop offset=".92" stop-color="#d4d8e0"/><stop offset="1" stop-color="#a4abb8"/></radialGradient>' % (p, f(C), f(C), f(R)))
    # the forges' windows: a ring running outward (the front of the heat) and a soft disc behind it (the metal still hot, cooling)
    d.append('<radialGradient id="%s-ring"><stop offset="0" stop-color="#000"/><stop offset=".5" stop-color="#000"/><stop offset=".8" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)
    d.append('<radialGradient id="%s-trail"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)
    win = []
    for (sx, sy), t0 in zip(FORGE_XY, forge_times()):
        beg = 'begin="-%.3fs"' % (SPIN - t0)  # the clock starts at the burst

        def anim(attr, pts):
            ts, vs = zip(*pts)
            kt = ';'.join(['0'] + ['%.5f' % (t / SPIN) for t in ts] + ['1'])
            return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
                attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, SPIN, beg, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))
        for x0 in TILE_X:
            cx, cy = f(x0 + sx), f(TILE_Y + sy)
            win.append('<circle cx="%s" cy="%s" r="0" fill="url(#%s-trail)" opacity="0">%s%s</circle>' % (
                cx, cy, p,
                anim('opacity', [(.3, '0'), (3, '.9'), (9, '.8'), (19, '0')]),
                anim('r', [(.3, '6'), (4, '40'), (10, '70'), (19, '84')])))
            win.append('<circle cx="%s" cy="%s" r="0" fill="url(#%s-ring)" opacity="0">%s%s</circle>' % (
                cx, cy, p,
                anim('opacity', [(.2, '0'), (1.5, '1'), (8, '1'), (13, '0')]),
                anim('r', [(.2, '10'), (4, '52'), (8, '84'), (13, '110')])))
    d.append('<mask id="%s-fw" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(win)))

    o = []
    # the lit world: the ground (rivers, pools, plating, soil and canopy are all in its map), the steam and smoke over it
    o.append(KIT.lensed(p, spin(tiles(p, 'ground'), SPIN) + '<g class="lyr-steam">%s</g>' % spin(tiles(p, 'steam'), STEAM)))
    # the metal's sheen where the sun's reflection falls
    o.append('<g class="lyr-sheen" style="mix-blend-mode:screen" mask="url(#%s-lobe)">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'sheen'), SPIN))))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbdark)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))  # inside the disc
    o.append(KIT.haze(p))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the furnaces' light on the night side, faded before the limb
    o.append('<g class="lyr-lights" style="mix-blend-mode:screen" mask="url(#%s-deep)"><g mask="url(#%s-lf)">%s</g></g>' % (p, p, KIT.lensed(p, spin(tiles(p, 'lights'), SPIN))))
    # the forges firing, above the night (it makes its own light)
    o.append('<g class="lyr-forge" style="mix-blend-mode:screen" mask="url(#%s-lf)">%s</g>' % (p, KIT.lensed(p, spin('<g mask="url(#%s-fw)">%s</g>' % (p, tiles(p, 'forge')), SPIN))))
    o.append('<circle cx="%s" cy="%s" r="%s" fill="none" stroke="#05060d" stroke-width="3.6" mask="url(#%s-nightm)"/>' % (f(C), f(C), f(R - .3), p))
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('v')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB', 'forges at', ['%.1f' % t for t in forge_times()])
