"""Shared SVG parts of the living planets, from Zolton (the approved first planet): the lens filter, map tiles sliding behind it,
the disc clip, night mask, air rim and haze, flicker timing, stars and the page player. A world's build.py makes a Kit for its
out/ folder and draws its own layers with it.
"""
import base64
import io
import math
import os
import random

from PIL import Image, ImageEnhance

R, C = 240.0, 300.0  # the planet's radius and center in a 600 by 600 box
WT, HT = 2 * math.pi * R, math.pi * R  # the flat maps at one map unit per radian of radius
MAPW = 2048
TILE_X = [C - 1.25 * WT + i * WT for i in range(2)]  # the two copies of every map, one map apart
TILE_Y = C - HT / 2
PAD = 2  # wrapped columns on each side of a map
DISCRETE = ' calcMode="discrete"'
TRANSLUCENT = set()  # (prefix, symbol) of maps drawn as veils; filled by Kit.map_image, read by tiles()
RESERVED = {'lens', 'disc', 'nightm', 'haze', 'air', 'sunside', 'airm', 'soft', 'band', 'surge'}  # ids the kit defines


def f(x):
    s = ('%.2f' % x).rstrip('0').rstrip('.')
    return s if s not in ('-0', '') else '0'


def spin(body, dur):
    """Slide something drawn in map units east one map width a turn."""
    return '<g>%s<animateTransform attributeName="transform" type="translate" values="0 0;%s 0" dur="%ss" repeatCount="indefinite"/></g>' % (body, f(WT), f(dur))


def flick(vals, per, at, w, beg, discrete=True):
    """An opacity flicker inside a window of its clock, its begin set so the clocks never line up."""
    kt = '0;' + ';'.join('%.4f' % (at + w * k) for k in (0, .12, .3, .5, .7, 1)) + ';1'
    return '<animate attributeName="opacity" values="%s" keyTimes="%s" dur="%ss" begin="-%ss" repeatCount="indefinite"%s/>' % (
        vals, kt, '%.3f' % per, '%.3f' % beg, DISCRETE if discrete else '')


def facing_x(t, dur, lead=.25):
    """Where in a map turning once per `dur` seconds the point facing the viewer (a little toward the sun) sits at time t."""
    return ((1.25 - t / dur) % 1.0) * WT - lead * R


def stars(n, seed):
    r = random.Random(seed)
    o = []
    for i in range(n):
        x, y = r.uniform(0, 600), r.uniform(0, 600)
        if (x - C) ** 2 + (y - C) ** 2 < (R * 1.1) ** 2:
            continue
        o.append('<circle cx="%s" cy="%s" r="%s" fill="#dfe6ff" opacity="%s"/>' % (f(x), f(y), f(r.uniform(.3, 1.1)), f(r.uniform(.2, .8))))
    return ''.join(o)


class Kit:
    def __init__(self, here):
        self.out = os.path.join(here, 'out')
        self.scale = float(open(os.path.join(self.out, 'lens.txt')).read()) * R
        self.cache = {}

    def uri(self, name, fmt='webp', q=None, width=None, wrap=False, punch=1.0):
        key = (name, fmt, q, width, wrap, punch)
        if key in self.cache:
            return self.cache[key]
        im = Image.open(os.path.join(self.out, name))
        if width and im.width > width:
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        if punch != 1.0:
            if im.mode == 'RGB':
                im = ImageEnhance.Contrast(im).enhance(punch)
            else:
                r_, g_, b_, a_ = im.split()
                im = Image.merge('RGBA', (r_, g_, b_, a_.point(lambda v: min(255, int(v * punch)))))
        if wrap:
            w_, h_ = im.size
            padded = Image.new(im.mode, (w_ + 2 * PAD, h_))
            padded.paste(im, (PAD, 0))
            padded.paste(im.crop((w_ - PAD, 0, w_, h_)), (0, 0))
            padded.paste(im.crop((0, 0, PAD, h_)), (w_ + PAD, 0))
            im = padded
        b = io.BytesIO()
        if fmt == 'webp':
            im.save(b, 'WEBP', quality=q or 86, method=6)
            mime = 'image/webp'
        else:
            im.save(b, 'PNG', optimize=True)
            mime = 'image/png'
        self.cache[key] = 'data:%s;base64,%s' % (mime, base64.b64encode(b.getvalue()).decode())
        return self.cache[key]

    def map_image(self, p, sym, name, q=84, width=None, punch=1.0, small=False, translucent=None):
        """A full map as a symbol (drawn once, used twice): `small` maps are 512 wide whatever the planet's size."""
        assert sym not in RESERVED, 'map symbol %r collides with a kit id' % sym  # Saiphus's haze vanished behind the kit's gradient
        w_ = 512 if small else (width or MAPW)
        e = WT * PAD / w_
        href = self.uri(name, 'webp', q, 512 if small else width, True, punch)
        if translucent is None:  # a map with an alpha channel is a veil over something else
            translucent = Image.open(os.path.join(self.out, name)).mode in ('RGBA', 'LA', 'PA')
        img = '<image href="%s" x="%s" y="0" width="%s" height="%s" preserveAspectRatio="none"/>' % (href, f(-e), f(WT + 2 * e), f(HT))
        if not translucent:
            # an opaque map: each copy clipped to its map width plus a hair, so antialiasing at the cut leaves no seam
            return ('<clipPath id="%s-%s-clip"><rect x="-.4" y="-1" width="%s" height="%s"/></clipPath>' % (p, sym, f(WT + .8), f(HT + 2))
                    + '<g id="%s-%s" clip-path="url(#%s-%s-clip)">%s</g>' % (p, sym, p, sym, img))
        # a veil: two copies that abut leave a dark line wherever the cut falls between pixels, and two that overlap leave a
        # bright one (Phantiri's fog, Floria's cloud, Telypso's glint). So each copy fades out over a short ramp at both ends,
        # the ramps of the two copies coincide, and tiles() draws the second copy with additive compositing in an isolated group:
        # in the overlap the two ramps add up to exactly the map's own alpha
        TRANSLUCENT.add((p, sym))
        r = .6
        return ('<linearGradient id="%s-%s-rg" gradientUnits="userSpaceOnUse" x1="%s" x2="%s" y1="0" y2="0"><stop offset="0" stop-color="#000"/>'
                '<stop offset="%.6f" stop-color="#fff"/><stop offset="%.6f" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
                % (p, sym, f(-r / 2), f(WT + r / 2), r / (WT + r), 1 - r / (WT + r))
                + '<mask id="%s-%s-rm" maskUnits="userSpaceOnUse" x="%s" y="-2" width="%s" height="%s"><rect x="%s" y="-2" width="%s" height="%s" fill="url(#%s-%s-rg)"/></mask>'
                % (p, sym, f(-r), f(WT + 2 * r), f(HT + 4), f(-r), f(WT + 2 * r), f(HT + 4), p, sym)
                + '<g id="%s-%s" mask="url(#%s-%s-rm)">%s</g>' % (p, sym, p, sym, img))

    def map_mask(self, p, mid, name, width=None, small=False):
        """A map as a mask in map units, both copies."""
        w_ = 512 if small else (width or MAPW)
        e = WT * PAD / w_
        href = self.uri(name, 'webp', 75, 512 if small else width, True)
        return '<mask id="%s-%s" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000">%s</mask>' % (
            p, mid, ''.join('<image href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none"/>' % (href, f(x - e), f(TILE_Y), f(WT + 2 * e), f(HT)) for x in TILE_X))

    def base_defs(self, p, air=('#7d9cff', '#8fb0ff', '#6a7cff'), haze=('#9fb8ff', '#a9c0ff', '#c8d8ff')):
        d = []
        d.append(lens_filter(p, self.uri('lens.png', 'png'), self.uri('lensfine.png', 'png') if os.path.exists(os.path.join(self.out, 'lensfine.png')) else None, self.scale))
        d.append('<clipPath id="%s-disc"><circle cx="%s" cy="%s" r="%s"/></clipPath>' % (p, f(C), f(C), f(R - .5)))  # .5 inside the edge: at 1.5 the band between the clip and the air glow showed as a hairline
        d.append('<mask id="%s-nightm" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></mask>' % (
            p, self.uri('nightmask.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R)))
        d.append('<radialGradient id="%s-haze" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".78" stop-color="%s" stop-opacity="0"/>'
                 '<stop offset=".97" stop-color="%s" stop-opacity=".26"/><stop offset="1" stop-color="%s" stop-opacity=".42"/></radialGradient>' % (p, f(C), f(C), f(R), haze[0], haze[1], haze[2]))
        d.append('<radialGradient id="%s-air" cx="%s" cy="%s" r="%s" gradientUnits="userSpaceOnUse"><stop offset=".9" stop-color="%s" stop-opacity="0"/>'
                 '<stop offset=".935" stop-color="%s" stop-opacity=".55"/><stop offset=".965" stop-color="%s" stop-opacity=".18"/><stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient>' % (
                     p, f(C), f(C), f(R * 1.075), air[0], air[1], air[2], air[2]))
        sunf = os.path.join(self.out, 'sun.txt')
        if os.path.exists(sunf):  # along the world's own sun axis (a fixed diagonal left a bright arc on worlds lit from elsewhere)
            sx, sy, _ = (float(v) for v in open(sunf).read().split())
            n = math.hypot(sx, sy) or 1
            ux, uy = sx / n, sy / n
            d.append('<linearGradient id="%s-sunside" gradientUnits="userSpaceOnUse" x1="%s" y1="%s" x2="%s" y2="%s"><stop offset=".1" stop-color="#fff"/><stop offset=".62" stop-color="#fff" stop-opacity="0"/></linearGradient>' % (
                p, f(C + ux * R), f(C + uy * R), f(C - ux * R), f(C - uy * R)))
        else:
            d.append('<linearGradient id="%s-sunside" x1="0" y1="0" x2="1" y2="1"><stop offset=".2" stop-color="#fff"/><stop offset=".75" stop-color="#fff" stop-opacity=".03"/></linearGradient>' % p)
        d.append('<mask id="%s-airm" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="600"><rect width="600" height="600" fill="url(#%s-sunside)"/></mask>' % (p, p))
        d.append('<filter id="%s-soft" x="-50%%" y="-50%%" width="200%%" height="200%%"><feGaussianBlur stdDeviation="1.6"/></filter>' % p)
        return d

    def lensed(self, p, body, cls='', extra=''):
        """A layer drawn in map units, bent onto the sphere and clipped to the disc."""
        return '<g%s%s clip-path="url(#%s-disc)"><g filter="url(#%s-lens)">%s</g></g>' % (' class="%s"' % cls if cls else '', extra, p, p, body)

    def air_rim(self, p):
        return '<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-air)" mask="url(#%s-airm)"/></g>' % (f(C), f(C), f(R * 1.075), p, p)

    def haze(self, p):
        # masked to the sun side: the night image covers the disc but not the haze's antialiased edge, which showed as a dotted
        # line round the night limb
        return '<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="url(#%s-haze)" mask="url(#%s-airm)" clip-path="url(#%s-disc)"/></g>' % (f(C), f(C), f(R), p, p, p)  # clipped like the lensed layers: the band between them showed as a bright line on dark worlds

    def night(self, p):
        return '<g class="lyr-sun"><image href="%s" x="%s" y="%s" width="%s" height="%s"/></g>' % (self.uri('night.png', 'png'), f(C - R), f(C - R), f(2 * R), f(2 * R))

    def limb(self, p, rim='#9ab4ff'):
        """The lit limb's thin rim of air. (There is no dark night-side stroke any more: the night overlay itself reaches a hair
        past the disc, which hides the lit fringe without drawing a ring.)"""
        return '<g class="lyr-air"><circle cx="%s" cy="%s" r="%s" fill="none" stroke="%s" stroke-width="1.6" opacity=".55" mask="url(#%s-airm)"/></g>' % (f(C), f(C), f(R - .2), rim, p)


def lens_filter(p, coarse, fine, scale):
    """The orthographic lens. With a fine map: first a tiny displacement of the flat map by lensfine.png (laid out in map space),
    then the coarse displacement by lens.png; the fine one puts back what 8-bit rounding lost, so fine streaks do not tear into
    steps. The fine pass and the soft pass after the lens are marked so package.py can drop them for map-size planets, where a step
    is under a pixel."""
    head = ('<filter id="%s-lens" filterUnits="userSpaceOnUse" x="%s" y="%s" width="%s" height="%s" color-interpolation-filters="sRGB">'
            % (p, f(C - 1.7 * R), f(C - 1.7 * R), f(3.4 * R), f(3.4 * R)))
    img = '<feImage href="%s" x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none" result="%s"/>'
    if fine is None:
        return (head + img % (coarse, f(C - R), f(C - R), f(2 * R), f(2 * R), 'raw') + '<feGaussianBlur in="raw" stdDeviation="2.5" result="map"/>'
                + '<feDisplacementMap in="SourceGraphic" in2="map" scale="%s" xChannelSelector="R" yChannelSelector="G"/></filter>' % f(scale))
    h = R * math.pi / 2  # lensfine.png covers the flat map's square of half-side pi/2 radii round the centre
    return (head + '<!--fine-->' + img % (fine, f(C - h), f(C - h), f(2 * h), f(2 * h), 'fine')
            + '<feDisplacementMap in="SourceGraphic" in2="fine" scale="%s" xChannelSelector="R" yChannelSelector="G" result="lensA"/><!--/fine-->' % f(scale / 255)
            + img % (coarse, f(C - R), f(C - R), f(2 * R), f(2 * R), 'raw')
            + '<feDisplacementMap in="lensA" in2="raw" scale="%s" xChannelSelector="R" yChannelSelector="G" result="bent"/>' % f(scale)
            # the browser's displacement snaps each lookup to a whole source pixel, so wherever the displacement crosses a pixel the
            # ground jumps one pixel: faint creases along the displacement's contours, a fine grid that densifies toward the limb and
            # shows most on crisp relief (Stonera). Half a unit of blur after the lens hides them (measured: crease energy along rows
            # 5.0 to 1.7, against 1.2 for the same texture with no lens) for 6% of the finest detail. Stripped at map size with the
            # fine pass, where a pixel jump is under a pixel of the planet.
            + '<!--soft--><feGaussianBlur in="bent" stdDeviation=".5"/><!--/soft--></filter>')


def tiles(p, sym):
    if (p, sym) in TRANSLUCENT:  # see map_image: the second copy adds, so the two copies' end ramps sum to the map's alpha
        return '<g style="isolation:isolate"><use href="#%s-%s" x="%s" y="%s"/><use href="#%s-%s" x="%s" y="%s" style="mix-blend-mode:plus-lighter"/></g>' % (
            p, sym, f(TILE_X[0]), f(TILE_Y), p, sym, f(TILE_X[1]), f(TILE_Y))
    return ''.join('<use href="#%s-%s" x="%s" y="%s"/>' % (p, sym, f(x), f(TILE_Y)) for x in TILE_X)


def surge_mask(p, period=6.1, gap=520, width=150):
    """Soft bright bands every `gap` units, running east `gap` units every `period` seconds (on top of whatever turn they ride)."""
    return ('<linearGradient id="%s-band" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>' % p
            + '<mask id="%s-surge" maskUnits="userSpaceOnUse" x="-4000" y="-1000" width="8000" height="3000"><g><animateTransform attributeName="transform" type="translate" values="0 0;%s 0" dur="%ss" repeatCount="indefinite"/>%s</g></mask>' % (
                p, f(gap), period, ''.join('<rect x="%s" y="-1000" width="%s" height="3000" fill="url(#%s-band)"/>' % (f(-4160 + gap * k), f(width), p) for k in range(int(8400 / gap)))))
