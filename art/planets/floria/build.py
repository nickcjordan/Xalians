"""Floria as a living SVG planet, on the shared kit (art/planets/svgkit.py). Writes planet.svg and, through demo.py, demo.html.

What is drawn, from the history (packages/content/json/planets.json, Floria):
- the canopy: "a world of verdant green, so thick no body of rock nor water could be identified from orbit" (p7); the World Trees
  "covering what seemed like the entire world in a sphere of massive interwoven branches" whose "canopies covered the breadth of
  cities" (p8): the whole world under forest, groves rising and falling, the crowns a fine lit pile; regions leaning blue jade or
  moss gold. City-sized crowns are below a pixel at this scale, so they are texture, never icons.
- the wetlands: "the entire world had been covered in marshy wetlands and abundant forests" (p8), on a world that was once
  "shallow oceans dotted with featureless continents of smooth rock" (p2) until the trees' "deep roots drained the world of its
  water" (p8): the old sea floors are lower, wetter growth (olive sedge, bright moss flats, bronze reed beds, dark channels hidden
  under the growth), with no open water, under a thin mist.
- the weather: the planet's "meteorological patterns" (p1), and the oceans absorbed into the World Trees "to be moderated and
  disbursed amongst the grand forests" (p8): humid heaped cloud and veils turning faster than the ground, casting soft shadow.
- the star: "the immense heat of Floria's star" (p8): a full, warm, bright day and a wide terminator.
- the infestations: any attempt at settlement "was met with herds of crazed, stampeding, plant-like Xalians, freakish overgrowths
  of forest and jungle, and massive infestations of toxic fungi. It was almost as if the planet of Floria had come alive" (p9):
  once a turn at each of four sites, while it faces the viewer, a stand of canopy sickens in place, crown by crown: a dull
  olive-ochre front spreading out through the hollows, a muted grey-mauve following it in, then the forest closes over it
  again. The fungus is the canopy's own crowns at the same light and value, only their color shifted (fungus.png, rot.png),
  revealed by sweeping a threshold through each site's growth field (grow<i>.png), the rot about 9 s behind the front.
- the land under the forest: the old "featureless continents of smooth rock" (p2), washed "smooth" by the deluge (p2): broad
  swells lit through the canopy, cut by a few broad, shallow valleys (soft depressions lit on one bank, shaded on the
  other, tapering out at both ends) whose floors are a little wetter and open into the basins; the hot middle of
  the world wetter and deeper green, the cooler latitudes duller and bluer, the polar swells paled (the data's "Temperature
  Low", -4 C).
- the night: "Given its lack of infrastructure or civilization" (p10), and "the dark underforests" (p9): a dark night side with no
  lights.

Run from the repo root after textures.py: python art/planets/floria/build.py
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
SPIN, CLOUD = 143.7, 109.3  # seconds per turn: the forest, and the weather over it
SITES = [tuple(float(v) for v in ln.split()) for ln in open(os.path.join(KIT.out, 'sites.txt')) if ln.strip()]
GW = 1024  # the growth fields' map width (textures.py)
# map units: x across the map, y down it, and the site's radius across (the map stretches longitude by 1 / cos(latitude))
SITE_XY = [(s_[0] / (2 * math.pi) * WT, (s_[1] / math.pi + .5) * HT, 0, 0) for s_ in SITES]
SHARP = 2.4  # how soft the spreading front is: it takes 1 / SHARP of the growth field to go from bare to taken


def STAGES(until):
    """The front's stages: the growth value it has reached, and when (seconds from the sweep's start), following the old sweep
    (1.1 at 0, .72 at 5, .38 at 12, `until` at 19)."""
    return [(.85, 3.4), (.6, 7.5), (.38, 12.0), (.2, 15.5), (until, 19.0)]


def infestation_mask(p, mid='fum', lag=0.0, until=.03):
    """The infestations' reveal, one per site, each on its own clock once a turn so it is spreading while its site faces the viewer,
    then fading as the forest closes over it. Each site's growth field (grow<i>.png: 1 at the heart, 0 past its farthest runner)
    passes a threshold that sweeps from the heart outward: a color matrix turns it into SHARP * g + b, clamped, and b is animated.
    So the fungus spreads along its own fingers and hollows; nothing round grows. Times in seconds from the sweep's start."""
    out, filt = [], []  # filt stays empty: the stages need no filter
    for i, s_ in enumerate(SITES):
        sx, sy = SITE_XY[i][0], SITE_XY[i][1]
        u, v, gw, gh = s_[3:7]
        x, y, w_, h_ = u / GW * WT, v / (GW / 2) * HT, gw / GW * WT, gh / (GW / 2) * HT
        t_face = ((1.25 - (sx + .25 * R) / WT) % 1.0) * SPIN
        start = (t_face - 13 + i * 1.7 + lag) % SPIN  # half grown as it comes to face the viewer; the rot follows the front
        beg = 'begin="-%.3fs"' % (SPIN - start)

        def anim(attr, pts):
            ts, vs = zip(*pts)
            kt = ';'.join(['0'] + ['%.5f' % (t / SPIN) for t in ts] + ['1'])
            return '<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" %s repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
                attr, ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, SPIN, beg, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))

        # the front sweeping out from the heart, as a few pre-thresholded stages fading in one after another (each holds the last, so
        # the taken ground only grows). An animated color-matrix threshold did the same exactly, but re-filtering eight growth fields
        # every frame made this the one planet whose playback stuttered.
        g = np.asarray(Image.open(os.path.join(KIT.out, 'grow%d.png' % i)).convert('L'), np.float32) / 255
        stages = []
        prev_t = 0.0
        for g0, t_ in STAGES(until):
            name = 'grow%d-%s.png' % (i, ('%.2f' % g0).replace('.', ''))
            Image.fromarray((np.clip(SHARP * (g - g0), 0, 1) * 255).astype(np.uint8), 'L').save(os.path.join(KIT.out, name))
            href = KIT.uri(name, 'webp', 60)
            imgs = ''.join('<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (href, f(x0 + x), f(TILE_Y + y), f(w_), f(h_)) for x0 in TILE_X)
            stages.append('<g opacity="0">%s%s</g>' % (anim('opacity', [(prev_t, '0'), (t_, '1')]), imgs))
            prev_t = t_
        out.append('<g opacity="1">%s%s</g>' % (anim('opacity', [(0, '1'), (33 - lag, '1'), (46 - lag, '0')]), ''.join(stages)))
    return ''.join(filt) + '<mask id="%s-%s" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, mid, ''.join(out))


def clear_sky(p):
    """Clear sky over each infestation while it runs: the weather turns faster than the ground, so a cloud bank could sit on a site
    for the whole event. A luminance mask on the weather layer, turning with the ground, opens a soft gap in the cloud over the
    site from a few seconds before the fungus starts until the forest has closed over it again."""
    els = []
    for i, s_ in enumerate(SITES):
        sx, sy = SITE_XY[i][0], SITE_XY[i][1]
        rr = s_[2] * R * 2.1
        t_face = ((1.25 - (sx + .25 * R) / WT) % 1.0) * SPIN
        start = (t_face - 13 + i * 1.7 - 8) % SPIN
        pts = [(0, '0'), (8, '1'), (40, '1'), (54, '0')]
        ts, vs = zip(*pts)
        kt = ';'.join(['0'] + ['%.5f' % (t / SPIN) for t in ts] + ['1'])
        an = '<animate attributeName="opacity" values="%s" keyTimes="%s" dur="%ss" begin="-%.3fs" repeatCount="indefinite" calcMode="spline" keySplines="%s"/>' % (
            ';'.join([vs[0]] + list(vs) + [vs[-1]]), kt, SPIN, SPIN - start, ';'.join(['.4 0 .6 1'] * (len(ts) + 1)))
        for x0 in TILE_X:
            els.append('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="url(#%s-csg)" opacity="0">%s</ellipse>' % (
                f(x0 + sx), f(TILE_Y + sy), f(rr / math.cos(s_[1])), f(rr), p, an))
    return ('<radialGradient id="%s-csg"><stop offset="0" stop-color="#000"/><stop offset=".55" stop-color="#000"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>' % p
            + '<mask id="%s-csm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000"><rect x="-4000" y="-1000" width="8000" height="3000" fill="#fff"/>%s</mask>' % (p, spin(''.join(els), SPIN)))


def sheen(p):
    """Where the sun catches standing water in the marsh: a soft glint fixed under the sun (the point where its light reflects to
    the viewer), seen only through the pools of the marsh map turning with the ground, so it slides over the basins as they pass."""
    href = KIT.uri('sheen.png', 'webp', 70, 512)
    imgs = ''.join('<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (href, f(x0 - .4), f(TILE_Y), f(WT + .8), f(HT)) for x0 in TILE_X)
    # the glint: half way between the sun (-.72, -.28, .64) and the viewer, bent back through the lens to map units
    hx, hy, hz = -.72, -.28, 1.64
    n = math.sqrt(hx * hx + hy * hy + hz * hz)
    xn, yn = hx / n, hy / n
    la = math.asin(yn)
    lo = math.asin(xn / math.cos(la))
    gx, gy = C + R * lo, C + R * la
    return ('<radialGradient id="%s-glg"><stop offset="0" stop-color="#f4f2dc" stop-opacity=".32"/><stop offset=".45" stop-color="#d8e6d0" stop-opacity=".1"/><stop offset="1" stop-color="#c8dcd0" stop-opacity="0"/></radialGradient>' % p
            + '<mask id="%s-shm" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (p, spin(imgs, SPIN)),
            '<g class="lyr-sheen" mask="url(#%s-shm)" style="mix-blend-mode:screen"><ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="url(#%s-glg)"/></g>' % (p, f(gx), f(gy), f(R * .5), f(R * .4), p))  # faint: a broad bright sheen read as grey fog over every basin


def planet(p, width=None):
    small = width is not None
    d = KIT.base_defs(p, air=('#cfeaa8', '#b4dea0', '#4e9a78'), haze=('#8fb88a', '#86b082', '#9cc294'))  # a mid green: the pale haze on the dark canopy read as a glass rim
    d.append(KIT.map_image(p, 'canopy', 'canopy.png', 90, width, 1.15 if small else 1.0))
    d.append(KIT.map_image(p, 'clouds', 'clouds.png', 92, width))
    d.append(KIT.map_image(p, 'cshade', 'cloudshade.png', 70, width))
    d.append(infestation_mask(p))
    d.append(infestation_mask(p, 'rom', 9.0, .2))
    d.append(clear_sky(p))
    sh_def, sh_layer = sheen(p)
    d.append(sh_def)
    # a hot star's light: a warm white day, a touch golden toward the terminator
    d.append('<radialGradient id="%s-sun" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fffdf4"/><stop offset=".7" stop-color="#fbf3dc"/><stop offset="1" stop-color="#ead8b0"/></radialGradient>' % (
        p, f(C - .5 * R), f(C - .25 * R), f(1.7 * R)))
    d.append('<radialGradient id="%s-limbdark" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".6" stop-color="#fff"/><stop offset=".92" stop-color="#d6e0d0"/><stop offset="1" stop-color="#a8bca8"/></radialGradient>' % (p, f(C), f(C), f(R)))

    o = []
    # the lit world: the canopy with the infestations drawn into it (same turn), then the weather's shadow and the weather
    o.append(KIT.lensed(p, spin(tiles(p, 'canopy') + '<g class="lyr-fungus">%s<g mask="url(#%s-fum)">%s</g><g mask="url(#%s-rom)">%s</g></g>' % (fungus_on(), p, patches('fungus', width), p, patches('rot', width)), SPIN)
                        + sh_layer
                        + '<g class="lyr-clouds" mask="url(#%s-csm)">%s%s</g>' % (p, spin(tiles(p, 'cshade'), CLOUD), spin(tiles(p, 'clouds'), CLOUD))))
    o.append('<g class="lyr-sun"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-sun)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))
    o.append('<g class="lyr-sun"><image href="%s" x="%s" y="%s" width="%s" height="%s" clip-path="url(#%s-disc)" style="mix-blend-mode:multiply"/></g>' % (
        KIT.uri('dusk.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R), p))  # warm on the day side of the terminator, cool past it
    o.append('<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-limbdark)" style="mix-blend-mode:multiply"/></g>' % (f(C), f(C), f(R - .5), p))  # inside the disc
    o.append(KIT.haze(p))
    o.append(KIT.night(p))
    o.append(KIT.air_rim(p))  # above the disc's layers: under them their antialiased edges left a dark gap before the glow
    # the limb: a humid world, so no bright hairline; only a dark stroke on the night side, the air glow outside gives the edge
    d.append('<mask id="%s-deep" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
        p, KIT.uri('deepnight.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
    o.append('<circle cx="%s" cy="%s" r="%s" fill="none" stroke="#030806" stroke-width="3.6" mask="url(#%s-deep)"/>' % (f(C), f(C), f(R - .3), p))
    return '<defs>%s</defs>%s' % (''.join(d), ''.join(o))


def svg(p, cls, label, with_stars=True, width=None):
    return '<svg class="%s" viewBox="0 0 600 600" role="img" aria-label="%s">%s%s</svg>' % (cls, label, stars(90, 3) if with_stars else '', planet(p, width))


def patches(name, width=None):
    """The fungus (or rot) map cut down to the four sites: only there is it ever revealed, and as two whole map layers under masks it
    was drawn over the entire planet every frame."""
    src = Image.open(os.path.join(KIT.out, name + '.png'))
    k = src.width / GW
    out = []
    for i, s_ in enumerate(SITES):
        u, v, gw, gh = s_[3:7]
        box = (int(u * k), int(v * k), int((u + gw) * k), int((v + gh) * k))
        cname = '%s-site%d.png' % (name, i)
        src.crop(box).save(os.path.join(KIT.out, cname))
        cw = box[2] - box[0]
        href = KIT.uri(cname, 'webp', 82, max(16, round(cw * (width or 2048) / 2048)) if width else None)
        x, y = box[0] / k / GW * WT, box[1] / k / (GW / 2) * HT
        w_, h_ = cw / k / GW * WT, (box[3] - box[1]) / k / (GW / 2) * HT
        out.append(''.join('<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (href, f(x0 + x), f(TILE_Y + y), f(w_), f(h_)) for x0 in TILE_X))
    return ''.join(out)


def fungus_on():
    """The fungus and rot layers are two more full map layers, each under a mask: drawn every frame they made this the one planet
    whose playback stuttered. They are switched off (display none) whenever no infestation is running."""
    spans = []
    for i, (sx, sy, rx, ry) in enumerate(SITE_XY):
        t_face = ((1.25 - (sx + .25 * R) / WT) % 1.0) * SPIN
        st = (t_face - 13 + i * 1.7 - .5) % SPIN
        en = st + 47.0
        spans += [(st, min(en, SPIN))] + ([(0.0, en - SPIN)] if en > SPIN else [])
    spans.sort()
    merged = []
    for a_, b_ in spans:
        if merged and a_ <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b_))
        else:
            merged.append((a_, b_))
    vals, kts, t = [], [], 0.0
    for a_, b_ in merged:
        if a_ > t:
            vals.append('none'); kts.append(t)
        vals.append('inline'); kts.append(a_)
        t = b_
    if t < SPIN:
        vals.append('none'); kts.append(t)
    if kts[0] != 0:
        vals.insert(0, 'none'); kts.insert(0, 0.0)
    vals.append(vals[-1]); kts.append(SPIN)  # end on keyTime 1 like every other animation (discrete: the last value holds anyway)
    return '<animate attributeName="display" calcMode="discrete" values="%s" keyTimes="%s" dur="%ss" repeatCount="indefinite"/>' % (
        ';'.join(vals), ';'.join('%.5f' % (k / SPIN) for k in kts), SPIN)


def event_times():
    """When each infestation is half grown and facing the viewer, in seconds on the planet's clock (for the review frames)."""
    out = []
    for i, (sx, sy, rx, ry) in enumerate(SITE_XY):
        t_face = ((1.25 - (sx + .25 * R) / WT) % 1.0) * SPIN
        out.append(round(((t_face - 13 + i * 1.7) % SPIN + 14) % SPIN, 1))
    return out


if __name__ == '__main__':
    open(os.path.join(HERE, 'planet.svg'), 'w', encoding='utf-8').write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600"><rect width="600" height="600" fill="#05060c"/>%s%s</svg>' % (stars(90, 3), planet('f')))
    print('ok', os.path.getsize(os.path.join(HERE, 'planet.svg')) // 1024, 'KB', 'events at', event_times())
