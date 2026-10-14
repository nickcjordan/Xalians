"""Drainov as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Drainov; data: Chemical, "Acid Swamps, Gaseous Smog,
Toxic Atmosphere", 0.49 x Earth):
- the waste: "a massive, sprawling factoryscape mired by smog and other industrial pollutants" (p2), now "a desolated
  hellscape of urban decay melting into acid swamps" (p4): one continuous ground carried by its tones (umber and dust, rust
  and ochre stains, wind-streaked fields, dark drainage seams, burnt ground, pale crust on the flats); the old industry's
  street grid only as faint seams in a few great districts, showing where the smog thins.
- the acid swamps: "the acidic swamps that mire the surface" (p5), "bubbling acid swamps" (p6), "chemicals seeped into the
  waterways" (p2): near-black oily water behind soft mud-flat shores, with a faint thin-film sheen (blue, violet, gold, teal)
  brightest toward the sun's reflection, drifting slowly over the water.
- the smog: "blanketed in a miasma of toxic smog" (p4), "toxic plumes of thick green smoke" (p4), "slow-drifting clouds of
  neurotoxic gases" (p6): olive-mustard banks and greyer veils over about a third of the world, rolled by slow eddies, on their
  own spin, faster than the ground.
- the plants that still run: "abandoned processing facilities and chemical plants continued to chug along on automated systems" (p4): by night, the old districts' lights scattered like a city's, and their warm glow on the smog above them.
- the toxic releases: "a catastrophic electric fire culminating in a plant-wide meltdown ... set off a chain reaction along the entire feedstock system that vented hazardous chemicals across the grid" (p3), and still "annual meltdowns, explosions, and leaks" (p4): three times a turn, as a district comes round, a meltdown flashes white-hot at the head of a feedstock line, the fire runs down the line behind it, and a pale chlorine plume billows up over the line and is carried off east along the smog's own flow, fraying as it goes. (windows onto relfire.png and
  relgas.png, and a flash drawn as a gradient)

Run from the repo root after textures.py: python art/planets/drainov/build.py
"""
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
GROUND, SMOG = 112.9, 83.3  # seconds per turn: the ground (and everything fixed to it), the smog blowing over it
SHEEN = 173.3  # the oil film's slow drift over the water, back and forth
SITES = [[tuple(float(v) for v in pt.split(',')) for pt in ln.split()] for ln in open(os.path.join(KIT.out, 'sites.txt')) if ln.strip()]
SITE_XY = [[(lo / (2 * math.pi) * WT, (la / math.pi + .5) * HT) for lo, la in pts] for pts in SITES]
SUN = tuple(float(v) for v in open(os.path.join(KIT.out, 'sun.txt')).read().split())


def derived_maps():
    """Maps made here from the texture pass's output, so that no layer needs a full-map mask animated or turning against it
    (Nick found the playback jumpy, 2026-10-13): the oil film with the swamp mask baked into its alpha (it was a film drifting
    under a mask), the plants' glow on the smog as a warm veil (it was the smog lit through a mask on another spin), and the
    fires' glow the same way. Returns the film's file name."""
    def load(n, size=None):
        im = Image.open(os.path.join(KIT.out, n))
        return np.asarray(im.resize(size, Image.BILINEAR) if size else im, np.float32) / 255

    film = load('film.png')
    wet = load('wetmask.png', (film.shape[1], film.shape[0]))[..., 3]
    Image.fromarray((np.dstack([film, wet]) * 255).astype(np.uint8), 'RGBA').save(os.path.join(KIT.out, 'filmwet.png'))
    for src, dst, col, k in (('lighthalo.png', 'lightglow.png', (224, 160, 80), .8), ('firehalo.png', 'fireglow.png', (232, 150, 70), .85)):
        a = load(src, (2048, 1024) if dst == 'fireglow.png' else None)[..., 3] * k
        o = np.zeros(a.shape + (4,), np.uint8)
        o[..., :3] = col
        o[..., 3] = (a * 255).astype(np.uint8)
        Image.fromarray(o, 'RGBA').save(os.path.join(KIT.out, dst))
    return 'filmwet.png'


def patches(name, width=None):
    """A release map cut down to its three sites (only there is it ever revealed): drawn whole under its window masks, each was a
    full map composited every frame. Returns, per site, (site, [(tile x, image, box in map units)])."""
    src = Image.open(os.path.join(KIT.out, name + '.png'))
    a = np.asarray(src)[..., 3]
    out = []
    for i, pts in enumerate(SITES):
        lo = sum(q[0] for q in pts) / len(pts)
        u0, u1 = int((lo - .45) / (2 * math.pi) * src.width), int((lo + 1.25) / (2 * math.pi) * src.width)
        cols = np.nonzero(a[:, max(u0, 0):min(u1, src.width)].max(0) > 1)[0]
        rows = np.nonzero(a[:, max(u0, 0):min(u1, src.width)].max(1) > 1)[0]
        if not len(cols):
            continue
        box = (max(u0, 0) + cols[0] - 2, rows[0] - 2, max(u0, 0) + cols[-1] + 3, rows[-1] + 3)
        cname = '%s-site%d.png' % (name, i)
        src.crop(box).save(os.path.join(KIT.out, cname))
        cw = box[2] - box[0]
        href = KIT.uri(cname, 'webp', 82, max(16, round(cw * width / src.width)) if width else None)
        x, y = box[0] / src.width * WT, box[1] / src.height * HT
        w_, h_ = cw / src.width * WT, (box[3] - box[1]) / src.height * HT
        out.append((i, [(x0, '<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (href, f(x0 + x), f(TILE_Y + y), f(w_), f(h_)),
                         (x0 + x, TILE_Y + y, w_, h_)) for x0 in TILE_X]))
    return out


def t_face(x):
    """When, in the ground's turn, map x faces the viewer (a little toward the sun)."""
    return ((1.25 - (x + .25 * R) / WT) % 1.0) * GROUND


def release(p, pts, x0):
    """One toxic release at a feedstock line, as windows in map units: the plants catch one after another along the line and
    burn down; the plume wells up over the line and runs east along the flow, holds, then thins. Each clock starts at its
    burst. Returns (fire windows, gas window)."""
    xs = [x for x, _ in pts]
    xm, ym = sum(xs) / len(xs), sum(y for _, y in pts) / len(pts)
    start = (t_face(xm) - 9) % GROUND  # a few seconds before the site faces the viewer, so it builds as it comes round
    beg = 'begin="-%.3fs"' % (GROUND - start)

    def anim(attr, pts_):
        ts, vs = zip(*pts_)
        kt = ';'.join(['0'] + ['%.5f' % (t / GROUND) for t in ts] + ['1'])
        return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
            attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, GROUND, beg, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))
    fire = []
    for i, (x, y) in enumerate(pts):
        t0 = .2 + i * .6  # the chain reaction runs down the line: each plant flares, then burns down
        fire.append('<ellipse cx="%s" cy="%s" rx="28" ry="24" fill="url(#%s-win)" opacity="0">%s</ellipse>' % (
            f(x0 + x), f(TILE_Y + y), p, anim('opacity', [(t0, '0'), (t0 + .3, '1'), (t0 + 2.5, '.6'), (t0 + 9, '0')])))
    gas = '<ellipse cy="%s" fill="url(#%s-gwin)" cx="%s" rx="0" ry="0" opacity="0">%s%s%s%s</ellipse>' % (
        f(TILE_Y + ym), p, f(x0 + xm),
        anim('opacity', [(1.5, '0'), (4, '1'), (22, '.95'), (33, '0')]),
        anim('rx', [(1.5, '20'), (5, '50'), (12, '110'), (22, '170'), (33, '190')]),
        anim('ry', [(1.5, '18'), (5, '40'), (12, '70'), (22, '90'), (33, '96')]),
        anim('cx', [(1.5, f(x0 + xm)), (5, f(x0 + xm + 25)), (12, f(x0 + xm + 75)), (22, f(x0 + xm + 125)), (33, f(x0 + xm + 140))]))
    # the meltdown that sets it off: one blinding flash at the head of the line, swelling and dying in a few seconds
    fx, fy = pts[0]
    flash = '<ellipse cx="%s" cy="%s" rx="0" ry="0" fill="url(#%s-flash)" opacity="0">%s%s%s</ellipse>' % (
        f(x0 + fx), f(TILE_Y + fy), p,
        anim('opacity', [(0, '0'), (.25, '1'), (1.5, '.75'), (5, '0')]),
        anim('rx', [(0, '8'), (.25, '30'), (1.5, '46'), (5, '56')]),
        anim('ry', [(0, '7'), (.25, '26'), (1.5, '40'), (5, '48')]))
    return fire, gas, flash


def ground_mask(p, mid, name, inner=''):
    """A soft 512-wide map as a mask turning with the ground, for layers drawn outside the ground's own spin (the smog's glow);
    `inner` wraps its images (for example in the fire windows)."""
    href = KIT.uri(name, 'webp', 75, 512, True)
    e = WT * 2 / 512
    imgs = ''.join('<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (href, f(x - e), f(TILE_Y), f(WT + 2 * e), f(HT)) for x in TILE_X)
    body = inner % imgs if inner else imgs
    return '<mask id="%s-%s" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, mid, spin(body, GROUND))


def planet(p, width=None):
    small = width is not None
    d = KIT.base_defs(p, air=('#d8d090', '#c8c07a', '#6a6a3a'), haze=('#f0e8b8', '#e8e0a8', '#f4ecc0'))
    d.append(KIT.map_image(p, 'surface', 'surface.png', 84, width, 1.2 if small else 1.0))
    d.append(KIT.map_image(p, 'smog', 'smog.png', 80, width))
    d.append(KIT.map_image(p, 'lights', 'lights.png', 84, width))
    d.append(KIT.map_image(p, 'film', derived_maps(), 75, small=True))
    d.append(KIT.map_image(p, 'lglow', 'lightglow.png', 75, small=True))
    d.append('<radialGradient id="%s-win"><stop offset="0" stop-color="#fff"/><stop offset=".25" stop-color="#fff" stop-opacity=".82"/><stop offset=".6" stop-color="#fff" stop-opacity=".3"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>' % p)
    # the gas window is all soft edge: it only lets the plume spread; the plume's own shape comes from the map
    d.append('<radialGradient id="%s-gwin"><stop offset="0" stop-color="#fff"/><stop offset=".2" stop-color="#fff"/><stop offset=".6" stop-color="#999"/><stop offset="1" stop-color="#000"/></radialGradient>' % p)
    d.append('<radialGradient id="%s-flash"><stop offset="0" stop-color="#fffbea"/><stop offset=".25" stop-color="#ffd88a"/><stop offset=".55" stop-color="#e07a28" stop-opacity=".55"/><stop offset="1" stop-color="#a04010" stop-opacity="0"/></radialGradient>' % p)
    fire, gas, flash = [], [], []
    for pts in SITE_XY:
        for x0 in TILE_X:
            a_, b_, c_ = release(p, pts, x0)
            fire += a_
            gas.append(b_)
            flash.append(c_)
    d.append('<mask id="%s-firew" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(fire)))
    d.append('<mask id="%s-gasw" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, ''.join(gas)))
    allp = lambda name: ''.join(img for _, tl in patches(name, width) for _, img, _ in tl)  # noqa: E731
    gas_ = '<g mask="url(#%s-gasw)">%s</g>' % (p, allp('relgas'))
    fire_ = '<g mask="url(#%s-firew)">%s<g opacity=".9">%s</g></g>' % (p, allp('relfire'), allp('fireglow'))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    # the sun's light filtered through the smog: warm and yellowed, falling off toward the dusk
    sx, sy = C + SUN[0] * R * .7, C + SUN[1] * R * .7
    d.append('<radialGradient id="%s-sun" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fffcf0"/><stop offset=".6" stop-color="#f0e6c4"/><stop offset="1" stop-color="#b8ac84"/></radialGradient>' % (
        p, f(sx), f(sy), f(1.7 * R)))
    d.append('<radialGradient id="%s-sunhaze" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fff4c8" stop-opacity=".3"/><stop offset=".55" stop-color="#f0e4a8" stop-opacity=".1"/><stop offset="1" stop-color="#f0e4a8" stop-opacity="0"/></radialGradient>' % (
        p, f(C + SUN[0] * R * .95), f(C + SUN[1] * R * .95), f(1.25 * R)))
    for mid, img in (('deep', 'deepnight.png'),):
        d.append('<mask id="%s-%s" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
            p, mid, KIT.uri(img, 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    # where the sun's reflection falls on the water: round the half vector between the sun and the viewer, a soft spot over a faint floor
    hx, hy, hz = SUN[0], SUN[1], SUN[2] + 1
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    d.append('<radialGradient id="%s-glintg" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#9a9a9a"/><stop offset="1" stop-color="#262626"/></radialGradient>' % (
        p, f(C + hx / hn * R), f(C + hy / hn * R), f(1.3 * R)))
    d.append('<mask id="%s-glint" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-glintg)"/></mask>' % (p, f(C), f(C), f(R), p))

    o = []
    # the lit world: the ground, the smog over it, the releases' plume carried along the smog's flow
    o.append(KIT.lensed(p, spin(tiles(p, 'surface'), GROUND)
                        + '<g class="lyr-smog">%s</g>' % spin(tiles(p, 'smog'), SMOG)
                        + '<g class="lyr-release">%s</g>' % spin(gas_, GROUND)))
    # the oil's sheen on the water, brightest toward the sun's reflection, the film drifting slowly over the swamps
    o.append(KIT.lensed(p, spin(tiles(p, 'film'), GROUND),
                        'lyr-sheen', ' style="mix-blend-mode:screen" opacity=".75" mask="url(#%s-glint)"' % p))
    o.append('<g class="lyr-sun"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-sun)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-sunhaze)" style="mix-blend-mode:screen"/></g>' % (f(C), f(C), f(R - .5), p))
    o.append(KIT.haze(p))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the plants by deep night: small points on the ground, and the smog over them lit warm through a soft halo
    o.append('<g class="lyr-lights" style="mix-blend-mode:screen" mask="url(#%s-deep)"><g mask="url(#%s-lf)">%s</g></g>' % (
        p, p, KIT.lensed(p, spin(tiles(p, 'lights'), GROUND)
                         + '<g opacity=".7">%s</g>' % spin(tiles(p, 'lglow'), GROUND))))
    # the releases' fires, above the night (they make their own light), and their glow on the smog
    o.append('<g class="lyr-release" style="mix-blend-mode:screen"><g mask="url(#%s-lf)">%s</g></g>' % (
        p, KIT.lensed(p, spin(fire_ + ''.join(flash), GROUND))))
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


def event_times():
    """The seconds (on the planet's clock) at which each release is at its fullest, for the check's frames."""
    return [round((t_face(sum(x for x, _ in pts) / len(pts)) - 9 + 14) % GROUND, 1) for pts in SITE_XY]


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('d')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB', 'events', event_times())
