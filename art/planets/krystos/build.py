"""Krystos as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Krystos):
- the frozen world: "The oceans froze over and the plants died out, turning a planet of once vibrant blues and greens into a
  white winter wasteland" (p6); terrain "Snow Covered Permafrost, Frozen Tundra" (data): pack ice over the old ocean, floes of
  widely varied size with irregular edges, seamed by leads of thin blue-grey ice, snowfields shading into plains of old blue
  ice; the old "beautiful islands" (p1) buried under snow and tundra, snow drifted off them onto the shore ice in tongues.
- the peaks: "Ice Crystal Peaks" (data), "took to the icy peaks, tunneling into the mountains" (p9): ranges of sharp ridgelines
  (two ridge families mixed region by region), snow filling the valleys, dark rock only on steep faces, blue shadow on the far
  sides; facets of the crests glint as they turn under the sun.
- the impact: "a supermassive asteroid ... rammed into the planet" (p5), "The catastrophic impact event instantly shattered the
  once idyllic paradise" (p6): one vast, slightly oval basin wider than any island: a nearly complete ring of ranges, rubble
  and slumped terraces at its foot, a floor of refrozen sea ice (large floes, pressure ridges in concentric arcs, a central
  rebound massif) a little bluer than the pack, rays of grey-violet debris beyond the rim, the pack round it shattered.
- the algae: "An explosion of oxygen-producing algae deep beneath the ice of Krystos' frozen oceans" (p7): a faint turquoise cast
  in the bare ice in some regions.
- the cold light: "blotting out the sun and all warmth that accompanied it" (p6): a pale, cold sun; the smooth ice shines where
  it turns under the sun's mirror point (a soft spot of sheen that the floes and the basin floor pass through).
- the weather: "winter storms" (p7), "an eternal meteoric winter" (p6): thin veils and streamers of snow cloud drawn out by the
  wind, with a few curving fronts, turning faster than the ground and casting faint blue shadows.
- blizzards: "callous blizzards, piercing ice storms" (p12): four times a turn, while the site faces the viewer, a storm of the
  cloud's own grain builds: a dense grey-blue core of billows at three sizes, softly lit, thinning to translucent streaming edges,
  a soft wall on the east, trails streaming west, a shadow on the ice; a window opened onto blizzard.png runs east over it, then it thins. Never a picture swelling.
- the night: "several high-security prison complexes" (p8) and APEX's "warehouses in remote regions of the tundra" (p10), its
  "massive cold storage facility" (p11): a few faint clusters of light on the dark tundra, the prisons warm, APEX's sites cold.

Run from the repo root after textures.py: python art/planets/krystos/build.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
SPIN, CLOUD = 143.3, 117.9  # seconds per turn: the ground (and its sheen and lights), the snow cloud (the wind runs east)
BLIZ = [tuple(float(v) for v in ln.split()) for ln in open(os.path.join(KIT.out, 'blizzards.txt')) if ln.strip()]
SUN = (-.7, -.3, .65)
BLIZ_LEN = 34.0  # seconds one blizzard lasts, from the first thickening to the last of it


def mirror_point():
    """Where on the disc the sun's reflection sits for a viewer straight ahead: the half vector of sun and view."""
    s = [v / math.sqrt(sum(c * c for c in SUN)) for v in SUN]
    h = [s[0], s[1], s[2] + 1]
    n = math.sqrt(sum(c * c for c in h))
    return C + h[0] / n * R, C + h[1] / n * R


def planet(p, width=None):
    small = width is not None
    d = KIT.base_defs(p, air=('#d4f0ff', '#bfe4fa', '#86b8e6'), haze=('#e2f4ff', '#d6eeff', '#eef8ff'))
    d.append(KIT.map_image(p, 'surface', 'surface.png', 84, width, 1.15 if small else 1.0))
    d.append(KIT.map_image(p, 'clouds', 'clouds.png', 80, width))
    d.append(KIT.map_image(p, 'bliz', 'blizzard.png', 80, width))
    d.append(KIT.map_image(p, 'gloss', 'gloss.png', 80, width))
    d.append(KIT.map_image(p, 'lights', 'lights.png', 80, width, 1.4 if small else 1.0))
    d.append('<radialGradient id="%s-bwg"><stop offset="0" stop-color="#fff"/><stop offset=".62" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)  # a firmer edge: the storm advances behind a front
    # the sheen: a soft spot at the sun's mirror point, a wider faint skirt round it
    mx, my = mirror_point()
    d.append('<radialGradient id="%s-spec" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fff"/>'
             '<stop offset=".3" stop-color="#bbb"/><stop offset=".65" stop-color="#333"/><stop offset="1" stop-color="#000"/></radialGradient>' % (p, f(mx), f(my), f(R * .62)))
    d.append('<mask id="%s-specm" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><rect width="600" height="600" fill="#000"/>'
             '<circle cx="%s" cy="%s" r="%s" fill="url(#%s-spec)"/></mask>' % (p, f(mx), f(my), f(R * .62), p))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<mask id="%s-deep" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('deepnight.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    d.append('<radialGradient id="%s-limbdark" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".6" stop-color="#fff"/><stop offset=".92" stop-color="#e2e8f2"/><stop offset="1" stop-color="#cdd6e6"/></radialGradient>' % (p, f(C), f(C), f(R)))

    # the blizzards: four sites, each once a turn of the cloud, timed so the storm is at its height while its site faces the
    # viewer. A soft window opens at the west end of the site, widens over it and runs east with the wind, then thins. Times in
    # seconds from the storm's start.
    win = []
    for (lo, la, rx, ry) in BLIZ:
        sx, sy = lo / (2 * math.pi) * WT, (la / math.pi + .5) * HT
        wx, wy = rx / max(math.cos(la), .3) * R, ry * R  # map units are radians times R; the map stretches east-west off the equator
        t_face = ((1.25 - (sx + .25 * R) / WT) % 1.0) * CLOUD
        start = (t_face - BLIZ_LEN * .45) % CLOUD
        beg = 'begin="-%.3fs"' % (CLOUD - start)

        def anim(attr, pts):
            ts, vs = zip(*pts)
            kt = ';'.join(['0'] + ['%.5f' % (t / CLOUD) for t in ts] + ['1'])
            return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
                attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, CLOUD, beg, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))
        L = BLIZ_LEN
        for x0 in TILE_X:
            cx = x0 + sx
            win.append('<ellipse cy="%s" fill="url(#%s-bwg)" cx="%s" rx="0" ry="0" opacity="0">%s%s%s%s</ellipse>' % (
                f(TILE_Y + sy), p, f(cx - wx * .7),
                anim('opacity', [(.2, '0'), (L * .15, '1'), (L * .62, '1'), (L, '0')]),
                anim('rx', [(.2, f(wx * .25)), (L * .2, f(wx * .6)), (L * .5, f(wx * 1.05)), (L, f(wx * 1.2))]),
                anim('ry', [(.2, f(wy * .4)), (L * .2, f(wy * .8)), (L * .5, f(wy * 1.1)), (L, f(wy * 1.2))]),
                anim('cx', [(.2, f(cx - wx * .7)), (L * .2, f(cx - wx * .45)), (L * .5, f(cx)), (L, f(cx + wx * .6))])))
    d.append('<mask id="%s-bwm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(win)))

    o = []
    # the lit world: the ice and land, then the snow cloud and the blizzards blowing over it
    o.append(KIT.lensed(p, spin(tiles(p, 'surface'), SPIN)
                        + '<g class="lyr-cloud">%s</g>' % spin(tiles(p, 'clouds'), CLOUD)
                        + '<g class="lyr-bliz">%s</g>' % spin('<g mask="url(#%s-bwm)">%s</g>' % (p, tiles(p, 'bliz')), CLOUD)))
    # the sheen of the smooth ice under the sun's mirror point (screen: it only lightens), under the cloud's own cover
    o.append('<g class="lyr-gloss" style="mix-blend-mode:screen" mask="url(#%s-specm)" opacity=".55">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'gloss'), SPIN))))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbdark)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))  # inside the disc
    o.append(KIT.haze(p))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the night's faint lights: prisons and APEX's warehouses, on the ground, faded before the limb
    o.append('<g class="lyr-lights" style="mix-blend-mode:screen" mask="url(#%s-deep)"><g mask="url(#%s-lf)">%s</g></g>' % (p, p, KIT.lensed(p, spin(tiles(p, 'lights'), SPIN))))
    # no limb stroke: the kit's night overlay now fades across the disc's last pixel (a stroke drew a dark ring inside the limb)
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


def event_times():
    """When each blizzard is at its height (seconds), for the check's frames."""
    out = []
    for (lo, la, rx, ry) in BLIZ:
        sx = lo / (2 * math.pi) * WT
        out.append(round(((1.25 - (sx + .25 * R) / WT) % 1.0) * CLOUD, 1))
    return sorted(out)


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('k')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB', 'blizzards at', event_times())
