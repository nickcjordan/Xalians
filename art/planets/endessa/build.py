"""Endessa as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Endessa):
- the desert: "the glass surface of Endessa broke down into particulates, turning the planet into an unforgiving desert expanse
  comprised of vast seas of endless rolling dunes" (p11), and the world's terrain, "Rolling Sand Dunes": sand seas of long linear
  dunes laid along the winds, star dunes where the winds meet, bare tan floor between them, pale gold on the old shallows and
  apricot to rust on the lower plains. A giant ("8.23 x Earth"), so the dunes are a grain in the sand seas, not shapes.
- the old sea floor: "once entirely covered in ocean" (p1), cities "built in shallow waters" (p5) and industry in "the trenches
  of Endessa's deepest oceans" (p6): the floor's own relief under the sand, high plateaus where the shallows were, wide basins,
  the ridges of the deep floor in dark rock, a few long trenches.
- the dry sea bed: "Endessa's oceans had been vaporized" (p8): the basins pale and fine, salt crusts in the deepest, faint
  strandlines on their slopes where the sea stood as it went.
- the glass: "the entire surface of the planetary sea floor had been turned to glass" (p8): where the wind has scoured the sand
  off, in the trenches and in patches on the deep floor, the fused floor still shows, dark and cracked into plates, with a dull
  sheen where the sun's reflection crosses it.
- the twin suns: "the planet's twin suns" (p2), which "now blazed through a cloudless sky" (p11): a white-gold primary and an
  orange companion a little further round, so a band past the terminator lies in amber dusk before the night; a thin, clear air.
- the dust: "Dust Storms" (the world's terrain): dust lifted off the sand seas, streaky and billowing, blowing faster than the
  ground turns.
- dust fronts: the signature event, from "Dust Storms" and "the shifting sands of Endessa" (p18): at four sites in turn, while each
  faces the viewer, a wall of dust rolls forward over the sand, its shadow thrown ahead of it, revealed by a window opening onto
  a map of the dust's own material (front.png), then thins away.
- the well camps by night: "rogue fortune-seekers continued to drill haphazard wells" (p11) and Xalians "continued to drill,
  pumping Nightcap out barrel after barrel" (p17): a few faint scattered sparks on the old deep floors, in the deep night only.
Deepwater Black and the ruins (p7, p18) are left undrawn: the history keeps them a mystery, and so does the planet.

Run from the repo root after textures.py: python art/planets/endessa/build.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
SPIN, DUST = 151.3, 109.7  # seconds per turn: the ground, and the dust blowing over it (the fronts ride with the dust)
FRONTS = [tuple(float(v) for v in ln.split()) for ln in open(os.path.join(KIT.out, 'fronts.txt')) if ln.strip()]


def front_window(p, x, y, L, cosla, x0):
    """The window onto one dust front: it opens behind the wall and runs forward to its leading edge, so the wall advances over the
    sand, holds, then thins away. Its clock starts at the burst, timed so the site faces the viewer midway."""
    t_face = ((1.25 - (x + .25 * R) / WT) % 1.0) * DUST
    start = (t_face - 11) % DUST
    beg = 'begin="-%.3fs"' % (DUST - start)
    u = R / cosla  # map units per radian east-west at this latitude

    def anim(attr, pts):
        ts, vs = zip(*pts)
        kt = ';'.join(['0'] + ['%.5f' % (t / DUST) for t in ts] + ['1'])
        return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
            attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, DUST, beg, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))
    cx = x0 + x
    return '<ellipse cy="%s" fill="url(#%s-fwg)" cx="%s" rx="0" ry="0" opacity="0">%s%s%s%s</ellipse>' % (
        f(TILE_Y + y), p, f(cx),
        anim('opacity', [(0, '0'), (2.5, '1'), (21, '1'), (30, '0')]),
        anim('rx', [(0, f(.1 * u)), (4, f(.22 * u)), (10, f(.38 * u)), (16, f(.5 * u)), (30, f(.56 * u))]),
        anim('ry', [(0, f(L * R * .6)), (4, f(L * R * .9)), (10, f(L * R * 1.15)), (16, f(L * R * 1.3)), (30, f(L * R * 1.35))]),
        anim('cx', [(0, f(cx - .38 * u)), (4, f(cx - .3 * u)), (10, f(cx - .2 * u)), (16, f(cx - .1 * u)), (30, f(cx - .06 * u))]))


def planet(p, width=None):
    small = width is not None
    d = KIT.base_defs(p, air=('#ffd2a0', '#ffc890', '#d08850'), haze=('#ffe2c0', '#ffd8b0', '#ffe8d0'))
    d.append(KIT.map_image(p, 'ground', 'surface.png', 84, width, 1.12 if small else 1.0))
    d.append(KIT.map_image(p, 'dust', 'dust.png', 80, width))
    d.append(KIT.map_image(p, 'front', 'front.png', 80, width))
    d.append(KIT.map_image(p, 'sheen', 'sheen.png', 80, width))
    d.append(KIT.map_image(p, 'camps', 'lights.png', 80, width, 1.4 if small else 1.0))
    d.append('<radialGradient id="%s-fwg"><stop offset="0" stop-color="#fff"/><stop offset=".55" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)
    wins = []
    for lo, la, L in FRONTS:
        x, y = lo / (2 * math.pi) * WT, (la / math.pi + .5) * HT
        for x0 in TILE_X:
            wins.append(front_window(p, x, y, L, math.cos(la), x0))
    d.append('<mask id="%s-fwm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(wins)))
    # the sheen's lobe round the primary's reflection, in screen space
    d.append('<mask id="%s-spec" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('speclobe.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<radialGradient id="%s-sunlight" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fffaf0"/><stop offset="1" stop-color="#f4dcc0"/></radialGradient>' % (
        p, f(C - .45 * R), f(C - .3 * R), f(1.6 * R)))

    o = []
    # the lit world: the ground, the dust blowing over it, and the fronts riding with the dust
    o.append(KIT.lensed(p, spin(tiles(p, 'ground'), SPIN)
                        + '<g class="lyr-dust">%s</g>' % spin(tiles(p, 'dust'), DUST)
                        + '<g class="lyr-front">%s</g>' % spin('<g mask="url(#%s-fwm)">%s</g>' % (p, tiles(p, 'front')), DUST)))
    # the glass's sheen where the sun's reflection crosses it (blend on the element, outside any clip)
    o.append('<g class="lyr-glass" mask="url(#%s-spec)" style="mix-blend-mode:screen" opacity=".55">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'sheen'), SPIN))))
    o.append('<g class="lyr-sun"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-sunlight)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))
    o.append(KIT.haze(p))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the well camps' light, in the deep night only, faded before the limb
    o.append('<g class="lyr-camps" style="mix-blend-mode:screen" mask="url(#%s-nightm)"><g mask="url(#%s-lf)">%s</g></g>' % (p, p, KIT.lensed(p, spin(tiles(p, 'camps'), SPIN))))
    o.append(KIT.limb(p, rim='#ffd8a8'))
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('e')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB')
