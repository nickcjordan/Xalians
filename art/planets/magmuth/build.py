"""Magmuth as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Magmuth):
- the seas: "boiling oceans of lava and molten rock pocked with obsidian islands and jagged spires of volcanic glass" (p1):
  about two fifths of the world molten, under a crust broken into plates that part in bright seams and break up at the shores.
- the islands: "hot desiccated barrens consisting of hardened lava flows ... obsidian and basalt filled with fields of ash"
  (p2); "Almost everything on Magmuth is covered in a thick layer of ash" (p2): near-black basalt under grey ash, glass glinting.
- the fissures: "the cracks in the earth glow an eerie red from the magma that seeps up" (p2), and "Rivers of fire flash
  across the wastes with little to no warning" (p3): a crack network on the land that glows, with surges running along it.
- the sun: "Magmuth orbits a red dwarf star" (p2): a dim, red-orange daylight.
- the air: "thick with volcanic smoke, staining the sky crimson" (p3), "violent ash storms" (p3): dark streaky smoke and ash
  sheared by the wind, a crimson rim of air.
- eruptions: "Erratic volcanic eruptions" (p3), "Geysers erupt unexpectedly, causing it to rain bouts of flame and molten rock"
  (p3): now and then a vent bursts: the crater and flanks light with thrown lava, and fresh ash wells up and drifts east, both
  windows opened briefly onto maps drawn in the planet's own material (eruptfire.png, eruptash.png).

Run from the repo root after textures.py: python art/planets/magmuth/build.py
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, facing_x, spin, stars, surge_mask, tiles)  # noqa: E402

KIT = Kit(HERE)
SPIN, SMOKE_SPIN = 118.3, 96.1  # seconds per turn: the ground, and the smoke and ash blowing over it
LAND = np.array(Image.open(os.path.join(KIT.out, 'landmask.png')), float) / 255
ERUPT = 37.7  # the eruptions' shared clock: four vents fire on it in turn
VOLCANOES = [(float(a) / (2 * math.pi) * WT, (float(b) / math.pi + .5) * HT) for a, b, _ in (ln.split() for ln in open(os.path.join(KIT.out, 'volcanoes.txt')) if ln.strip())]


def on_land(x, y):
    u = int((x / WT) * LAND.shape[1]) % LAND.shape[1]
    v = min(LAND.shape[0] - 1, max(0, int((y / HT) * LAND.shape[0])))
    return LAND[v, u] > .9


def eruption(p, x, y, at, s=1.0):
    """One vent bursting at clock fraction `at`, as two windows onto the eruption maps (eruptfire.png, eruptash.png): the
    ground lights up at once and fades over a few seconds; the ash wells up over the crater and spreads east with the wind,
    then thins. Returns (fire window, ash window), luminance-mask ellipses in map units."""
    beg = (1 - at) * ERUPT  # the clock starts each window at its burst

    def a_(attr, pts):
        ts, vs = zip(*pts)
        kt = ';'.join(['0'] + ['%.5f' % (t / ERUPT) for t in ts] + ['1'])
        return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" begin="-%.3fs" repeatCount="indefinite"/>' % (
            attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, ERUPT, beg)
    fire = '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="url(#%s-win)" opacity="0">%s</ellipse>' % (
        f(x), f(y), f(44 * s), f(38 * s), p, a_('opacity', [(0, '0'), (.25, '1'), (1.5, '.85'), (5, '0')]))
    ash = '<ellipse cy="%s" fill="url(#%s-win)" cx="%s" rx="%s" ry="%s" opacity="0">%s%s%s%s</ellipse>' % (
        f(y), p, f(x), f(4 * s), f(4 * s),
        a_('opacity', [(.3, '0'), (1.5, '1'), (9, '.95'), (15, '0')]),
        a_('rx', [(.3, f(8 * s)), (2, f(22 * s)), (6, f(42 * s)), (12, f(66 * s))]),
        a_('ry', [(.3, f(8 * s)), (2, f(20 * s)), (6, f(30 * s)), (12, f(38 * s))]),
        a_('cx', [(.3, f(x)), (2, f(x + 6 * s)), (6, f(x + 24 * s)), (12, f(x + 46 * s))]))
    return fire, ash


def planet(p, width=None):
    rnd = random.Random(1601)
    small = width is not None
    d = KIT.base_defs(p, air=('#ff7a40', '#ff7a40', '#7a1408'), haze=('#ff9a60', '#ff8a50', '#ffb080'))
    d.append(KIT.map_image(p, 'surface', 'surface.png', 84, width, 1.25 if small else 1.0))
    d.append(KIT.map_image(p, 'lava', 'lava-small.png' if small else 'lava.png', 78, width, 1.3 if small else 1.0))
    d.append(KIT.map_image(p, 'halo', 'lavahalo.png', 70, small=True))
    d.append(KIT.map_image(p, 'cracks', 'cracks.png', 84, width))
    d.append(KIT.map_image(p, 'smoke', 'smoke.png', 78, width))
    d.append(KIT.map_image(p, 'smokeshade', 'smokeshade.png', 70, small=True))
    d.append(KIT.map_image(p, 'smokeglow', 'smokeglow.png', 70, small=True))
    d.append(KIT.map_image(p, 'ventsmoke', 'ventsmoke.png', 78, width))
    d.append(KIT.map_image(p, 'eruptash', 'eruptash.png', 78, width))
    d.append(KIT.map_image(p, 'eruptfire', 'eruptfire.png', 80, width))
    d.append('<radialGradient id="%s-win"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)
    d.append(surge_mask(p, period=4.3, gap=610, width=90))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".9" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-limb" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<radialGradient id="%s-crimson" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".55" stop-color="#7a1408" stop-opacity=".0"/><stop offset=".9" stop-color="#a02010" stop-opacity=".35"/><stop offset="1" stop-color="#d03818" stop-opacity=".55"/></radialGradient>' % (p, f(C - .2 * R), f(C - .15 * R), f(1.15 * R)))
    d.append('<radialGradient id="%s-sun" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#ffe0c4"/><stop offset="1" stop-color="#f0a274"/></radialGradient>' % (
        p, f(C - .45 * R), f(C - .3 * R), f(1.6 * R)))

    # the vents: four sites on land, each where the ground faces the viewer when its turn on the eruption clock comes
    vents = []
    looks = [(1.0, 1.0, 0), (.75, .8, 0), (1.35, 1.25, .55), (.9, .9, -.2)]  # size, length, how far off center toward the limb
    for i in range(4):
        at = (.08 + i * .245) % 1
        xc = facing_x(at * ERUPT + 1.5, SPIN, .25 - looks[i][2])
        # the volcano nearest that point, among those in the middle band of latitude
        best = min(VOLCANOES, key=lambda v: (min(abs(v[0] - xc), WT - abs(v[0] - xc)) / R) ** 2 + ((v[1] - HT / 2) / R) ** 2 * .6)
        x, y = best
        vents.append((x, y, at, looks[i][0], looks[i][1]))
    fire, ash = [], []
    for (x, y, at, s_, dur_) in vents:
        for x0 in TILE_X:
            a_, b_ = eruption(p, x0 + x, TILE_Y + y, at, s_)
            fire.append(a_)
            ash.append(b_)
    d.append('<mask id="%s-firew" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(fire)))
    d.append('<mask id="%s-ashw" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(ash)))

    o = []
    # the lit world: ground, eruptions' ash, and the smoke blowing over it; then the red dwarf's light
    o.append(KIT.lensed(p, spin(tiles(p, 'surface'), SPIN)
                        + '<g class="lyr-smoke">%s</g>' % spin(tiles(p, 'ventsmoke'), SPIN)
                        + '<g class="lyr-erupt">%s</g>' % spin('<g mask="url(#%s-ashw)">%s</g>' % (p, tiles(p, 'eruptash')), SPIN)
                        + '<g class="lyr-smoke">%s</g>' % spin(tiles(p, 'smoke'), SMOKE_SPIN)))
    o.append('<g class="lyr-sun"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-sun)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))
    o.append(KIT.haze(p))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-crimson)" style="mix-blend-mode:screen"/></g>' % (f(C), f(C), f(R), p))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the lava's own light, day and night: the seas' seams and shores and the fissures, dimmed under thick smoke; its halo at
    # night; surges running along the fissures
    smoke_dim = '<g class="lyr-smoke">%s</g>' % spin(tiles(p, 'smokeshade'), SMOKE_SPIN)
    o.append(KIT.lensed(p, spin(tiles(p, 'lava'), SPIN) + smoke_dim, 'lyr-lava', ' style="mix-blend-mode:screen" opacity=".5" mask="url(#%s-limb)"' % p))
    o.append('<g class="lyr-lava" style="mix-blend-mode:screen" mask="url(#%s-nightm)"><g mask="url(#%s-limb)">%s</g></g>' % (p, p, KIT.lensed(p, spin(tiles(p, 'lava'), SPIN) + smoke_dim)))
    o.append('<g class="lyr-smoke" style="mix-blend-mode:screen" mask="url(#%s-nightm)" opacity=".6">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'smokeglow'), SMOKE_SPIN))))
    o.append('<g class="lyr-lava" style="mix-blend-mode:screen" mask="url(#%s-nightm)">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'halo'), SPIN) + smoke_dim)))
    o.append(KIT.lensed(p, spin('<g mask="url(#%s-surge)">%s</g>' % (p, tiles(p, 'cracks')), SPIN), 'lyr-rivers', ' style="mix-blend-mode:screen"'))
    # the eruptions' fire, above the night (it makes its own light)
    o.append(KIT.lensed(p, spin('<g mask="url(#%s-firew)">%s</g>' % (p, tiles(p, 'eruptfire')), SPIN), 'lyr-erupt', ' style="mix-blend-mode:screen"'))
    o.append(KIT.limb(p, rim='#ff8a5a'))
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('m')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB')
