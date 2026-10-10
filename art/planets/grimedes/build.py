"""Grimedes as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Grimedes) and its data ("Flat Land, Thick Stalky
Undergrowth, Ominous Haze"):
- the light: "revolving around a dying brown dwarf star that has cooled so significantly it emits almost no visible light other
  than the shortest bands of infrared radiation, which seasonally dyes Grimedes' sky a deep, bloody red" (p1), and "surrounded in
  a cloak of perpetual night" (p1): a dim red day with a wide soft terminator, a night of dull red dusk in which the haze and the
  ground are just visible, a deeper red glow along the terminator; the red deepens and eases with the season.
- the ground: "What was once nothing but cold, flat rock came to be covered in a layer of thick, stalky undergrowth" (p5);
  "Each and every leaf was colored pitch black" (p5): a flat plain of dense, very dark clumps of growth whose tops catch the red
  light, cold grey rock showing between them in patches, mist lying in the shallow hollows.
- the haze: the terrain's "Ominous Haze" (data): two layers of violet-grey veils drawn into streaks and filaments by the wind
  and wound by slow eddies, drifting faster than the ground and turned dull rose by the red light; the world's main visible
  material.
- the battlefield: "Grimedes would come to be the site of the final battle of the End Wars" (p9), "The casualties of the
  Battle of Grimedes were so high" (p9): one region of the plain still scarred: a few big scorched craters with paler rock thrown
  out round them in rays, gouges radiating from them, smaller pits, the growth burnt back, mist in the scars.
- the anomalies: "there were more than several reports of time falling inexplicably out of sync on the planet's surface" (p6),
  Xalians "bending space and time to create self-contained black holes" (p7): now and then the haze is dragged round into a
  lopsided vortex, thinned at its middle, turns and lets go; a window opened onto the same haze drawn at smoothly twisted
  coordinates (eddy.png), timed so each happens while its site faces the viewer.
- not drawn: the spaceport, observatories and watchers' posts (p3, p4, p10). Lights small enough to be true to them read as beads
  on a planet this size, and the world reads without them.

Run from the repo root after textures.py: python art/planets/grimedes/build.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
SPIN, MIST, VEIL = 149.3, 103.7, 89.9  # seconds per turn: the ground, the lower haze, the thin upper veil
SEASON = 71.3  # the red deepening and easing
VORT = [tuple(float(v) for v in ln.split()) for ln in open(os.path.join(KIT.out, 'vortices.txt')) if ln.strip()]
VORT_XY = [(lo / (2 * math.pi) * WT, (la / math.pi + .5) * HT, r / math.pi * HT) for lo, la, r in VORT]
EVENT = 26.0  # seconds a vortex lasts, from the first stir to the last of the unwinding
PER = 2 * MIST  # each site winds up every other haze turn; two of the four do in each turn


def planet(p, width=None):
    small = width is not None
    d = KIT.base_defs(p, air=('#b83040', '#c43848', '#5a1828'), haze=('#a02838', '#b03040', '#c04050'))
    d.append(KIT.map_image(p, 'ground', 'surface-small.png' if small else 'surface.png', 84, width, 1.2 if small else 1.0))
    d.append(KIT.map_image(p, 'mist', 'mist.png', 82, width, 1.3 if small else 1.0))
    d.append(KIT.map_image(p, 'veil', 'veil.png', 80, width))
    d.append(KIT.map_image(p, 'eddy', 'eddy.png', 82, width))
    d.append('<radialGradient id="%s-hole"><stop offset="0" stop-color="#000"/><stop offset=".45" stop-color="#000"/><stop offset="1" stop-color="#fff"/></radialGradient>' % p)
    d.append('<radialGradient id="%s-win"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)

    # the anomalies: each vortex once every other haze turn, starting a few seconds before its site faces the viewer (a little toward the
    # sun, where the light shows it). A soft window grows over the site and the haze inside it turns as it winds up, then the
    # window fades and the plain haze is back. Times in seconds from the stir.
    vt = []
    holes = []
    for i, (sx, sy, sr) in enumerate(VORT_XY):
        t_face = ((1.25 - (sx + .3 * R) / WT) % 1.0) * MIST
        start = (t_face + (i % 2) * MIST - 9) % PER
        beg = 'begin="-%.3fs"' % (PER - start)

        def anim(attr, pts, tag='animate', extra=''):
            ts, vs = zip(*pts)
            kt = ';'.join(['0'] + ['%.5f' % (t / PER) for t in ts] + ['1'])
            return '<%s attributeName="%s"%s values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
                tag, attr, extra, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, PER, beg, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))
        for j, x0 in enumerate(TILE_X):
            # each copy of the map gets its own window and turns about its own site: turning both copies under one mask brought
            # the other copy, swung round a point a map away, back into the window as a ghost of the same vortex
            cx, cy = x0 + sx, TILE_Y + sy
            win = '<ellipse cx="%s" cy="%s" fill="url(#%s-win)" rx="0" ry="0" opacity="0">%s%s%s</ellipse>' % (
                f(cx), f(cy), p,
                anim('opacity', [(0, '0'), (4, '1'), (17, '1'), (EVENT, '0')]),
                anim('rx', [(0, f(sr * .8)), (6, f(sr * 2.0)), (EVENT, f(sr * 2.3))]),
                anim('ry', [(0, f(sr * .7)), (6, f(sr * 1.8)), (EVENT, f(sr * 2.1))]))
            d.append('<mask id="%s-vw%d-%d" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, i, j, win))
            holes.append(win.replace('url(#%s-win)' % p, 'url(#%s-hole)' % p))  # the same window, closing the plain haze where the dragged haze stands in for it
            # the haze inside the window turns about the eye as it winds (an eighth of a turn), so it is seen to wind, not to appear
            vt.append('<g mask="url(#%s-vw%d-%d)"><g><use href="#%s-eddy" x="%s" y="%s"/>%s</g></g>' % (
                p, i, j, p, f(x0), f(TILE_Y),
                anim('transform', [(0, '20 %s %s' % (f(cx), f(cy))), (EVENT, '-25 %s %s' % (f(cx), f(cy)))], 'animateTransform', ' type="rotate"')))

    d.append('<mask id="%s-holes" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000"><rect x="-4000" y="-1000" width="8000" height="3000" fill="#fff"/>%s</mask>' % (p, ''.join(holes)))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<radialGradient id="%s-glimb" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".85" stop-color="#160c10" stop-opacity="0"/><stop offset=".96" stop-color="#160c10" stop-opacity=".75"/><stop offset="1" stop-color="#160c10" stop-opacity=".8"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<radialGradient id="%s-hlg" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".85" stop-color="#fff"/><stop offset=".95" stop-color="#4a4a4a"/><stop offset="1" stop-color="#3a3a3a"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-hazelimb" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-hlg)"/></mask>' % (p, f(C), f(C), f(R + 2), p))

    o = []
    # the world: the black plain; then, in a group of its own, the lower haze drifting over it (closed where a vortex stands in for
    # it), the vortices and the thin upper veil at its own speed. The haze is faded toward the limb in screen space, where the lens
    # draws its fine strands out into bright slivers
    o.append(KIT.lensed(p, spin(tiles(p, 'ground'), SPIN)))
    # the ground's texture faded toward the limb, where the lens draws it out into parallel streaks: a flat wash of its own mean colour
    o.append('<circle cx="%s" cy="%s" r="%s" fill="url(#%s-glimb)" clip-path="url(#%s-disc)"/>' % (f(C), f(C), f(R), p, p))
    o.append('<g mask="url(#%s-hazelimb)">%s</g>' % (p, KIT.lensed(p, '<g class="lyr-mist">%s</g>' % spin('<g mask="url(#%s-holes)">%s</g>' % (p, tiles(p, 'mist')), MIST)
                                                                  + '<g class="lyr-vortex">%s</g>' % spin(''.join(vt), MIST)
                                                                  + '<g class="lyr-veil">%s</g>' % spin(tiles(p, 'veil'), VEIL))))
    # the red light reaches a little past the disc and is clipped to the air's outer edge, not the disc's: clipped at the disc, its
    # antialiased edge multiplied the bright air rim and drew a dotted dark seam round the lit limb
    d.append('<clipPath id="%s-wide"><circle cx="%s" cy="%s" r="%s"/></clipPath>' % (p, f(C), f(C), f(R * 1.1)))
    box = 'x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none" clip-path="url(#%s-disc)" style="mix-blend-mode:multiply"' % (f(C - 1.12 * R), f(C - 1.12 * R), f(2.24 * R), f(2.24 * R), p)  # clip and blend on the image itself, so the blend is not isolated
    # the dwarf's red light, and the season's deeper red fading in and out over it (blends on the images themselves)
    season = ('<animate attributeName="opacity" values=".35;.9;.9;.35;.35" keyTimes="0;.3;.5;.8;1" dur="%ss" begin="-%ss" repeatCount="indefinite"'
              ' calcMode="spline" keySplines=".4 0 .6 1;.4 0 .6 1;.4 0 .6 1;.4 0 .6 1"/>' % (SEASON, f(SEASON * .2)))
    o.append('<g class="lyr-sun"><image href="%s" %s/><image class="lyr-season" href="%s" %s opacity=".35">%s</image></g>' % (
        KIT.uri('redlight.png', 'png'), box, KIT.uri('season.png', 'png'), box, season))
    o.append(KIT.haze(p))  # the kit clips it to the disc now
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the dusk: a deeper red glow along the terminator, where the dwarf's last light scatters through the haze
    o.append('<g class="lyr-sun"><image href="%s" x="%s" y="%s" width="%s" height="%s" clip-path="url(#%s-disc)" style="mix-blend-mode:screen"/></g>' % (KIT.uri('dusk.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R), p))  # clipped: over the map's lit background it drew a bright ring
    # the limb: the kit's night overlay reaches a hair past the disc, so no stroke is drawn; the red air outside the disc gives the lit edge
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('g')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB')
