"""Stonera as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Stonera):
- the stone: "A dark, desolate and rocky planet with an incredibly thin atmosphere" (p1): warm grey-brown rock as one lit
  height field, dark low plains and paler highlands, under a thin grey air with only a faint rim.
- craters and canyons: "These torrential impacts have left the planet covered in deep fissures, rocky craters, and rugged,
  inhospitable mountains that have been cleaved into various spires and canyons" (p2), and its terrain "Deep Canyons, Rocky
  Craters, Gray Skies": craters at every scale with bowls, rims, ejecta and cast shadows, a few great gorge systems with side
  canyons, fine fissures, ridged mountains split into spires; the young craters keep pale rays.
- minerals: "its regular shelling by extraterrestrial objects left the world carpeted in valuable minerals and rare earth
  metals" (p3): faint rust and ochre stains in the rock.
- lakes: "about 1% of Stonera's surface still held small bodies of water, mostly in the form of toxic, murky lakes dyed brown
  or grey by heavy mineral sediment" (p6): level murky water in the floors of a few craters.
- the Chasm: "it had blown a hole deep enough into Stonera's surface that it exposed the long-theorized subsurface ocean now
  known as the Chasm" (p9); "Where the earth was ripped away, a gaping hole now descends into a deep ocean of liquified metal"
  and "A planetary strip-mine now dominates the Chasm, spiraling deep into the hollow earth" (p10): a torn, elongated wound
  carved into the same height field: walls broken into slumped terraces at uneven heights, rubble fans spilling inward, a
  broken lip, rust-stained spoil round it, ejecta streaks and fractures radiating across the crust; the liquid metal fills the
  low rubble floor to a level with an irregular shore and islands, dark, glinting as it turns through the sun's reflection.
- the rubble overhead: "nearly a quarter of Stonera's surface has been blasted into space, frozen in orbit like a great gusher
  of earth that hovers around the planet, shielding the Chasm from the meteor bombardment" (p10): a thin veil of fine debris
  over the basin, its shadow on the ground; no craters inside it.
- grey skies: the terrain "Gray Skies" and "dying the sky a dusty grey" (p2): high grey decks of dust-cloud in their own flow
  (89.3 s a turn) veiling the ground in places, a thin pale-grey haze over the sunlit disc thickening to the limb, a grey air
  glow outside it.
- dust: "enormous swathes of dirt into the air, dying the sky a dusty grey" (p2): pale dust swathes blowing faster than the
  ground.
- the bombardment: "As Stonera completes its orbit each year, the world crosses through the Jorian Belt, subjecting itself to a
  planetwide bombardment of asteroids and meteors" (p2): now and then a strike, each where the ground faces the viewer: a
  brief flash that lights the surrounding rock (slopes facing the strike brightest, impactflash.png), a dull heat left in
  blotches that cools through orange, and ground-colored dust thrown out in radial streaks that spreads and
  settles, both windows opened onto maps drawn in the planet's own material (impactfire.png, impactdust.png).

Run from the repo root after textures.py: python art/planets/stonera/build.py
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, DISCRETE, Kit, f, facing_x, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
SPIN, DUST, CLOUD = 143.7, 103.1, 89.3  # seconds per turn: the ground (and the rubble frozen over the Chasm), the low dust, the high grey decks
IMPACT = 2 * SPIN  # the bombardment's clock: six strikes, each at a different site, every two turns
SITES = [(float(a) / (2 * math.pi) * WT, (float(b) / math.pi + .5) * HT) for a, b in (ln.split() for ln in open(os.path.join(KIT.out, 'impacts.txt')) if ln.strip())]
SUN = np.array([-.78, -.30, .55])  # as textures.py
SUN /= np.linalg.norm(SUN)
HV = SUN + [0, 0, 1]
HV /= np.linalg.norm(HV)
GLINT = (C + R * HV[0], C + R * HV[1])  # where the sun's reflection sits on the disc


def strikes():
    """Six (site x, site y, burst time) on the bombardment clock: each slot takes the free site nearest the point facing the
    viewer, then its burst is moved so the site faces the viewer a few seconds after it."""
    out, used = [], set()
    leads = [.25, .05, .45, .2, -.1, .35]  # how far toward the sun from the center: not every strike dead center
    for k in range(6):
        t0 = IMPACT * (k + .15) / 6
        xc = facing_x(t0, SPIN, leads[k])
        j = min((i for i in range(len(SITES)) if i not in used), key=lambda i: (min(abs(SITES[i][0] - xc) % WT, WT - abs(SITES[i][0] - xc) % WT) / R) ** 2 + ((SITES[i][1] - HT / 2) / R) ** 2 * .5)
        used.add(j)
        x, y = SITES[j]
        tf = SPIN * ((1.25 - (x + leads[k] * R) / WT) % 1.0)  # when this site faces the viewer, within a turn
        cands = [tf + m * SPIN for m in range(-1, 3)]
        tf = min(cands, key=lambda t: abs(t - t0))
        out.append((x, y, (tf - 3.0) % IMPACT))
    return out


STRIKES = strikes()


def impact(p, x, y, start):
    """One strike at time `start` on the bombardment clock, as two windows onto the impact maps: the heat on the ground flashes
    at once and cools over a few seconds; the dust is thrown out from the crater and spreads, then settles. Luminance-mask
    ellipses in map units (rx stretched for the map's latitude)."""
    lat = (y / HT - .5) * math.pi
    sx = 1 / max(math.cos(lat), .35)

    def a_(attr, pts):
        ts, vs = zip(*pts)
        kt = ';'.join(['0'] + ['%.5f' % (t / IMPACT) for t in ts] + ['1'])
        return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" begin="-%.3fs" repeatCount="indefinite"/>' % (
            attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, f(IMPACT), IMPACT - start)
    fire, dust, flash = [], [], []
    for x0 in TILE_X:
        X = x0 + x
        Y = TILE_Y + y
        fire.append('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="url(#%s-win)" opacity="0">%s</ellipse>' % (
            f(X), f(Y), f(46 * sx), f(46), p, a_('opacity', [(0, '0'), (.4, '.7'), (1.5, '.65'), (4, '.35'), (10, '0')])))
        flash.append('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="url(#%s-win)" opacity="0">%s</ellipse>' % (
            f(X), f(Y), f(64 * sx), f(64), p, a_('opacity', [(0, '0'), (.08, '1'), (.8, '.6'), (2, '.2'), (3.2, '0')])))
        dust.append('<ellipse cx="%s" cy="%s" rx="0" ry="0" fill="url(#%s-win)" opacity="0">%s%s%s%s</ellipse>' % (
            f(X), f(Y), p,
            a_('opacity', [(.1, '0'), (1.0, '1'), (10, '1'), (20, '0')]),
            a_('cx', [(.1, f(X)), (5, f(X + 6)), (20, f(X + 18))]),
            a_('rx', [(.1, f(6 * sx)), (1.5, f(30 * sx)), (5, f(60 * sx)), (14, f(88 * sx)), (24, f(98 * sx))]),
            a_('ry', [(.1, f(6)), (1.5, f(30)), (5, f(60)), (14, f(88)), (24, f(98))])))
    return ''.join(fire), ''.join(dust), ''.join(flash)


def planet(p, width=None):
    rnd = random.Random(1607)
    small = width is not None
    d = KIT.base_defs(p, air=('#d0cabf', '#c2bbb0', '#8a857c'), haze=('#c8c0b4', '#bab2a6', '#d0c8bc'))
    d.append(KIT.map_image(p, 'surface', 'surface.png', 84, width, 1.2 if small else 1.0))
    d.append(KIT.map_image(p, 'debris', 'debris.png', 78, width))
    d.append(KIT.map_image(p, 'debsh', 'debrisshadow.png', 70, small=True))
    d.append(KIT.map_image(p, 'dust', 'dust.png', 76, width))
    d.append(KIT.map_image(p, 'metal', 'metalglint.png', 80, width))
    d.append(KIT.map_image(p, 'ifire', 'impactfire.png', 80, width))
    d.append(KIT.map_image(p, 'idust', 'impactdust.png', 78, width))
    d.append(KIT.map_image(p, 'iflash', 'impactflash.png', 78, width))
    d.append(KIT.map_image(p, 'clouds', 'clouds.png', 78, width))
    # grey skies: a thin pale-grey haze over the whole sunlit disc, thickening toward the limb
    d.append('<radialGradient id="%s-greysky" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#c8c2b8" stop-opacity=".07"/>'
             '<stop offset=".6" stop-color="#c8c2b8" stop-opacity=".12"/><stop offset=".86" stop-color="#cdc7bd" stop-opacity=".26"/><stop offset="1" stop-color="#d6d0c6" stop-opacity=".5"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<radialGradient id="%s-win"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)
    d.append('<radialGradient id="%s-sun" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fffaf2"/><stop offset="1" stop-color="#cfc6ba"/></radialGradient>' % (
        p, f(C - .45 * R), f(C - .3 * R), f(1.6 * R)))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    # the sun's reflection on the liquid metal: a soft spot on the disc where a mirror would show it
    d.append('<radialGradient id="%s-glintg" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fff"/><stop offset=".25" stop-color="#fff" stop-opacity=".55"/><stop offset=".6" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>' % (
        p, f(GLINT[0]), f(GLINT[1]), f(R * .5)))
    # a mirror shows more of the sky toward the limb (glancing view), and the sun at its reflection point
    d.append('<radialGradient id="%s-fresnel" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fff" stop-opacity=".05"/><stop offset=".6" stop-color="#fff" stop-opacity=".14"/><stop offset="1" stop-color="#fff" stop-opacity=".45"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-glint" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-fresnel)"/><circle cx="%s" cy="%s" r="%s" fill="url(#%s-glintg)"/></mask>' % (p, f(C), f(C), f(R), p, f(C), f(C), f(R), p))

    # the strikes
    fire, dust, flash = [], [], []
    for (x, y, t) in STRIKES:
        a_, b_, c_ = impact(p, x, y, t)
        fire.append(a_)
        dust.append(b_)
        flash.append(c_)
    d.append('<mask id="%s-flashw" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(flash)))
    d.append('<mask id="%s-firew" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(fire)))
    d.append('<mask id="%s-dustw" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(dust)))

    o = []
    # the lit world: the ground with the Chasm, the rubble frozen over it and its shadow, the strikes' dust, and the dust in the air
    o.append(KIT.lensed(p, spin(tiles(p, 'surface')
                                + '<g class="lyr-debris">%s%s</g>' % (tiles(p, 'debsh'), tiles(p, 'debris'))
                                + '<g class="lyr-impact" mask="url(#%s-dustw)">%s</g>' % (p, tiles(p, 'idust')), SPIN)
                        + '<g class="lyr-dust">%s</g>' % spin(tiles(p, 'dust'), DUST)
                        + '<g class="lyr-clouds">%s</g>' % spin(tiles(p, 'clouds'), CLOUD)))
    o.append('<g class="lyr-sun"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-sun)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))
    # the liquid metal's mirror: the grey sky reflected, brighter toward the limb, the sun's highlight at its reflection point,
    # stronger along the long ripple sheens (all in metalglint.png, the sky's grey)
    o.append('<g class="lyr-glint" mask="url(#%s-glint)">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'metal'), SPIN))))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-greysky)" mask="url(#%s-airm)" clip-path="url(#%s-disc)"/></g>' % (f(C), f(C), f(R), p, p, p))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the strikes' heat, above the night (it makes its own light)
    # and the flash that lights the ground round it, both in one lensed group (same spin, same blend)
    o.append('<g class="lyr-impact" style="mix-blend-mode:screen" mask="url(#%s-lf)">%s</g>' % (p, KIT.lensed(p, spin('<g mask="url(#%s-flashw)">%s</g><g mask="url(#%s-firew)">%s</g>' % (p, tiles(p, 'iflash'), p, tiles(p, 'ifire')), SPIN))))
    o.append(KIT.limb(p, rim='#cfc8bc'))
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('st')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB')
    print('strikes (burst s on the %.1f s clock):' % IMPACT, ', '.join('%.1f' % t for _, _, t in sorted(STRIKES, key=lambda s: s[2])))
    print('chasm faces the viewer at about %.1f s' % (SPIN * ((1.25 - (float(open(os.path.join(KIT.out, 'chasm.txt')).read().split()[0]) / (2 * math.pi) * WT + .25 * R) / WT) % 1.0)))
