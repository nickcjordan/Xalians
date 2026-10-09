"""Saiphus as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Saiphus):
- the giant: "A hydrogen-helium gas giant" (p1): no ground, only cloud bands, pale zones and rose belts with sheared, curling
  edges, turning as a whole.
- the storms: "the planet is regularly afflicted with violent and relentless storms" (p3) and "the immense superstorms stirring
  beneath" (p5): storm ovals set between the bands, one great dark superstorm, lightning flickering in them ("surges of freak
  lightning", p5).
- the haze: "Sulfuric acid clouds sweep haphazardly across the sky" (p3): thin yellowish streaks blowing faster than the bands.
- the life band: "a thin life band in its upper atmosphere ... islands of floating landmass appear to hover across the sky.
  Separated by a sea of clouds and dense fog ... from little more than flying boulders to landmasses that are hundreds of miles
  across" (p2): a band of heaped white cloud, and on it archipelagos of green land with rock hanging beneath and their shadows
  cast on the cloud a little away from them, under drifting fog, turning slower than the haze.
- dawn: "sunrises that light the entire world and all its clouds beautiful shades of orange and pink" (p2): a warm tint on the
  day side of the terminator.
- the night: "floating colonies of bright, colorful airborne algae and bioluminescent zooplankton" and "glimmering cities
  suspended in an infinite sky" (p2): glowing filaments in teal, sky blue, violet and pink drawn out along the flow, two sets of
  colonies brightening in turn, and pinpoints of warm light on the larger islands.
- Benthane squalls: "plumes of concentrated Benthane gas from the deeper layers ... would jettison themselves high into the sky
  as a result of enormous shifts in atmospheric pressure caused by the immense superstorms stirring beneath them" (p5): four
  storms each throw one up once a turn, while facing the viewer: a heaped dome with its shadow, sheared downwind into a fan.

Run from the repo root after textures.py: python art/planets/saiphus/build.py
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
BANDS, LIFE, HAZE = 131.3, 147.9, 97.7  # seconds per turn: the cloud bands, the life band's islands and fog, the sulfur haze
BLOOM = 17.3  # the algae colonies brightening and dimming in turn
STORMS = [tuple(float(v) for v in ln.split()) for ln in open(os.path.join(KIT.out, 'storms.txt')) if ln.strip()]
STORM_XY = [(lo / (2 * math.pi) * WT, (la / math.pi + .5) * HT, r / math.pi * HT) for lo, la, r in STORMS]


def planet(p, width=None):
    rnd = random.Random(1630)
    small = width is not None
    d = KIT.base_defs(p, air=('#ffd8c4', '#ffc8b0', '#c890b8'), haze=('#ffe4d0', '#ffd8c0', '#ffe8d8'))
    d.append(KIT.map_image(p, 'bands', 'bands.png', 84, width, 1.15 if small else 1.0))
    d.append(KIT.map_image(p, 'sulfur', 'haze.png', 80, width))  # not 'haze': the kit's limb gradient has that id
    d.append(KIT.map_image(p, 'islands', 'islands.png', 86, width))
    d.append(KIT.map_image(p, 'islandshade', 'islandshade.png', 70, width))
    d.append(KIT.map_image(p, 'fog', 'fog.png', 78, width))
    d.append(KIT.map_image(p, 'bio', 'bio.png', 80, width, 1.4 if small else 1.0))
    d.append(KIT.map_image(p, 'bio2', 'bio2.png', 80, width, 1.4 if small else 1.0))
    d.append(KIT.map_mask(p, 'sm', 'stormmask.png', small=True))
    d.append('<radialGradient id="%s-limbdark" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".55" stop-color="#fff"/><stop offset=".9" stop-color="#d8c8d0"/><stop offset="1" stop-color="#a890a8"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<radialGradient id="%s-core"><stop offset="0" stop-color="#ffffff"/><stop offset=".35" stop-color="#e8f0ff" stop-opacity=".85"/><stop offset="1" stop-color="#b8c8ff" stop-opacity="0"/></radialGradient>' % p)
    d.append('<radialGradient id="%s-flash"><stop offset="0" stop-color="#d8e0ff" stop-opacity=".5"/><stop offset=".4" stop-color="#b0beff" stop-opacity=".22"/><stop offset="1" stop-color="#8090ff" stop-opacity="0"/></radialGradient>' % p)

    # lightning in the storms: bursts of two flashes, some showing a channel, on out-of-step clocks
    fl = []
    for (sx, sy, sr) in STORM_XY:
        for i in range(int(3 + sr * .25)):
            a_, r_ = rnd.uniform(0, 2 * math.pi), sr * .9 * math.sqrt(rnd.random())
            x, y = sx + math.cos(a_) * r_ * 1.6, sy + math.sin(a_) * r_
            per = rnd.uniform(1.4, 5.0)
            at = rnd.uniform(0, 1 - .25 / per)
            beg = rnd.uniform(0, per)
            kt = '0;%.4f;%.4f;%.4f;%.4f;1' % (at, at + .07 / per, at + .13 / per, at + .23 / per)
            burst = '<animate attributeName="opacity" values="0;1;0;1;0;0" keyTimes="%s" dur="%ss" begin="-%ss" repeatCount="indefinite"%s/>' % (kt, '%.3f' % per, '%.3f' % beg, DISCRETE)
            r = rnd.uniform(13, 24)  # smaller: a large soft flash on the night side read as a ghostly orb
            for x0 in TILE_X:
                fl.append('<g transform="translate(%s %s)" opacity="0">%s<ellipse rx="%s" ry="%s" transform="rotate(%s)" fill="url(#%s-flash)"/></g>' % (
                    f(x0 + x), f(TILE_Y + y), burst, f(r), f(r * .8), f(rnd.uniform(0, 180)), p))
    # Benthane squalls: four storms each throw one up once a turn, timed so it happens while that storm faces the viewer. A flash in
    # the storm, then a heaped dome punches up through the clouds, lit on its sun side with its shadow beside it, and the high winds
    # shear it downwind into a long fan that thins away. Times in seconds from the burst.
    sq = []
    plume, tail = KIT.uri('plume.png', 'webp', 82), KIT.uri('fan.png', 'webp', 78)
    for i in (0, 1, 2, 3):
        sx, sy, sr = STORM_XY[i]
        t_face = ((1.25 - (sx + .25 * R) / WT) % 1.0) * BANDS
        start = (t_face - 5) % BANDS  # a few seconds early, so it builds as the storm comes round to face the viewer
        beg = 'begin="-%.3fs"' % (BANDS - start)

        def anim(attr, pts):
            ts, vs = zip(*pts)
            kt = ';'.join(['0'] + ['%.5f' % (t / BANDS) for t in ts] + ['1'])
            sc = attr == 'scale'
            return '<animate%s attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite"%s/>' % (
                'Transform' if sc else '', 'transform' if sc else attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, BANDS, beg,
                ' type="scale"' if sc else '')
        D, L, TH = max(sr * 2.6, 48), max(sr * 8, 160), max(sr * 3.4, 66)
        for x0 in TILE_X:
            sq.append('<g transform="translate(%s %s)">' % (f(x0 + sx), f(TILE_Y + sy)))
            sq.append('<ellipse rx="%s" ry="%s" fill="url(#%s-flash)" opacity="0">%s</ellipse>' % (
                f(sr * 1.1), f(sr * .9), p, anim('opacity', [(0, '0'), (.12, '1'), (.3, '.1'), (.45, '.9'), (.9, '0')])))
            # the tail: drawn out downwind from the head over many seconds, then thinning away
            sq.append('<g opacity="0">%s<g>%s<image href="%s" x="0" y="%s" width="%s" height="%s" preserveAspectRatio="none"/></g></g>' % (
                anim('opacity', [(1.5, '0'), (3.5, '1'), (12, '.95'), (19, '0')]),
                anim('scale', [(1.5, '.04 .4'), (5, '.3 .7'), (10, '.7 .9'), (16, '.95 1'), (22, '1.05 1.05')]),
                tail, f(-TH / 2), f(L), f(TH)))
            # the head: boils up out of the storm in a second or two, spreads, then thins as the wind takes it
            sq.append('<g opacity="0">%s<g>%s<image href="%s" x="%s" y="%s" width="%s" height="%s"/></g></g>' % (
                anim('opacity', [(.3, '0'), (.8, '1'), (10, '1'), (17, '0')]),
                anim('scale', [(.3, '.06 .05'), (1.4, '.55 .5'), (3, '.85 .75'), (9, '1.1 .82'), (17, '1.3 .6')]),
                plume, f(-D / 2), f(-D / 2), f(D), f(D)))
            # the launch: a hot core where the plume breaks through, over the head
            sq.append('<ellipse rx="%s" ry="%s" fill="url(#%s-core)" opacity="0">%s</ellipse>' % (
                f(D * .3), f(D * .26), p, anim('opacity', [(.15, '0'), (.4, '1'), (1.0, '.7'), (2.4, '0')])))
            sq.append('</g>')

    o = []
    o.append(KIT.air_rim(p))
    # the lit world: bands, the sulfur haze (kept off the life band), the squalls; then the life band's islands with their shadows
    # and fog, in their own lens so they can fade out before the limb, where the lens would draw them out into slivers
    o.append(KIT.lensed(p, spin(tiles(p, 'bands'), BANDS)
                        + '<g class="lyr-haze">%s</g>' % spin(tiles(p, 'sulfur'), HAZE)
                        + '<g class="lyr-squall">%s</g>' % spin(''.join(sq), BANDS)))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    o.append('<g mask="url(#%s-lf)">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'islandshade') + tiles(p, 'islands') + tiles(p, 'fog'), LIFE), 'lyr-islands')))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbdark)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R), p))
    o.append(KIT.haze(p))
    o.append('<g class="lyr-sun"><image href="%s" x="%s" y="%s" width="%s" height="%s" clip-path="url(#%s-disc)" style="mix-blend-mode:multiply"/></g>' % (
        KIT.uri('dawnmul.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R), p))  # the blend on the image itself, in a group with no clip, so it is not isolated
    o.append(KIT.night(p))
    # the night's own light: the algae and plankton glowing in the life band
    d.append('<mask id="%s-deep" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('deepnight.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    # two sets of colonies, each brightening as the other dims
    fade = '<animate attributeName="opacity" values="%s" dur="%ss" repeatCount="indefinite" calcMode="spline" keyTimes="0;.5;1" keySplines=".45 0 .55 1;.45 0 .55 1"/>'
    bloom = '<g opacity="1">%s%s</g><g opacity=".5">%s%s</g>' % (fade % ('1;.5;1', BLOOM), tiles(p, 'bio'), fade % ('.5;1;.5', BLOOM), tiles(p, 'bio2'))
    o.append('<g class="lyr-bio" style="mix-blend-mode:screen" mask="url(#%s-deep)"><g mask="url(#%s-lf)">%s</g></g>' % (p, p, KIT.lensed(p, spin(bloom, LIFE))))  # faded before the limb, like the islands
    # lightning above the night (it makes its own light), masked to the storms
    o.append(KIT.lensed(p, spin('<g mask="url(#%s-sm)">%s</g>' % (p, ''.join(fl)), BANDS), 'lyr-lightning', ' style="mix-blend-mode:screen"'))
    # the limb: only a dark night-side stroke; a crisp bright hairline read as a sticker's edge on a world this hazy, and the
    # air glow outside the disc already gives the edge
    o.append('<circle cx="%s" cy="%s" r="%s" fill="none" stroke="#05060d" stroke-width="3.6" mask="url(#%s-nightm)"/>' % (f(C), f(C), f(R - .3), p))  # wider than the kit's: it must cover the lit fringe the night image leaves
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('s')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB')
