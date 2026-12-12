"""An overlapping fold, whip and rebound layered on the damped V2 response.

The four segments take the same impulse at different times. Amplitudes
are in the carried X and Y axes, in degrees. They were fitted against the
V39 skull motion at 24 fps, then checked on the full skin. The timing
anchor is the fast head movement, in milliseconds.
"""
from readiness.hypnopet_actions import smooth


# Each row is a segment, from root to tip. Pairs are fold, whip, rebound.
WAVES = {
    'emote.yawn': (1723, (
        ((1, -1), (3, -2), (-2, 1)),
        ((2, 1), (2, -2), (-2, 1)),
        ((-4, 2), (3, 1), (-1, 1)),
        ((-6, 3), (7, -1), (-3, 2)),
    )),
    'emote.cheer': (755, (
        ((2, -2), (3, -3), (-2, 1)),
        ((7, 1), (10, -2), (-3, 2)),
        ((1, 1), (6, 1), (-3, 1)),
        ((16, 5), (12, 3), (-8, 5)),
    )),
    'emote.happy': (287, (
        ((1.5, -1.0), (5.0, -6.0), (2.0, -1.0)),
        ((1.0, 0.5), (3.0, -2.0), (3.0, 1.0)),
        ((-3.0, 2.0), (2.0, 3.0), (1.0, 1.0)),
        ((-30.0, 8.0), (-7.0, 11.0), (-9.0, 7.0)),
    )),
    'act.heavy': (583, (
        ((3.6, -2.5), (3.2, -4.4), (-9.0, 3.0)),
        ((6.3, 1.6), (9.7, -6.0), (16.4, 6.5)),
        ((-4.0, 12.0), (-7.1, -2.8), (12.5, 4.9)),
        ((-41.3, 12.5), (12.8, -0.4), (-9.5, 1.7)),
    )),
    'hurt': (83, (
        ((-1.0, 0.3), (-8.5, -2.1), (6.6, -2.0)),
        ((-6.1, 0.5), (-5.4, -0.1), (1.0, -0.1)),
        ((1.3, -0.8), (3.0, 4.1), (-1.0, 2.8)),
        ((28.7, -0.9), (-20.2, 10.9), (8.6, 0.9)),
    )),
    'evade': (170, (
        ((3.7, -2.1), (-16.0, -5.9), (-1.2, 5.5)),
        ((-7.7, 2.4), (-0.5, 13.1), (-15.3, -6.9)),
        ((-1.0, 0.6), (-14.0, 5.1), (7.1, 1.1)),
        ((39.4, 1.5), (-27.6, -2.4), (-2.3, 3.2)),
    )),
    'move': (292, (
        ((-2.5, 0.2), (1.1, -0.1), (-1.6, 0.1)),
        ((6.7, -0.1), (6.0, -0.2), (-3.2, 0.2)),
        ((0.2, 0.0), (0.3, -0.0), (2.6, -0.1)),
        ((-19.1, 0.1), (1.6, 0.0), (-4.0, -0.0)),
    )),
    'act.light': (333, (
        ((0.5, 0.0), (4.6, 0.3), (-1.2, -1.7)),
        ((4.3, -0.3), (3.2, 1.0), (3.6, -1.1)),
        ((-1.7, -0.6), (-6.4, 1.2), (5.6, 0.0)),
        ((-29.4, -0.2), (16.1, 0.7), (-9.1, 0.4)),
    )),
    'displaced': (167, (
        ((2.0, 0.4), (-6.2, -1.0), (5.0, 0.5)),
        ((-7.9, 0.3), (2.8, 2.5), (-3.8, -1.0)),
        ((-4.5, -0.7), (9.7, 3.9), (1.2, 1.2)),
        ((26.8, -0.1), (-18.6, 3.4), (8.1, 1.1)),
    )),
    'held': (708, (
        ((0.3, 0.1), (4.5, 0.3), (-1.8, -0.5)),
        ((5.0, -0.2), (3.4, 0.6), (2.0, 0.1)),
        ((-1.1, -0.2), (-7.1, 0.7), (6.3, 0.4)),
        ((-29.3, -0.1), (16.3, 0.9), (-8.5, 0.1)),
    )),
    'sig.empathic-steadying': (375, (
        ((-0.9, 0.1), (3.6, -0.7), (-1.1, -0.8)),
        ((3.3, 0.0), (0.0, 0.5), (-0.7, -0.1)),
        ((1.8, -0.3), (-4.0, 1.2), (2.5, 0.6)),
        ((-12.1, -0.2), (7.1, 1.4), (-3.7, 0.3)),
    )),
    'sig.chromatic-horn-trance': (1875, (
        ((1.4, 0.3), (0.7, -0.7), (-0.4, 1.7)),
        ((3.4, -0.4), (2.3, -1.8), (0.0, 2.2)),
        ((-0.7, 0.2), (-3.5, -1.5), (1.8, 0.4)),
        ((-16.6, 0.3), (7.5, -0.4), (-4.3, -0.3)),
    )),
}


def flex(name,clip,t,angles):
    if name not in WAVES:
        return
    anchor,rows = WAVES[name]
    fade = 1 if clip.loop else smooth(min(t,clip.ms-t)/100)
    if name=='sig.chromatic-horn-trance':
        # Leave the hood completely still through the last turn.
        fade *= smooth((t-1700)/85)
    if fade==0:
        return
    for j,(delay,xlim,ylim) in enumerate(((-26,20,25),(0,30,30),(24,40,40),(47,40,40))):
        u = t-anchor-delay
        if clip.loop:
            u = (u+200)%clip.ms-200
        if name.startswith('sig.'):
            u /= 1.17
        def arc(a,b,c):
            return fade*smooth(min((u-a)/(b-a),(c-u)/(c-b)))
        weights = arc(-200,-80,16),arc(-90,10,93),arc(20,103,241)
        dx,dy = (sum(w*pair[i] for w,pair in zip(weights,rows[j])) for i in (0,1))
        for side,sign in (('L',1),('R',-1)):
            key = f'ear{j+1}_{side}'
            x,y,z = angles[key]
            angles[key] = (max(-xlim,min(xlim,x+dx)),max(-ylim,min(ylim,y+sign*dy)),z)
