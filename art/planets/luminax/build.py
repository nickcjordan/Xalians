"""Luminax as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Luminax):
- tidal lock and the twin suns: "a binary solar system ... its twin suns" and "Luminax is a tidally locked planet, meaning only
  one face of the world ever faces its suns. As a result, half of the world is rendered in eternal daylight, the other in
  perpetual night" (p1): the ground does not turn; a fixed day face and night face. Two suns light it, a white-gold one and a
  blue-white one a little apart, so dusk falls in two colored steps and the glassy ground catches two glints.
- the day face: "a dry, sweltering landscape" (p1), "patchy grasslands and short, scattered vegetation" (p2): ochre and tan
  plains bleached under the glare, sage and straw grass in patches, dry salt flats in the basins.
- the oases: "Oases of uniquely translucent and alabaster white flora ... pearly and glassy hues" (p6) with "prismatic canopies
  of gem-shaped plant-life ... refracting so much of the light spectrum back into the atmosphere that Luminax's entire sky was
  lit up in a perpetual rainbow" (p6): pearly patches whose pastel prismatic colors come and go as a slow window drifts over
  them, and a faintly iridescent rim of air.
- the solar farms: "massive solar farms so large they could be seen as great shining silver grids from space" (p8): silver
  ground laid out in fields on the world's grid, catching the suns.
- the winds and the dark side's storms: "the laws of thermodynamics forces hot air to rapidly surge from one end of the world to
  the other" and "freakish weather patterns on the 'dark side'", "eons of torrential storms" (p1): thin hot streaks blowing off
  the day face, a storm deck carried on the same wind that thickens as it crosses into the dusk, lightning in the night.
- the night face: "eroded the dark side of Luminax into a featureless, smooth surface dotted with lifeless oceans" (p1): a
  smooth grey plain scoured along the wind, still dark seas, barely seen.
- the blast zones and the misfires: "ION-9 has begun to haphazardly shift the panels of the Solar Cannon, resulting in
  misfirings toward Luminax's surface to devastating effect. Entire land masses have been decimated" (p12), "the sun-scorched
  blast zones left behind by ION-9" (p13): seared ground with fused dark hearts; now and then concentrated sunlight gathers on
  one and drags across it, the ground burning white-gold along the track and cooling to amber. Not a machine: only its light.

Not drawn: the Stellaris Superstructure itself (it encloses one of the suns, far off; p9 to p11), martial law (p14), and the
rebels on the dark side (p15 says only "rumors"), so the night carries no lights but lightning.

Run from the repo root after textures.py: python art/planets/luminax/build.py
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, DISCRETE, Kit, f, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
STREAK, DECK, GLINT, RIM = 61.7, 89.3, 147.1, 263.9  # seconds per turn: the hot streaks, the storm deck, the drifting window on the canopies, the rim's colors
SHIFT = -WT / 4  # the fixed ground sits a quarter turn over, so the map's wrap lies on the far side
X1 = TILE_X[1]
TRACKS = [tuple(float(v) for v in ln.split()) for ln in open(os.path.join(KIT.out, 'tracks.txt')) if ln.strip()]
# the misfires: each blast zone is struck on its own clock; (period, start) in seconds, odd so they never line up
ION = [(43.7, 3.0), (57.1, 17.0), (68.3, 31.0)]


def mx(lon):
    return X1 + lon / (2 * math.pi) * WT


def my(lat):
    return TILE_Y + (lat / math.pi + .5) * HT


def fixed(p, sym):
    """A map that does not turn: one copy, shifted so the disc's center shows the map's middle."""
    return '<use href="#%s-%s" x="%s" y="%s"/>' % (p, sym, f(X1), f(TILE_Y))


def anim(attr, pts, per, start, spline=True):
    """An attribute on an event's own clock: `pts` are (seconds from the event's start, value)."""
    ts, vs = zip(*pts)
    kt = ';'.join(['0'] + ['%.5f' % (t / per) for t in ts] + ['1'])
    sp = ' calcMode="spline" keySplines="%s"' % ';'.join(['.4 0 .6 1'] * (len(ts) + 1)) if spline else ''
    return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" begin="-%.3fs" repeatCount="indefinite"%s/>' % (
        attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, per, per - start, sp)


def misfire(p, track, per, start):
    """One misfire: light gathers on the blast zone, flares and drags along the track; a short glare follows it and the ground
    behind it cools amber. Luminance-mask ellipses (in the shifted map's units) open windows onto ion.png (the ground lit up)
    and ember.png (the ground glowing as it cools). Returns (spot, glare, ember) windows."""
    lo0, la0, lo1, la1, r = track
    la = (la0 + la1) / 2
    k = 1 / math.cos(la)
    x0, y0, x1, y1 = mx(lo0), my(la0), mx(lo1), my(la1)
    rr = r * R
    spot = '<ellipse fill="url(#%s-win)" cx="%s" cy="%s" rx="0" ry="0" opacity="0">%s%s%s%s%s</ellipse>' % (
        p, f(x0), f(y0),
        anim('opacity', [(0, '0'), (1.2, '.35'), (1.8, '1'), (4.8, '1'), (6.2, '0')], per, start),
        anim('rx', [(0, f(rr * .3 * k)), (1.2, f(rr * .5 * k)), (1.9, f(rr * 1.2 * k)), (4.8, f(rr * 1.0 * k)), (6.2, f(rr * 1.1 * k))], per, start),
        anim('ry', [(0, f(rr * .3)), (1.2, f(rr * .5)), (1.9, f(rr * 1.2)), (4.8, f(rr * 1.0)), (6.2, f(rr * 1.1))], per, start),
        anim('cx', [(1.8, f(x0)), (4.8, f(x1))], per, start),
        anim('cy', [(1.8, f(y0)), (4.8, f(y1))], per, start))
    glare, ember = [], []
    n = 6
    for i in range(n):
        u = i / (n - 1)
        t = 1.8 + u * 3.0
        e = '<ellipse fill="url(#%s-win)" cx="%s" cy="%s" rx="%s" ry="%s" opacity="0">%%s</ellipse>' % (
            p, f(x0 + (x1 - x0) * u), f(y0 + (y1 - y0) * u), f(rr * 1.1 * k), f(rr * 1.1))
        glare.append(e % anim('opacity', [(t - .2, '0'), (t + .2, '.7'), (t + 1.7, '0')], per, start))
        ember.append(e % anim('opacity', [(t, '0'), (t + 1.2, '1'), (t + 3.5, '.85'), (t + 12, '0')], per, start))
    return spot, ''.join(glare), ''.join(ember)


def planet(p, width=None):
    rnd = random.Random(1640)
    small = width is not None
    d = KIT.base_defs(p, air=('#fff0d8', '#ffe8c8', '#c8d4ff'), haze=('#fff4e0', '#ffecd0', '#fff6e8'))
    d.append(KIT.map_image(p, 'ground', 'ground.png', 86, width, 1.12 if small else 1.0))
    d.append(KIT.map_image(p, 'prism', 'prism.png', 80, width, small=small))
    d.append(KIT.map_image(p, 'streaks', 'streaks.png', 78, width))
    d.append(KIT.map_image(p, 'deck', 'deck.png', 80, width))
    d.append(KIT.map_image(p, 'ion', 'ion.png', 84, width, small=small))
    d.append(KIT.map_image(p, 'ember', 'ember.png', 84, width, small=small))
    gm = KIT.uri('glintmask.png', 'webp', 75, 512, True)
    e = WT * 2 / 512
    d.append('<mask id="%s-gm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (
        p, spin(''.join('<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (gm, f(x - e), f(TILE_Y), f(WT + 2 * e), f(HT)) for x in TILE_X), GLINT)))
    for mid, img in (('dw', 'deckwin.png'), ('deep', 'deepnight.png')):
        d.append('<mask id="%s-%s" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
            p, mid, KIT.uri(img, 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    d.append('<radialGradient id="%s-win"><stop offset="0" stop-color="#fff"/><stop offset=".4" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>' % p)
    d.append('<radialGradient id="%s-flash"><stop offset="0" stop-color="#d0dcff" stop-opacity=".34"/><stop offset=".55" stop-color="#a8b8f0" stop-opacity=".16"/><stop offset="1" stop-color="#8090e0" stop-opacity="0"/></radialGradient>' % p)
    d.append('<radialGradient id="%s-limbdark" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".6" stop-color="#fff"/><stop offset=".92" stop-color="#e8e0d8"/><stop offset="1" stop-color="#c0b4b0"/></radialGradient>' % (p, f(C), f(C), f(R)))

    # lightning in the storm deck: bursts of flashes on out-of-step clocks, riding with the deck; masked to its thick cloud and
    # to the deep night
    # lightning in the storm deck: a flash lights the cloud from inside for a moment, so the flashes sit at fixed places over the
    # dusk and the night (in the fixed ground's map units) while the deck's own mask turns past them: a flash shows only where
    # thick storm cloud is passing
    fl = []
    sa_, sb_ = (-.72, -.28, .64), (-.60, -.44, .66)
    while len(fl) < 22:
        xn, yn = rnd.uniform(-.2, .9), rnd.uniform(-.85, .85)
        if xn * xn + yn * yn > .68:
            continue
        zn = math.sqrt(1 - xn * xn - yn * yn)
        lam = sum((a + b) / 2 * c for a, b, c in zip(sa_, sb_, (xn, yn, zn)))
        if lam > -.04:
            continue
        la = math.asin(yn)
        lo = math.pi + math.asin(xn / math.cos(la))
        per = rnd.uniform(2.3, 5.9)
        at = rnd.uniform(0, 1 - .3 / per)
        kt = '0;%.4f;%.4f;%.4f;%.4f;1' % (at, at + .07 / per, at + .13 / per, at + .23 / per)
        burst = '<animate attributeName="opacity" values="0;1;0;1;0;0" keyTimes="%s" dur="%.3fs" begin="-%.3fs" repeatCount="indefinite"%s/>' % (kt, per, rnd.uniform(0, per), DISCRETE)
        rad = rnd.uniform(16, 26)
        fl.append('<g transform="translate(%s %s)" opacity="0">%s<ellipse rx="%s" ry="%s" fill="url(#%s-flash)"/></g>' % (f(mx(lo)), f(my(la)), burst, f(rad * 1.3 / math.cos(la)), f(rad), p))
    dmi = KIT.uri('deckmask.png', 'webp', 75, 512, True)
    d.append('<mask id="%s-dm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000"><g transform="translate(%s 0)">%s</g></mask>' % (
        p, f(-SHIFT), spin(''.join('<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (dmi, f(x - e), f(TILE_Y), f(WT + 2 * e), f(HT)) for x in TILE_X), DECK)))

    # the misfires' windows
    wins = ([], [], [])
    for track, (per, start) in zip(TRACKS, ION):
        for lst, w in zip(wins, misfire(p, track, per, start)):
            lst.append(w)
    big = 'userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000'
    for mid, lst in zip(('spot', 'glare', 'cool'), wins):
        d.append('<mask id="%s-%s" maskUnits="%s">%s</mask>' % (p, mid, big, ''.join(lst)))

    o = []
    # the sky's rainbow at the rim, on the sun side, turning very slowly
    o.append('<g class="lyr-air" mask="url(#%s-airm)"><image href="%s" x="%s" y="%s" width="%s" height="%s" opacity=".5"><animateTransform attributeName="transform" type="rotate" values="0 %s %s;360 %s %s" dur="%ss" repeatCount="indefinite"/></image></g>' % (
        p, KIT.uri('rim.png', 'webp', 80), f(C - 1.1 * R), f(C - 1.1 * R), f(2.2 * R), f(2.2 * R), f(C), f(C), f(C), f(C), RIM))
    # the ground, fixed under the suns, with the canopies' colors playing over the oases
    o.append(KIT.lensed(p, '<g transform="translate(%s 0)">%s<g class="lyr-prism" mask="url(#%s-gm)">%s</g></g>' % (f(SHIFT), fixed(p, 'ground'), p, fixed(p, 'prism'))))
    # the wind: hot streaks off the day face, and the storm deck that builds as it crosses into the dusk
    o.append(KIT.lensed(p, spin(tiles(p, 'streaks'), STREAK), 'lyr-wind'))
    o.append('<g class="lyr-storm" mask="url(#%s-dw)">%s</g>' % (p, KIT.lensed(p, spin(tiles(p, 'deck'), DECK))))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbdark)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))  # inside the disc: at R it darkened the air glow into a line
    o.append(KIT.haze(p))
    # the twin suns: dusk in two colored steps (the blend on the image itself, so it is not isolated)
    o.append('<g class="lyr-sun"><image href="%s" x="%s" y="%s" width="%s" height="%s" clip-path="url(#%s-disc)" style="mix-blend-mode:multiply"/></g>' % (
        KIT.uri('twin.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R), p))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # lightning, above the night (it makes its own light)
    o.append('<g class="lyr-lightning" mask="url(#%s-deep)">%s</g>' % (p, KIT.lensed(p, '<g transform="translate(%s 0)"><g mask="url(#%s-dm)">%s</g></g>' % (f(SHIFT), p, ''.join(fl)), '', ' style="mix-blend-mode:screen"')))
    # the misfires: light on the ground, above everything; the ground cooling amber, the glare dragging behind the spot, the spot
    o.append(KIT.lensed(p, '<g transform="translate(%s 0)"><g mask="url(#%s-cool)">%s</g><g mask="url(#%s-glare)">%s</g><g mask="url(#%s-spot)">%s</g></g>' % (
        f(SHIFT), p, fixed(p, 'ember'), p, fixed(p, 'ion'), p, fixed(p, 'ion')), 'lyr-ion'))  # normal blending: the ground's own colors, lit; screen turned pale ground into a white disc
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 5) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 5), planet('s')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB')
