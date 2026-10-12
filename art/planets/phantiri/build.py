"""Phantiri as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Phantiri) and its data:
- the world: "The fog-covered, rocky planet" (p13); terrain "Rocky Cliffs, Shallow Oceans, Thick Haze" and size "7.92 x Earth"
  (data): a giant of broken plateaus ending in cliffs along some coasts, seas lying shallow over drowned shelves.
- the Dreadscape: "a vast wasteland known as the Dreadscape, made up of the piled remains of Xalians so thick their bodies have
  formed islands of corpses covered in macabre forests of splayed limbs" (p13): the land under a pale bone-and-ash blanket,
  darker and browner where old, with a dark bristling grain in patches; bare rock only on cliffs and crags.
- the seas: "deep, tarry oceans formed from the fluids that eek out from the ever-compressing layers of a planetwide mass grave"
  (p13): near-black tar, browner over the shallows, with an oily sheen where the sun glints on it.
- the haze: "fog-covered" (p13), "Thick Haze" (data): banks of pale lilac fog drawn out along the wind, blowing faster than the
  ground, over a world seen through a thick, pale atmosphere.
- the ghosts: "ghost-like Xalians formed of spectral energy, with no corporeal bodies to speak of" (p14), the Generator
  "breathing life into the land of the dead" (p14): on the night side, a faint, diffuse violet and cold cyan glow lying in the fog,
  gathering and thinning as it drifts.
- the moon's weapon: "an unknown energy source erupted from its nearby ... moon" (p12); "whatever weapon had killed off the
  Phantiri had been re-activated, and all life that now entered the system would become its target" (p12); "the unknown weapon that
  is eradicating life on Phantiri" (p14); "its relentless assault" (p15). Never explained: now and then, while the face is toward
  the viewer, a pale band of cold light passes across the planet from out of the dark, lighting the fog and the ground under it,
  night side included, then is gone. It is the planet's own ground and fog seen under that light, revealed by a moving window.

Run from the repo root after textures.py: python art/planets/phantiri/build.py
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from svgkit import (C, HT, R, TILE_X, TILE_Y, WT, Kit, f, spin, stars, tiles)  # noqa: E402

KIT = Kit(HERE)
SPIN, FOG = 143.9, 107.3  # seconds per turn: the ground, and the fog blowing over it
DRIFT = 263.0  # the ghosts' patches drift against the fog, one map width in this long
SWEEP, SWEEP_AT = 63.7, 6.0  # the moon's light: its clock, and when its first pass begins
SUN = [float(v) for v in open(os.path.join(KIT.out, 'sun.txt')).read().split()]


BAND_N = (.8, -.28, -.48)  # the moon's light: the normal of its plane, tilted away from the viewer so the band enters at the east limb
BAND_D = (.93, -.8)  # the plane's offset at the start and end of a pass: from behind the east limb to the west side
BAND_T = 18.0  # seconds a pass takes


def _band_geom(d):
    """The circle where the plane n.p = d cuts the sphere, seen from the front: its projected ellipse in a frame turned so local x
    runs along n's screen direction (centre, semi-axes, in radii), and the local-x interval holding the visible (front) arc."""
    n = np.array(BAND_N, float)
    n /= np.linalg.norm(n)
    nxy = math.hypot(n[0], n[1])
    ex = np.array([n[0], n[1], 0]) / nxy
    u = np.array([-n[1], n[0], 0]) / nxy
    v = np.cross(n, u)
    s_ = math.sqrt(max(1e-6, 1 - d * d))
    th = np.linspace(0, 2 * math.pi, 721)
    pts = d * n[None, :] + s_ * (np.cos(th)[:, None] * u[None, :] + np.sin(th)[:, None] * v[None, :])
    lx = pts @ ex
    front = pts[:, 2] > 0
    if not front.any():
        cut = None
    elif front.all():
        cut = (-9.0, 9.0)
    else:
        fx_, bx_ = lx[front], lx[~front]
        cut = (fx_.min(), 9.0) if fx_.mean() > bx_.mean() else (-9.0, fx_.max())
    return d * nxy, s_ * abs(n[2]), s_, cut


def band_mask(p, mid, lag, profile, op_pts, begin_at, blur=6):
    """A soft band of light lying on the sphere, as a screen-space luminance mask: the plane n.p = d swept across the globe, drawn
    as nested ellipse strokes at offsets of d (sharper ahead, softer behind), each clipped to the arc on the visible hemisphere."""
    n = np.array(BAND_N, float)
    n /= np.linalg.norm(n)
    ang = math.degrees(math.atan2(n[1], n[0]))
    ts = [i * BAND_T / 12 for i in range(13)]
    beg = 'begin="-%.3fs"' % (SWEEP - begin_at)

    def anim(attr, vals, times=None, spline=False):
        tt = times or ts
        kt = ';'.join(['0'] + ['%.5f' % (max(t, .001) / SWEEP) for t in tt] + ['1'])
        vs = ';'.join([vals[0]] + list(vals) + [vals[-1]])
        ex_ = (' calcMode="spline" keySplines="%s"' % ';'.join(['.42 0 .58 1'] * (len(tt) + 1))) if spline else ''
        return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite"%s/>' % (attr, vs, kt, SWEEP, beg, ex_)
    defs, body = [], []
    for k, (dd, op, wd) in enumerate(profile):
        cx, rx, ry, cl = [], [], [], []
        for t in ts:
            d = BAND_D[0] + (BAND_D[1] - BAND_D[0]) * t / BAND_T + lag + dd
            d = max(-.995, min(.995, d))
            c_, a_, b_, cut = _band_geom(d)
            cx.append(f(c_ * R))
            rx.append(f(max(.5, a_ * R)))
            ry.append(f(b_ * R))
            if cut is None:
                cl.append((f(20 * R), '0'))
            else:
                cl.append((f(cut[0] * R), f((cut[1] - cut[0]) * R)))
        cid = '%s-%s%d' % (p, mid, k)
        defs.append('<clipPath id="%s"><rect y="%s" height="%s" x="0" width="0">%s%s</rect></clipPath>' % (
            cid, f(-1.2 * R), f(2.4 * R), anim('x', [c[0] for c in cl]), anim('width', [c[1] for c in cl])))
        body.append('<ellipse cy="0" fill="none" stroke="#fff" stroke-width="%s" stroke-opacity="%s" clip-path="url(#%s)" cx="0" rx="1" ry="1">%s%s%s</ellipse>' % (
            f(wd), op, cid, anim('cx', cx), anim('rx', rx), anim('ry', ry)))
    # one soft blur over the whole stack, so the strokes melt into a single band with no ruled edges
    defs.append('<filter id="%s-%sb" filterUnits="userSpaceOnUse" x="%s" y="%s" width="%s" height="%s"><feGaussianBlur stdDeviation="%s"/></filter>' % (
        p, mid, f(C - R), f(C - R), f(2 * R), f(2 * R), f(blur)))
    g = '<g opacity="0" filter="url(#%s-%sb)">%s<g transform="translate(%s %s) rotate(%s)">%s</g></g>' % (p, mid, 
        anim('opacity', [v for _, v in op_pts], [t for t, _ in op_pts], spline=True), f(C), f(C), f(ang), ''.join(body))
    return ''.join(defs), '<mask id="%s-%s" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600">%s</mask>' % (p, mid, g)


def planet(p, width=None):
    small = width is not None
    d = KIT.base_defs(p, air=('#d8d0f0', '#cbc2ea', '#8a7cb8'), haze=('#d8d2ea', '#d0c8e8', '#e4def4'))
    d.append(KIT.map_image(p, 'ground', 'surface.png', 84, width, 1.15 if small else 1.0))
    d.append(KIT.map_image(p, 'fogbank', 'fog.png', 80, width))  # not 'haze': the kit's limb gradient has that id
    d.append(KIT.map_image(p, 'oil', 'sheen.png', 70, small=True))
    d.append(KIT.map_image(p, 'fogshade', 'fogshade.png', 70, small=True))
    d.append(KIT.map_image(p, 'ghost', 'spectral.png', 78, width, 1.3 if small else 1.0))
    # the ghosts' patches: a slow mask drifting against the fog, so the glow gathers and thins in different places
    gp = KIT.uri('glowpatch.png', 'webp', 75, 512, True)
    e = WT * 2 / 512
    d.append('<mask id="%s-gp" maskUnits="userSpaceOnUse" x="-6000" y="-1000" width="12000" height="3000"><g>%s<animateTransform attributeName="transform" type="translate" values="0 0;%s 0" dur="%ss" repeatCount="indefinite"/></g></mask>' % (
        p, ''.join('<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (gp, f(x - e), f(TILE_Y), f(WT + 2 * e), f(HT)) for x in TILE_X + [TILE_X[-1] + WT]),
        f(-WT), f(DRIFT)))
    # the sun's glint on the tar: where the surface faces halfway between the sun and the viewer
    hx, hy, hz = SUN[0], SUN[1], SUN[2] + 1
    n = (hx * hx + hy * hy + hz * hz) ** .5
    gx_, gy_ = C + hx / n * R, C + hy / n * R
    d.append('<radialGradient id="%s-glint" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>' % (
        p, f(gx_), f(gy_), f(.34 * R)))
    d.append('<mask id="%s-glm" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-glint)"/></mask>' % (p, f(C), f(C), f(R), p))
    # a cold, pale daylight, dimming away from the sun
    d.append('<radialGradient id="%s-sun" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#f6f4fa"/><stop offset="1" stop-color="#b4aec8"/></radialGradient>' % (
        p, f(C - .45 * R), f(C - .3 * R), f(1.6 * R)))
    d.append('<radialGradient id="%s-limbfade" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".84" stop-color="#fff"/><stop offset=".95" stop-color="#000"/></radialGradient>' % (p, f(C), f(C), f(R)))
    d.append('<mask id="%s-lf" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbfade)"/></mask>' % (p, f(C), f(C), f(R), p))
    d.append('<mask id="%s-deep" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('deepnight.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    # the thick air: a pale veil thickening toward the limb on the lit side
    d.append('<radialGradient id="%s-veil" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".3" stop-color="#d8d2e6" stop-opacity=".02"/><stop offset=".8" stop-color="#d8d2e6" stop-opacity=".12"/><stop offset="1" stop-color="#e6e0f2" stop-opacity=".42"/></radialGradient>' % (p, f(C), f(C), f(R)))
    ux, uy = SUN[0] / math.hypot(SUN[0], SUN[1]), SUN[1] / math.hypot(SUN[0], SUN[1])
    d.append('<linearGradient id="%s-sag" gradientUnits="userSpaceOnUse" x1="%s" y1="%s" x2="%s" y2="%s"><stop offset="0" stop-color="#fff"/><stop offset=".6" stop-color="#fff" stop-opacity=".7"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>' % (
        p, f(C + ux * R), f(C + uy * R), f(C - ux * .25 * R), f(C - uy * .25 * R)))
    d.append('<mask id="%s-sa" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><rect width="600" height="600" fill="url(#%s-sag)"/></mask>' % (p, p))
    # the moon's light
    # a narrow bright core, sharper at its leading edge and softer behind
    for mid, lag, prof, ops in (('sw', 0, [(-.015, '.85', 8), (0, '1', 10), (.04, '.9', 16), (.09, '.7', 22), (.15, '.5', 28), (.22, '.3', 32), (.3, '.15', 36)],
                                 [(0, '0'), (2, '1'), (14.5, '1'), (18, '0')]),
                                ('tw', .12, [(0, '.5', 30), (.07, '.5', 36), (.14, '.4', 44), (.22, '.25', 50)],
                                 [(1, '0'), (4, '.7'), (15, '.5'), (18, '0')])):
        cd, mk = band_mask(p, mid, lag, prof, ops, SWEEP_AT, 11 if mid == 'sw' else 18)  # soft: a crisp leading edge read as a stripe on the planet
        d.append(cd)
        d.append(mk)

    o = []
    # the kit's air rim, held to the sun side along this world's own sun axis: its faint night-side remainder read as a second ring
    # just outside the night limb
    # the lit world: the ground, and the fog blowing over it
    o.append(KIT.lensed(p, spin(tiles(p, 'ground'), SPIN) + '<g class="lyr-fog">%s</g>' % spin(tiles(p, 'fogbank'), FOG)))
    # the tar's oily sheen where the sun glints on it, hidden under the fog
    o.append('<g class="lyr-sheen" style="mix-blend-mode:screen" mask="url(#%s-glm)" opacity=".55">%s</g>' % (
        p, KIT.lensed(p, spin(tiles(p, 'oil'), SPIN) + spin(tiles(p, 'fogshade'), FOG))))
    o.append('<g class="lyr-sun"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-sun)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-veil)" mask="url(#%s-airm)"/></g>' % (f(C), f(C), f(R), p, p))
    o.append(KIT.haze(p))
    o.append(KIT.night(p))
    o.append('<g mask="url(#%s-sa)">%s</g>' % (p, KIT.air_rim(p)))  # above the disc's layers
    # the ghosts' light, night side only, faded before the limb
    o.append('<g class="lyr-ghost" style="mix-blend-mode:screen" mask="url(#%s-deep)"><g mask="url(#%s-lf)">%s</g></g>' % (
        p, p, KIT.lensed(p, spin('<g mask="url(#%s-gp)">%s</g>' % (p, tiles(p, 'ghost')), FOG)
                    )))
    # behind the moon's light, the ghost light flares and settles (a band lagging the light, in screen space)
    o.append('<g class="lyr-ghost" style="mix-blend-mode:screen" mask="url(#%s-deep)"><g mask="url(#%s-lf)"><g mask="url(#%s-tw)">%s</g></g></g>' % (p, p, p, KIT.lensed(p, spin(tiles(p, 'ghost'), FOG))))
    # the moon's light passing over: the planet's own ground and fog under a cold light, seen through a moving window
    # no colour of its own: the ground and fog screened over themselves, faintly cooled toward the haze, so bright fog tops and land
    # brighten strongly and dark tar barely at all
    lit = (spin(tiles(p, 'ground'), SPIN) + spin(tiles(p, 'fogbank'), FOG) + '<rect x="-2000" y="-2000" width="4600" height="4600" fill="#b8c4dc" style="mix-blend-mode:multiply"/>')
    # faded before the limb, where the lens squeezes the band's ends into a bright wedge at the poles
    o.append('<g class="lyr-sweep" style="mix-blend-mode:screen" opacity=".45" mask="url(#%s-lf)"><g mask="url(#%s-sw)">%s</g></g>' % (p, p, KIT.lensed(p, lit)))
    # the limb: no bright line on a world this hazy, and no dark stroke (the kit's night overlay fades across the disc's last pixel)
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('ph')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB')
