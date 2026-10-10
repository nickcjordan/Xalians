"""Telypso as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Telypso; data: Psychic, "Dense Flora, Rivers, Fluorescent
Mist", 2.49 x):
- the jungle: "a mind-bendingly strange world covered in dense flora" (p3), "Its fungi shifted hues, pulsing in melodic patterns
  as if breathing in unison to form planetwide mosaics at will" (p3), "A small, kaleidoscopic explosion of color" (p1): dense
  canopy over the whole land, its color changing region by region (teal and indigo jungle, violet and plum fungal forests, a
  few copper and amber ones) and broken into a soft mosaic of colonies; lilac-grey moss on the uplands; long even swells in the
  land, for "Hills would literally roll like waves" (p4).
- the rivers and the sea: "glimmering rivers" and "Telypso's rivers shimmered with quicksilver qualities, their colors swimming
  like oil on water" (p3); "The shorelines of the sea" (p4): a dark quicksilver sea and bright silver rivers with blue, violet,
  rose and gold swimming through them in the eddies of the flow.
- the mists: "Towering forests of mushrooms ascended from humid, smothering mists" (p3) and "beautiful, fluorescent mists"
  (p3): pale mist lying in the valleys and along the rivers, and broad fluorescent veils (aqua, lilac, rose by region) drifting
  the wrong way, west against the ground and the cloud, since "Physics on Telypso operated more like suggestions than
  immutable laws" (p4).
- the cloud: "The clouds shined like a bright membranous nebula comprised of shimmering, golden light" (p3): thin golden sheets
  with filaments, wound by slow eddies, blowing east faster than the ground.
- the sun and the sky: "glittered like multicolored glass under an ultraviolet sun" (p3): a faintly violet daylight; the night
  side keeps a faint indigo from the sky at the galaxy's heart, "at the very center of the galaxy of Xalia, surrounded by
  blackholes, supernovas, and constantly new and rarified cosmic spectacles" (p1).
- the night: "Its bioluminescent jungles ... glittered like multicolored glass" (p3) and the fungi "pulsing ... as if breathing
  in unison" (p3): a faint, many-colored glow in the canopy, each colony its own color, breathing slowly all together.
- the waves (the signature event): "Reverberating through its mushroom forests comes great waves of spiritual sorrow and
  suffering" (p8), "The whole of Telypso was like a single living thing" (p6): three times a turn, while a site faces the
  viewer, a broad wave runs outward through the forest from it, the colonies' colors turning as it passes and the valley mist
  lit, then the forest settles. The material is the forest with its hues rotated (wave.png), revealed by ring-shaped windows.
- the energy geysers: "Energy geysers burst into the sky, showering the world with sparkling colors" (p3): now and then a vent
  facing the viewer throws up a column of bright, many-colored vapor that spreads east on the wind and thins (geyser.png,
  revealed by a growing window).

Run from the repo root after textures.py: python art/planets/telypso/build.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, facing_x, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
SPIN, CLOUD, MIST = 139.1, 103.3, 181.7  # seconds per turn: the ground, the golden cloud (east), the fluorescent mist (west)
BREATH = 9.7  # the jungle's glow breathing in unison
GEY = SPIN  # the geysers' clock is the ground's turn, so each vent fires once a turn while it faces the viewer
SITES = [ln.split() for ln in open(os.path.join(KIT.out, 'sites.txt')) if ln.strip()]


def xy(lo, la):
    return float(lo) / (2 * math.pi) * WT, (float(la) / math.pi + .5) * HT, float(la)


WAVES = [xy(a, b) for k, a, b in SITES if k == 'wave']
GEYSERS = [xy(a, b) for k, a, b in SITES if k == 'geyser']


def spin_west(body, dur):
    """Slide something drawn in map units west one map width a turn (the kit's spin goes east). The range is shifted a tenth
    of a map so the two copies cover the disc at both ends of the turn."""
    return '<g>%s<animateTransform attributeName="transform" type="translate" values="%s 0;%s 0" dur="%ss" repeatCount="indefinite"/></g>' % (
        body, f(WT * .9), f(-WT * .1), f(dur))


def drift_west(body):
    """For a layer inside the ground's spin: cancel the ground's turn and slide west one map width every MIST seconds, so the
    layer's material drifts against the rotation while a mask in the ground's coordinates (where it may lie) turns with the
    ground. The two translations add; the ground-cancelling one wraps on the same frame as the ground's own, so they cancel."""
    return ('<g>%s<animateTransform attributeName="transform" type="translate" values="0 0;%s 0" dur="%ss" repeatCount="indefinite" additive="sum"/>'
            '<animateTransform attributeName="transform" type="translate" values="%s 0;%s 0" dur="%ss" repeatCount="indefinite" additive="sum"/></g>') % (
        body, f(-WT), f(SPIN), f(WT * .9), f(-WT * .1), f(MIST))


def clock(per, start):
    """An animate builder on a clock of `per` seconds whose own time 0 is `start` seconds into the document."""
    beg = 'begin="-%.3fs"' % ((per - start) % per)

    def anim(attr, pts):
        ts, vs = zip(*pts)
        kt = ';'.join(['0'] + ['%.5f' % (t / per) for t in ts] + ['1'])
        return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
            attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, per, beg, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))
    return anim


def planet(p, width=None):
    small = width is not None

    def sm(n):  # the softened 512-wide copy for a map-size planet
        return n + ('-small.png' if small else '.png')
    d = KIT.base_defs(p, air=('#c8b0ff', '#d2bcff', '#8a72d8'), haze=('#d8c8ff', '#d0c0ff', '#ecdcff'))
    d.append(KIT.map_image(p, 'surface', 'surface.png', 84, width, 1.15 if small else 1.0))
    d.append(KIT.map_image(p, 'wave', sm('wave'), 70, width or 1024))
    d.append(KIT.map_image(p, 'mist', sm('mist'), 76, small=True))
    d.append(KIT.map_image(p, 'cloud', sm('cloud'), 80, width))
    d.append(KIT.map_image(p, 'glow', sm('glow'), 74, width or 1024, 1.3 if small else 1.0))
    d.append(KIT.map_image(p, 'geyser', sm('geyser'), 78, width))
    d.append(KIT.map_image(p, 'seaglint', sm('seaglint'), 76, width or 1024))
    d.append(KIT.map_mask(p, 'bed', 'mistbed.png', small=True))  # where the fluorescent mist lies: valleys, coasts, the sea
    # a ring: dark in the middle, bright in a broad band, dark outside; as the ellipse grows the band runs outward
    d.append('<radialGradient id="%s-ring"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".3" stop-color="#fff" stop-opacity="0"/><stop offset=".72" stop-color="#fff"/>'
             '<stop offset=".8" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>' % p)
    d.append('<radialGradient id="%s-win"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>' % p)

    # the waves: each site once a turn, starting a little before it faces the viewer, so the wave runs while it is in view.
    # Two rings, the second smaller and later, like the after-swell of the first. Radii in map units: across the map a radius
    # is stretched by 1 / cos(latitude), so each ring is a circle on the sphere
    rings = []
    for (sx, sy, la) in WAVES:
        t_face = ((1.25 - (sx + .25 * R) / WT) % 1.0) * SPIN
        a = clock(SPIN, (t_face - 9) % SPIN)
        st = 1 / max(.35, math.cos(la))
        for x0 in TILE_X:
            cx = x0 + sx
            for (t0, t1, r0, r1, op) in ((0, 20, .3 * R, 1.05 * R, '1'), (6, 24, .3 * R, .8 * R, '.7')):
                rings.append('<ellipse cx="%s" cy="%s" rx="0" ry="0" fill="url(#%s-ring)" opacity="0">%s%s%s</ellipse>' % (
                    f(cx), f(TILE_Y + sy), p,
                    a('opacity', [(t0, '0'), (t0 + 5, op), (t1 - 8, op), (t1, '0')]),
                    a('rx', [(t0, f(r0 * st)), (t1, f(r1 * st))]),
                    a('ry', [(t0, f(r0)), (t1, f(r1))])))
    d.append('<mask id="%s-wm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(rings)))

    # the geysers: four vents fire in turn on their clock, each the one nearest the point facing the viewer at that moment
    used, win = set(), []
    for i in range(4):
        at = (.07 + i * .25) % 1
        xc = facing_x(at * GEY + 5, SPIN, .25)
        best = min((g for g in range(len(GEYSERS)) if g not in used),
                   key=lambda g: (min(abs(GEYSERS[g][0] - xc), WT - abs(GEYSERS[g][0] - xc)) / R) ** 2 + ((GEYSERS[g][1] - HT / 2) / R) ** 2 * .8)
        used.add(best)
        gx, gy, la = GEYSERS[best]
        st = 1 / max(.35, math.cos(la))
        a = clock(GEY, at * GEY)
        for x0 in TILE_X:
            cx = x0 + gx
            win.append('<ellipse cx="%s" cy="%s" rx="0" ry="0" fill="url(#%s-win)" opacity="0">%s%s%s%s</ellipse>' % (
                f(cx), f(TILE_Y + gy), p,
                a('opacity', [(0, '0'), (1.2, '1'), (8, '.9'), (16, '0')]),
                a('rx', [(0, f(8 * st)), (1.5, f(24 * st)), (6, f(62 * st)), (14, f(110 * st))]),
                a('ry', [(0, f(8)), (1.5, f(18)), (6, f(26)), (14, f(34))]),
                a('cx', [(0, f(cx)), (1.5, f(cx + 10 * st)), (6, f(cx + 40 * st)), (14, f(cx + 78 * st))])))
    d.append('<mask id="%s-gm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(win)))

    d.append('<radialGradient id="%s-uv" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fcf9ff"/><stop offset="1" stop-color="#d4c8ee"/></radialGradient>' % (
        p, f(C - .45 * R), f(C - .3 * R), f(1.6 * R)))
    gx_, gy_ = C - .40 * R, C - .155 * R  # the sun's reflection: half way between the sun's direction and the viewer's
    d.append('<radialGradient id="%s-glg" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#bbb"/><stop offset=".35" stop-color="#777"/><stop offset=".7" stop-color="#1c1c1c"/><stop offset="1" stop-color="#000"/></radialGradient>' % (p, f(gx_), f(gy_), f(.95 * R)))
    d.append('<mask id="%s-glm" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-glg)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<radialGradient id="%s-limbdark" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".55" stop-color="#fff"/><stop offset=".9" stop-color="#d4cce4"/><stop offset="1" stop-color="#a49ac4"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<mask id="%s-deep" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('deepnight.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))

    o = []
    # the lit world: ground (the waves pass through its forests), the fluorescent mist drifting west, the golden cloud blowing east
    o.append(KIT.lensed(p, spin(tiles(p, 'surface'), SPIN)
                        + '<g class="lyr-cloud">%s</g>' % spin(tiles(p, 'cloud'), CLOUD)))
    o.append('<g class="lyr-sun"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-uv)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbdark)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))  # to the disc clip: at R-1.5 a bright line showed between them
    o.append(KIT.haze(p))
    # the quicksilver sea catching the sun, round the sun's reflection on the disc
    o.append('<g class="lyr-sun" style="mix-blend-mode:screen" mask="url(#%s-glm)">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'seaglint'), SPIN))))
    # the waves: light running through the forest's own grain
    # light in the air and the forest, drawn as light (screen): the fluorescent mist drifting west, and the waves running
    # through the forest's own grain
    o.append(KIT.lensed(p, '<g class="lyr-mist">%s</g>' % spin('<g mask="url(#%s-bed)">%s</g>' % (p, drift_west(tiles(p, 'mist'))), SPIN)
                        + '<g class="lyr-wave">%s</g>' % spin('<g mask="url(#%s-wm)">%s</g>' % (p, tiles(p, 'wave')), SPIN), '', ' style="mix-blend-mode:screen"'))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the jungle's own light by night, breathing all together; faded before the limb
    breath = '<animate attributeName="opacity" values=".45;1;.45" keyTimes="0;.5;1" dur="%ss" repeatCount="indefinite" calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/>' % BREATH
    o.append('<g class="lyr-glow" style="mix-blend-mode:screen" mask="url(#%s-deep)"><g mask="url(#%s-lf)"><g opacity=".45">%s%s</g></g></g>' % (
        p, p, breath, KIT.lensed(p, spin(tiles(p, 'glow'), SPIN))))
    # the geysers' vapor makes its own light: above the night
    o.append(KIT.lensed(p, spin('<g mask="url(#%s-gm)">%s</g>' % (p, tiles(p, 'geyser')), SPIN), 'lyr-geyser', ' style="mix-blend-mode:screen" mask="url(#%s-lf)"' % p))
    # the limb: no stroke and no bright rim (a misty world); the air glow outside the disc gives the edge
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


def event_times():
    """When each wave and geyser bursts, in seconds of the document clock (for the check's --times)."""
    w = [(((1.25 - (sx + .25 * R) / WT) % 1.0) * SPIN - 9) % SPIN for sx, _, _ in WAVES]
    g = [((.07 + i * .25) % 1) * GEY for i in range(4)]
    return sorted(w), g


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('t')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB', 'events (waves, geysers):', event_times())
