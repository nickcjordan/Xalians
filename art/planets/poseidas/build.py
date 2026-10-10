"""Poseidas as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Poseidas; data: Type Water, Terrain "Mostly Ocean, Scarce
Sandy Islands"):
- the drowned world: "climate change long ago caused the planet's sea level to rise, submerging most of its land and leaving
  only a small dotting of secluded islands" (p1), "drowning the planet in a global ocean that slowly covered nearly all of its
  landmass" (p9): a deep navy ocean; the old "temperate continents" (p1) lie under it as paler blue shelves, their ranges as
  shallows, and only their highest knolls still stand as small sandy islands with pale lagoons round them.
- the jewel: "the world shined like a serene blue-white jewel to all who approached it from space" (p2) and "Its deep oceans"
  (p2): blue water and white cloud are the whole palette; the sun glints softly off the sea on the sun side.
- the planktonic soup: "a vast planktonic soup that stretched hundreds of kilometers across" drifting "across the seas" (p4):
  the water's blue-green tint in patches and filaments drawn out by the currents and eddies.
- the storms: "intense storms and hurricanes, with frequent season changes spurring ravaging cyclones, ferocious squalls" (p9)
  and "a vicious storm season in Poseidas's distant polar regions" (p4): white cloud with hurricanes wound round small eyes,
  lows crowding the storm tracks toward the poles, the subtropics clearer; the cloud casts its shadow on the sea and blows
  faster than the sea turns.
- the blooms: "When the current from Poseidas's poles met with the planktonic soup of its more temperate and tropical oceans,
  it led to a supermassive toxic algae bloom" (p4); "an algae bloom so large it could be seen from space" (p11); "occasional
  smaller blooms did occur from time to time" (p5): at four mid-latitude meetings of the waters, once a turn each while it faces
  the viewer, the soup thickens into a milky blue-green bloom that spreads through the eddies (a growing window onto bloom.png,
  the soup's own material), then dies back.
- the night: "its underwater cities now serve as centers of commerce and science" (p12), built "deeper and deeper beneath the
  ocean" (p11): faint blue-green light rising through the water over the drowned shelves, dimmed where cloud passes over.

Run from the repo root after textures.py: python art/planets/poseidas/build.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
SEA, CLOUDS = 127.9, 93.7  # seconds per turn: the ocean (with its islands, soup, blooms and cities), the cloud over it
BLOOMS = [tuple(float(v) for v in ln.split()) for ln in open(os.path.join(KIT.out, 'blooms.txt')) if ln.strip()]
BLOOM_XY = [(lo / (2 * math.pi) * WT, (la / math.pi + .5) * HT, la) for lo, la in BLOOMS]


def t_face(x):
    """When a point of the sea at map x faces the viewer (a little toward the sun)."""
    return ((1.25 - (x + .25 * R) / WT) % 1.0) * SEA


BLOOM_T = [t_face(x) for x, _, _ in BLOOM_XY]


def planet(p, width=None):
    small = width is not None
    d = KIT.base_defs(p, air=('#8ab8ff', '#9cc4ff', '#5c86e8'), haze=('#a8c8ff', '#b4d0ff', '#cfe0ff'))
    d.append(KIT.map_image(p, 'sea', 'sea.png', 84, width, 1.12 if small else 1.0))
    d.append(KIT.map_image(p, 'bloom', 'bloom.png', 80, width, 1.25 if small else 1.0))
    d.append(KIT.map_image(p, 'clouds', 'clouds.png', 82, width, 1.1 if small else 1.0))
    d.append(KIT.map_image(p, 'cshadow', 'cloudshadow.png', 72, small=True))
    d.append(KIT.map_image(p, 'cities', 'cities.png', 76, width=1024 if not small else None, small=small))
    d.append(KIT.map_image(p, 'gsea', 'glintsea.png', 70, small=True))
    d.append(KIT.map_image(p, 'bdark', 'bloomdark.png', 70, small=True))
    d.append('<radialGradient id="%s-bw"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)

    # the blooms: each opens once a turn, on the sea's own clock, while its meeting of the waters faces the viewer. The bloom is a
    # map of the soup's own material (bloom.png); a soft window grows over it from where the polar water wells up, spreading east
    # with the current, holds, then the bloom dies back into the soup. Times in seconds from the window's start.
    win = []
    for (sx, sy, la), tf in zip(BLOOM_XY, BLOOM_T):
        start = (tf - 22) % SEA  # just after it comes round from the limb, so it spreads while facing the viewer
        beg = 'begin="-%.3fs"' % (SEA - start)
        sc = 1 / math.cos(la)  # the map stretches east-west toward the poles

        def anim(attr, pts):
            ts, vs = zip(*pts)
            kt = ';'.join(['0'] + ['%.5f' % (t / SEA) for t in ts] + ['1'])
            return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
                attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, SEA, beg, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))
        for x0 in TILE_X:
            cx = x0 + sx
            win.append('<ellipse cy="%s" fill="url(#%s-bw)" cx="%s" rx="0" ry="0" opacity="0">%s%s%s%s</ellipse>' % (
                f(TILE_Y + sy), p, f(cx),
                anim('opacity', [(.5, '0'), (6, '1'), (40, '1'), (60, '0')]),
                anim('rx', [(.5, f(14 * sc)), (8, f(44 * sc)), (20, f(98 * sc)), (34, f(150 * sc)), (60, f(170 * sc))]),
                anim('ry', [(.5, f(10)), (8, f(22)), (20, f(42)), (34, f(60)), (60, f(66))]),
                anim('cx', [(.5, f(cx - 40 * sc)), (8, f(cx - 30 * sc)), (20, f(cx - 10 * sc)), (34, f(cx + 6 * sc)), (60, f(cx + 14 * sc))])))
    d.append('<mask id="%s-bm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(win)))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<mask id="%s-deep" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('deepnight.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))

    d.append('<mask id="%s-ln" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('limbnight.png', 'png'), f(C - R - 8), f(C - R - 8), f(2 * R + 16), f(2 * R + 16)))
    o = []
    # the sea, with its soup drawn in and the blooms opening on it
    o.append(KIT.lensed(p, spin(tiles(p, 'sea') + '<g class="lyr-bloom" mask="url(#%s-bm)">%s</g>' % (p, tiles(p, 'bloom')), SEA)))
    # the sun's glint on the water, under the cloud (the blend on the image itself, so it is not isolated)
    # only where there is open water: a mask bent onto the sphere with the sea, roughened by slicks along the currents, dimmed
    # over reefs and over an open bloom, nothing on the islands
    d.append('<mask id="%s-gm" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600">%s</mask>' % (
        p, KIT.lensed(p, spin(tiles(p, 'gsea') + '<g mask="url(#%s-bm)">%s</g>' % (p, tiles(p, 'bdark')), SEA))))
    o.append('<g class="lyr-glint"><image href="%s" x="%s" y="%s" width="%s" height="%s" mask="url(#%s-gm)" style="mix-blend-mode:screen"/></g>' % (
        KIT.uri('glint.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R), p))
    # the cloud and its shadow on the sea, blowing faster than the sea turns
    o.append(KIT.lensed(p, spin(tiles(p, 'cshadow') + tiles(p, 'clouds'), CLOUDS), 'lyr-clouds'))
    # the kit's haze, but as a smooth ramp with no step at the edge (its last stops drew a bright line just inside the limb),
    # clipped to the disc and masked to the sun side
    d.append('<radialGradient id="%s-hz" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".72" stop-color="#b4d0ff" stop-opacity="0"/><stop offset="1" stop-color="#b4d0ff" stop-opacity=".3"/></radialGradient>' % (p, f(C), f(C), f(R)))
    o.append('<g class="lyr-air" mask="url(#%s-airm)"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-hz)" clip-path="url(#%s-disc)"/></g>' % (p, f(C), f(C), f(R), p, p))
    # the kit's night image, clipped to the disc so its aliased alpha edge never steps along the limb
    o.append('<g class="lyr-sun" clip-path="url(#%s-disc)"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></g>' % (
        p, KIT.uri('night.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    # the underwater cities' light, deep night only, dimmed under passing cloud, faded before the limb
    o.append('<g class="lyr-cities" style="mix-blend-mode:screen" mask="url(#%s-deep)"><g mask="url(#%s-lf)">%s</g></g>' % (
        p, p, KIT.lensed(p, spin(tiles(p, 'cities'), SEA) + spin(tiles(p, 'cshadow') + tiles(p, 'cshadow'), CLOUDS))))
    # the limb: only a dark night-side stroke; the kit's crisp bright hairline read as a cut-out edge, and the air glow outside
    # the disc already gives the edge
    o.append('<circle cx="%s" cy="%s" r="%s" fill="none" stroke="#05060d" stroke-width="3.6" mask="url(#%s-ln)"/>' % (f(C), f(C), f(R - .3), p))
    o.append(KIT.air_rim(p))  # last: under the disc's layers their antialiased edges left a dark gap before the glow
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('po')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB')
    print('bloom faces at', ', '.join('%.1f' % t for t in BLOOM_T), 's (sea turn %.1f s)' % SEA)
