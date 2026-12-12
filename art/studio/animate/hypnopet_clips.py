"""Hypnopet. Sample in milliseconds, distances in mm and relative joint angles in degrees.

Use complex numbers in the sagittal plane (real rearward, imaginary up).
No Blender state or previous frame is needed to sample a clip.
"""
from dataclasses import dataclass, field
from functools import lru_cache
from math import asin, atan2, hypot, acos, cos, degrees, pi, radians, sin
from cmath import phase, rect

from readiness.hypnopet_actions import breath_pose, smooth


@dataclass(frozen=True)
class Clip:
    ms: int
    key: int
    events: dict = field(default_factory=dict)
    loop: bool = False
    travel: int = 0

    def frames(self, fps=24):
        return round(self.ms*fps/1000)


EMPATHY = 'sig.empathic-steadying'
TRANCE = 'sig.chromatic-horn-trance'
HAPPY = 'emote.happy'
YAWN = 'emote.yawn'
CHEER = 'emote.cheer'
SPRITE_VIEWS = ((20,5),(45,15))
CLIPS = {
    'idle': Clip(5000, 1700, loop=True),
    'move': Clip(542, 225, loop=True, travel=450),
    'hurt': Clip(625, 154, dict(impact=80)),
    'evade': Clip(875, 218, dict(clear=200)),
    'guard': Clip(917, 250, dict(set=250), True),
    'displaced': Clip(833, 271, dict(impact=60, settle=600)),
    'held': Clip(1500, 625, loop=True),
    'faint': Clip(1333, 1000, dict(down=950)),
    'act.light': Clip(917, 380, dict(emit=380, recover=700)),
    'act.heavy': Clip(1417, 485, dict(emit=620, recover=1100)),
    EMPATHY: Clip(1917, 850, dict(emit=850, recover=1500)),
    TRANCE: Clip(2083, 1100, dict(emit=700, recover=1700)),
    HAPPY: Clip(1750, 375, dict(open=250, close=1500)),
    YAWN: Clip(2500, 1125, dict(open=375, peak=1125, close=1875)),
    CHEER: Clip(1625, 500, dict(open=208, apex=500, land=708, close=1250)),
}


def manifest():
    return [dict(name=n, durationMs=c.ms, loop=c.loop,
                 events=[dict(name=k,timeMs=v) for k,v in c.events.items()],
                 travelMm=c.travel, travelMeters=c.travel/1000, frames24=c.frames(),
                 **({'peakOffsetMeters':[.04,.13,0]} if n=='evade' else {})) for n, c in CLIPS.items()]


def clamp(x, lo, hi):
    return min(max(x, lo), hi)


def track(t, *keys):
    """Monotone Hermite spline with zero speed at reversals and holds."""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]

    def tangent(i):
        if i == 0 or i == len(keys)-1:
            return 0
        x, y = keys[i]
        a, b = keys[i-1]
        c, d = keys[i+1]
        u, v = (y-b)/(x-a), (d-y)/(c-x)
        return 2*u*v/(u+v) if u*v > 0 else 0

    for i, ((a, y), (b, z)) in enumerate(zip(keys, keys[1:])):
        if t <= b:
            u = (t-a)/(b-a)
            return y+(z-y)*smooth(u)+(b-a)*u*(1-u)*((1-u)*tangent(i)-u*tangent(i+1))


def pulse(t, a, b, c, d):
    return smooth((t-a)/(b-a))*smooth((d-t)/(d-c))


@dataclass
class Body:
    side: float = 0
    back: float = 0
    roll: float = 0
    twist: float = 0
    lift: float = 0
    hips: float = 0
    bend: float = 0
    chest: float = 0
    neck: float = 0
    nod: float = 0
    look: float = 0
    tilt: float = 0
    sweep: float = 0
    spread: float = 0
    flick: float = 0
    wag: float = 0
    mouth: float = 1
    blink: float = 0
    breath: float = 0
    fur_glow: float = 1
    horn_glow: float = 0
    horn_phase: float = 0


CONTROLS = ('mouth', 'blink', 'breath', 'fur_glow', 'horn_glow', 'horn_phase')


def body(name, t):
    end = CLIPS[name].ms
    p = Body()
    if name == 'idle':
        # Reflect phase on alternate breaths to avoid interpolating a sawtooth at the wrap.
        p.breath = t/2370 if t<2370 else (end-t)/(end-2370)
        inhale = .5*(1-cos(2*pi*p.breath))
        strength = inhale*(1 if t<2370 else .88)
        nod = track(t,(0,0),(490,0),(1730,1.5),(3050,-.25),(4270,1.35),(end,0))
        p.sweep = 2*track(t,(0,0),(575,0),(1910,1),(3040,-.3),(4460,.83),(end,0))
        p.blink = sum(pulse(t, a, a+65, a+100, a+194) for a in (910, 3410, 3690))
        curious = pulse(t, 680, 1380, 2180, 3080)
        p.look = 14*curious-5*pulse(t, 3030, 3800, 3920, 4910)
        p.tilt = -9*curious
        p.nod = nod-3.6*curious+1.8*pulse(t, 2820, 3510, 3690, 4570)
        shift = pulse(t, 1820, 2620, 2900, 3610)
        p.hips = 2.2*shift-1.65*strength
        p.bend = -1.56*strength
        p.chest = 8.9*strength
        p.neck = -5.65*strength-2.2*shift
        p.lift = -1.2*shift
        p.flick = track(t,(2150,0),(2300,28),(2480,-17),(2580,22),(2770,0))
        p.wag = track(t, (2210, 0), (2300, 29), (2420, -27), (2540, 19), (2690, 0))
    elif name == 'move':
        p.lift = track(t, (0,-27), (75,-5), (145,61), (219,120), (307,92),
                       (375,49), (427,4), (500,-21), (end,-27))
        p.hips = track(t, (0,-3), (91,-9), (204,12), (302,20), (365,11), (448,-6), (end,-3))
        p.bend = track(t, (0,7), (110,-3), (201,-15), (299,-1), (359,6), (446,17), (end,7))
        p.neck = track(t, (0,-2), (124,1), (310,-6), (408,-5), (end,-2))
        p.nod = track(t, (0,1), (97,-1), (230,-2), (356,9), (411,6), (end,1))
        p.sweep = track(t, (0,-8), (94,4), (202,34), (274,28), (371,-32), (442,-38), (end,-8))
        p.spread = track(t, (0,5), (190,8), (306,3), (439,12), (end,5))
        p.flick = track(t, (0,-9), (110,30), (221,16), (397,-18), (end,-9))
    elif name==HAPPY:
        greeting(p,t)
    elif name==YAWN:
        yawn(p,t)
    elif name==CHEER:
        cheer(p,t)
    else:
        acting(p, name, t, end)
    breath = breath_pose(p.breath, p.mouth)
    p.bend += breath['spineDegrees']
    p.chest += breath['chestDegrees']
    return p


def rot(angle):
    return rect(1, radians(angle))


def origins(p):
    root = 190+1j*(250.66+p.lift)
    hip = root+(-15-53.01j)*rot(p.hips)
    base = root+(-115+9.3j)*rot(p.hips)+(-125+12.04j)*rot(p.hips+p.bend)
    pitch = p.hips+p.bend+p.chest
    shoulder = base+(-60-12j)*rot(pitch)
    atlas = base+(-35+23j)*rot(pitch)+(-35+75j)*rot(pitch+p.neck)
    return hip, shoulder, atlas, pitch


def solve(a, b, target, parent, bend):
    """Rotate the two rest vectors to meet the hock or wrist with the anatomical knee pole."""
    cosine = (abs(target)**2-abs(a)**2-abs(b)**2)/(2*abs(a)*abs(b))
    elbow = bend*acos(clamp(cosine,-1,1))
    relative = degrees(elbow-phase(b/a))
    upper = degrees(phase(target/(a+b*rot(relative))))-parent
    return upper, relative


def plant(hind, origin, parent, offset=0, tarsus=0):
    if hind:
        goal = 185+45j+offset+(27+30j)*rot(tarsus)
        a,b = solve(-57-49.21j,94-73.44j,goal-origin,parent,1)
        return a,b,tarsus-parent-a-b,-tarsus,0
    a,b = solve(30-75j,-15-115j,-95+70j+offset-origin,parent,-1)
    return a,b,-parent-a-b,0


def swivel(a,b,c):
    """XYZ Euler decomposition of Rx(a) Ry(b) Rx(c) for the inclined limb plane."""
    a,b,c = map(radians,(a,b,c))
    return (degrees(atan2(sin(a)*cos(c)+cos(a)*cos(b)*sin(c),
                          -sin(a)*sin(c)+cos(a)*cos(b)*cos(c))),
            degrees(asin(cos(a)*sin(b))),degrees(atan2(sin(a)*sin(b),cos(b))))


def brace(p,sign):
    _,s,_,pitch = origins(p)
    dx = 24*sign
    # The fitted wrist sits 3 mm lateral to the shoulder even at rest.
    depth = (hypot(dx+3*sign,s.imag-70)**2-9)**.5
    bank = degrees(atan2(3*sign,depth)-atan2(dx+3*sign,s.imag-70))
    a,b = solve(30-75j,-15-115j,complex(-128-s.real,-depth),pitch,-1)
    return (swivel(-pitch,bank,pitch+a),(b,0,0),swivel(-pitch-a-b,-bank,0),(0,0,0)),dx


def sway_leg(t,p,hind,sign):
    """Bank each leg toward its stationary sole as the rump sways laterally."""
    hip,shoulder,_,pitch = origins(p)
    ankle = .15*p.lift
    target = 185+45j+(27+30j)*rot(ankle)-hip if hind else -95+70j-shoulder
    # The hock and wrist have different rest offsets from their proximal joints.
    lateral = (5 if hind else 3)*sign
    depth = (hypot(lateral-p.side,target.imag)**2-lateral**2)**.5
    bank = degrees(atan2(lateral,depth)-atan2(lateral-p.side,-target.imag))
    goal = complex(target.real,-depth)
    if hind:
        a,b = solve(-57-49.21j,94-73.44j,goal,p.hips,1)
        return (swivel(-p.hips,bank,p.hips+a),(b,0,0),
                swivel(-p.hips-a-b,-bank,ankle),(-ankle,0,0),(0,0,0)),True
    a,b = solve(30-75j,-15-115j,goal,pitch,-1)
    planted = (swivel(-pitch,bank,pitch+a),(b,0,0),swivel(-pitch-a-b,-bank,0),(0,0,0))
    dt = -9*sign
    if t<600:
        weight = pulse(t,134+dt,268,361,505+dt)
        up = (14,-37,44,-5)
    else:
        weight = pulse(t,646+dt,747,799,922+dt)
        up = (11,-28,34,-4)
    angles,_ = lift_paws(tuple(x for x,y,z in planted),up,weight)
    return tuple((x,y*(1-weight),z*(1-weight)) for x,(_,y,z) in zip(angles,planted)),not weight


def slump(p,sign):
    """Slide into the final haunch tilt, keeping the folded hind soles flat."""
    roll = radians(p.roll)
    w = p.roll/8
    bank = .25*roll
    step = (45 if sign>0 else 8)*w
    ankle = p.lift*.15*(1-w)+(16 if sign>0 else -4)*w
    root = 190+1j*(250.66+p.lift)
    h = (-15-53.01j)*rot(p.hips)
    hip = root+complex(h.real,h.imag*cos(roll)-72*sign*sin(roll))
    goal = 185+45j+step+(27+30j)*rot(ankle)
    dz = (goal.imag-hip.imag+5*sign*sin(bank))/cos(bank)
    dx = (72*sign*(cos(roll)-1)+h.imag*sin(roll)
          +5*sign*(cos(bank)-1)+dz*sin(bank))
    a,b = solve(-57-49.21j,94-73.44j,complex(goal.real-hip.real,dz),p.hips,1)
    return (swivel(-p.hips,degrees(bank)-p.roll,p.hips+a),(b,0,0),
            swivel(-p.hips-a-b,-degrees(bank),ankle),(-ankle,0,0),(0,0,0)),complex(step,dx)


def mix(a,b,w):
    return tuple((1-w)*x+w*y for x,y in zip(a,b))


def legs(name,t,p,hind,side):
    hip, shoulder, _, pitch = origins(p)
    base = hip if hind else shoulder
    par = p.hips if hind else pitch
    ankle = clamp(p.lift*.15,-18,12)
    down = plant(hind,base,par,0,ankle)
    if name==CHEER:
        # Reach out of the crouch. Fold at the elbows and draw the hocks
        # forward in flight, then uncurl the wrists ahead of the landing.
        dt = 10 if side=='R' else 0
        if hind:
            w = pulse(t,280+dt,364+dt,608+dt,735+dt)
            air = tuple(track(t-dt,*zip((319,505,666),values)) for values in (
                (19,-20,4),(-20,16,-7),(9,-9,5),(-8,3,-9),(-4,-6,-3)))
            return mix(down,air,w),None if w else 0
        w = pulse(t,213+dt,314+dt,592+dt,708+dt)
        air = tuple(track(t-dt,*zip((290,467,628),values)) for values in (
            (-23,9,-27),(-23,-78,-13),(45,94,38),(-3,-6,-4)))
        return lift_paws(down,air,w)
    if name == 'move':
        period = CLIPS[name].ms
        u = (t+(3 if side=='R' else -3))%period if hind else (t-360+(12 if side=='R' else -12))%period
        if u>period-(140 if hind else 109):
            u-=period
        y = (450*u/period-15) if hind else (450*u/period-18)
        if hind:
            locked = plant(True,base,par,clamp(y,-55,40),clamp(-10+u*.27,-18,12))
            air = tuple(track(u%period, *zip((56,155,248,350,427),values)) for values in (
                (24,35,35,-16,-33), (7,-40,-48,20,12), (-8,27,32,-12,-9), (-9,-16,-20,4,19), (-3,-8,-8,-9,0)))
            weight = pulse(u%period,43,112,408,499)
        else:
            locked = plant(False,base,par,clamp(y,-57,29))
            air = tuple(track(u%period,*zip((80,157,255,352,433,493),values)) for values in (
                (26,15,1,-34,-46,-47), (-72,-76,-72,-19,13,-6),
                (40,63,71,58,16,34), (-6,0,5,6,-3,-4)))
            weight = pulse(u%period,53,109,434,509)
        return mix(locked,air,weight), None if weight else y
    return other_legs(name,t,p,hind,side,down) if name!='idle' else (down,0)


@lru_cache(None)
def secondary(name):
    """Fixed timebase, semi-implicit damped pendulums. Distal blades follow the fold."""
    clip = CLIPS[name]
    n = round(clip.ms*.24)
    dt = clip.ms/(1000*n)
    state = [0.]*8
    speed = state.copy()
    out = []
    prev = body(name,0)
    for i in range(-5*n if clip.loop else 0,n+1):
        t = clip.ms*((i % n) if clip.loop else i)/n
        p = body(name,t)
        _,_,atlas,pitch = origins(p)
        old = origins(prev)[2]
        velocity = 0 if i==-5*n else (atlas-old)/dt
        pull = clamp(-velocity.real*.009-velocity.imag*.003,-10,10)
        gravity = pitch+p.neck+p.nod
        for j,target in enumerate((p.sweep+pull, state[0], p.spread, state[2],
                                   gravity, p.look, p.flick+.005*velocity.imag,p.wag)):
            freq = (29,35,27,32,24,26,33,40)[j]
            speed[j] += dt*(freq*freq*(target-state[j])-1.24*freq*speed[j])
            state[j] += dt*speed[j]
        if i>=0:
            out.append(tuple(state))
        prev = p
    return out


def follow(name,t):
    data = secondary(name)
    clip = CLIPS[name]
    u = t/clip.ms*(len(data)-1)
    i = min(int(u),len(data)-2)
    fade = 1 if clip.loop else smooth((clip.ms-t)/150)
    values = mix(data[i], data[i+1], u-i)
    if name=='idle':
        fade *= smooth(min(t,clip.ms-t)/180)
    if name=='faint':
        return mix(values, data[-1], smooth((t-950)/160))
    return [x*fade for x in values]


def sample(name,t,*,ear_follow=False):
    """Return the root lift, relative XYZ angles, stance offsets (+Y real, +X imaginary), and rig controls."""
    clip = CLIPS[name]
    t = t%clip.ms if clip.loop else clamp(t,0,clip.ms)
    if not clip.loop and (t==0 or (t==clip.ms and name!='faint')):
        return sample('idle',0)
    if name=='faint':
        t = min(t,1075)
    p = body(name,t)
    pitch = p.hips+p.bend+p.chest+p.neck+p.nod
    angles = {'pelvis':(p.hips,p.roll,p.twist),'spine':(p.bend,0,0),'chest':(p.chest,0,0),
              'neck':(p.neck,0,p.look*.6),'head':(p.nod,p.tilt,p.look*.4)}
    if name=='faint' and p.roll:
        angles['chest'] = swivel(-p.hips-p.bend,-p.roll,p.hips+p.bend+p.chest)
    plants = {}
    for side,sign in [('L',1),('R',-1)]:
        for hind,group in [(True,('thigh','shin','ankle','foot','toes')),
                           (False,('upperarm','forearm','hand','paw'))]:
            if name==HAPPY:
                rotations,planted = sway_leg(t,p,hind,sign)
                if planted:
                    plants[('hind_' if hind else 'fore_')+side] = complex(0,-p.side)
                for bone,xyz in zip(group,rotations):
                    angles[bone+'_'+side] = xyz
                continue
            if name=='faint' and hind and p.roll:
                rotations,delta = slump(p,sign)
                if t>=950:
                    plants['hind_'+side] = delta
                for bone,xyz in zip(group,rotations):
                    angles[bone+'_'+side] = xyz
                continue
            if name=='held' and not hind:
                rotations,dx = brace(p,sign)
                plants['fore_'+side] = complex(-33,dx)
                for bone,xyz in zip(group,rotations):
                    angles[bone+'_'+side] = xyz
                continue
            values,offset = legs(name,t,p,hind,side)
            if offset is not None:
                plants[('hind_' if hind else 'fore_')+side] = offset
            for bone,x in zip(group,values):
                outward = 1.8*pulse(t,325,405,435,487) if name=='move' and bone=='thigh' else 0
                if name=='faint' and bone=='upperarm':
                    outward = 11*smooth((t-493)/300)
                if name==EMPATHY and bone=='upperarm':
                    outward = 1.5*pulse(t,258,691,1046,1434)
                fan = 0
                if name==EMPATHY and bone in ('hand','forearm'):
                    fan = (-9 if bone=='hand' else -3.5)*pulse(t,260,685,1120,1545)
                if name=='faint' and bone in ('upperarm','forearm'):
                    fan = (10 if bone=='upperarm' else 28)*smooth((t-528)/280)
                angles[bone+'_'+side] = (x,-sign*outward,sign*fan)
        delay = 0 if sign==1 else 13
        if name=='idle' or (not clip.loop and name!='faint'):
            # Taper the sample delay itself so the distal lag also arrives at home.
            delay *= smooth((clip.ms-t)/40)*smooth(t/40)
        at = (t-delay)%clip.ms if clip.loop else max(0,t-delay)
        a,b,c,d,g,y,lift,wag = follow(name,at)
        tip_delay = 42
        if name=='idle' or (not clip.loop and name!='faint'):
            tip_delay *= smooth((clip.ms-t)/40)*smooth(t/40)
        later = at-tip_delay
        distal = follow(name,later%clip.ms if clip.loop else max(0,later))[1]
        # Compensate the skull rotation through the fold. Spread in the direction
        # of a turn so the trailing blade can pass around the shoulder.
        lag = clamp((g-pitch)*.44,-12,12)
        swing = p.sweep*.48+a*.52
        spread = (p.spread*.6+c*.4)*(1+.045*sign)+abs(p.look)*.81
        if name==TRANCE:
            spread += (.32*y-.81*abs(p.look))
        if name==CHEER and sign>0:
            # Carry the falling ear around the haunch during the head toss.
            spread += 12*pulse(at,861,975,1120,1260)
        if name==HAPPY:
            spread -= .47*abs(p.look)
            if sign>0:
                # Clear the haunch as the near ear falls past the turning cheek.
                spread += 7*pulse(at,431,579,1146,1310)
        if name=='evade' and sign<0:
            spread -= 18*pulse(t,138,239,267,391)
        root = clamp(-pitch*.39+.11*swing,-20,20)
        fold = clamp(-pitch-root+.64*swing+lag*.5,-30,30)
        blade = clamp(-pitch-root-fold+.74*a+.26*swing+lag,-40,40)
        tip = clamp(-pitch-root-fold-blade+.76*b+.44*distal-.33*(swing-a)+lag,-40,40)
        if name==YAWN:
            # Let the weight of the tip hang below the swept-back fold.
            tip -= (26+2*sign)*pulse(at,90,870,1500,1810)
        if name==CHEER:
            # The fold rises first. The blade trails until the body falls.
            rise = pulse(at,280,430,507,654)
            root += 6*rise
            tip -= (23+sign)*rise
        if name==HAPPY:
            perk = 6*pulse(at,135,230,317,484)+9*pulse(at,605,693,751,919)
            root += perk
            fold -= perk
            tip -= 12*pulse(at,645,759,787,913)
            if sign>0:
                fold -= 8*pulse(at,456,614,1120,1340)
        if name=='guard':
            # Wrap the middle around the shoulder and let the free tip fall.
            fold += 8+sign
            blade += 6
            tip = 39+sign*2+.4*(b-42)-pitch-root-fold-blade
        if name==TRANCE:
            # Lift the fold behind the temple, retaining the soft downward hood.
            steer = 16*pulse(t,285,633,1690,1937)
            root += steer
            blade = clamp(blade-1.05*steer,-40,40)
            tip = clamp(tip-1.65*steer,-40,40)
        if name=='faint':
            w = smooth((t-550)/346)
            late = track(t-delay,(949,1),(1032,-.014),(1061,0))
            root,fold,blade,tip = mix((root,fold,blade,tip),(15,-30,-32+8*late,39),w)
        for j,(x,ry) in enumerate(((root,-p.tilt-sign*spread*.23),(fold,-sign*.55*spread),
                                    (blade,-sign*(.26*c)),(tip,sign*(.28*c-.14*d))),1):
            if name=='faint':
                ry = (1-w)*ry+sign*w*(-17,0,-5,4)[j-1]
            angles[f'ear{j}_{side}'] = (x,ry,(y-p.look)*.2 if j==2 else 0)
    _,_,_,_,_,_,lift,wag = follow(name,t)
    angles['tail1'] = (clamp(.7*p.flick+.22*lift,-30,30),0,.72*p.wag)
    angles['tail2'] = (clamp(lift*.62,-25,25),0,.75*wag)
    if name=='idle' and t==0:
        angles = dict.fromkeys(angles,(0.,0.,0.))
    if ear_follow:
        from animate.ear_motion import flex
        flex(name,clip,t,angles)
    return dict(lift=p.lift,side=p.side,back=p.back, angles=angles, plants=plants,
                controls={k:getattr(p,k) for k in CONTROLS})


def contact_boundaries(name):
    """Locate stance changes independently per foot, including staggered landings."""
    def stance(t):
        return set(sample(name,t)['plants'])
    start = 0
    before = stance(start)
    boundaries = set()
    for end in range(4,CLIPS[name].ms+4,4):
        after = stance(end)
        for foot in before ^ after:
            a,b = start,end
            for _ in range(20):
                mid = (a+b)*.5
                if (foot in stance(mid))==(foot in before):
                    a = mid
                else:
                    b = mid
            boundaries.add(round((a+b)*.5,4))
        start,before = end,after
    return sorted(boundaries)


def greeting(p,t):
    """Two forepaw bounces under three quick, progressively softer pants."""
    events = CLIPS[HAPPY].events
    start,stop = events['open'],events['close']
    p.mouth = track(t,(95,1),(start,0),(300,0),(540,.10),(1210,.10),(stop,1))
    pant = 0
    for a,peak,b,depth in ((300,375,540,.25),(635,708,875,.24),(970,1042,1210,.22)):
        if a<=t<=b:
            # A quick drop, then a longer exhale back to the small smile.
            p.breath = .5*((t-a)/(peak-a) if t<peak else (b-t)/(b-peak))
            pant = .5*(1-cos(2*pi*p.breath))
            p.mouth = (.0 if a==300 and t<peak else .10)*(1-pant)-depth*pant
    p.blink = pulse(t,1294,1330,1355,1412)
    dip = pulse(t,0,96,109,218)
    spring = pulse(t,141,308,334,512)+.56*pulse(t,633,750,780,925)
    land = pulse(t,436,537,550,706)+.7*pulse(t,877,958,969,1115)
    greet = pulse(t,99,270,1160,1530)
    sway = pulse(t,228,369,1204,1370)
    phase = 2*pi*(t-297)/296
    p.side = 13*sway*sin(phase)
    bob = sway*cos(phase)
    p.lift = -12*dip-5*spring-9*land-2*pant+4.5*bob
    p.hips = 1.3*dip-6*spring+land+.9*bob
    p.bend = -5*spring
    p.chest = 2*dip-3*spring+2*land+3.8*pant
    p.neck = 4*dip+9*spring-8*greet-2*land-3*pant
    p.nod = 2*dip-3*greet+1.8*pant+3*land-.9*bob
    p.look = track(t,(83,0),(352,5),(790,10),(1220,4),(1550,0))
    p.tilt = track(t,(145,0),(375,4),(804,-9),(1050,-7),(1480,0))
    p.sweep = track(t,(0,0),(117,-5),(286,11),(480,-6),(605,1),(758,9),
                    (924,-5),(1050,3),(1220,-2),(1400,2),(1600,0))
    p.spread = 9*spring+2*greet
    p.flick = -10*dip+greet*(16+15*cos(phase+.75))
    p.wag = -30*pulse(t,176,324,1170,1335)*sin(phase+.92)


def yawn(p,t):
    """Inhale into a held gape. Lead the exhale with the jaw, then the chin."""
    cue = CLIPS[YAWN].events
    p.mouth = track(t,(cue['open'],1),(625,.78),(2500/3,0),(cue['peak'],-1),
                    (1500,-1),(1715,.4),(cue['close'],1))
    p.blink = track(t,(0,0),(375,.48),(965,1),(1540,1),(1960,.21),
                    (2115,1),(2150,1),(2450,0))
    p.breath = .5*pulse(t,0,1110,1470,2050)
    reach = track(t,(0,0),(375,.28),(1125,1),(1460,1),(1890,-.26),(2360,0))
    stretch = pulse(t,270,1080,1500,1910)
    sigh = pulse(t,1550,1900,1940,2330)
    p.lift = -9*stretch-7*sigh
    p.hips = -1.6*stretch+.6*sigh
    p.bend = -1.5*stretch
    p.chest = 2*stretch+2*sigh
    crest = pulse(t,620,1060,1490,1800)
    p.neck = -12*reach-5*crest
    p.nod = -16*reach-2*stretch-3*crest
    p.look = 12*pulse(t,0,920,1480,2160)+6*crest
    p.tilt = -7*pulse(t,0,810,1310,2020)+2*sigh
    p.sweep = track(t,(0,0),(405,10),(1150,17),(1475,16),(1890,-7),(2110,4),(2430,0))
    p.spread = 10*stretch+4*sigh
    p.flick = -10*stretch+9*sigh


def cheer(p,t):
    """A single airborne spring followed by a smaller, grounded head toss."""
    cue = CLIPS[CHEER].events
    dip = pulse(t,0,175,194,307)
    leap = pulse(t,220,420,508,685)
    impact = pulse(t,665,778,794,969)
    toss = pulse(t,820,1025,1065,1360)
    p.lift = track(t,(0,0),(192,-31),(250,-18),(314,33),(400,94),(500,119),
                   (600,89),(703,10),(783,-29),(973,0),(1130,-6),(1430,0))
    p.hips = .8*dip-3*leap+.8*impact
    p.bend = .6*dip-leap+.6*impact
    p.chest = 3*dip+2*leap+3*impact
    absorb = pulse(t,708,774,794,969)
    p.neck = 10*dip-5*leap+5*absorb-10*toss
    p.nod = 3*dip+3*leap+2*absorb-5*toss+3*pulse(t,1090,1260,1290,1510)
    # Present the smile above the tongue as the chest rises.
    p.nod -= 12*pulse(t,188,395,638,786)
    # Let the neck carry the chin high until the forefeet take the weight.
    carry = 10*pulse(t,530,703,709,762)
    p.neck -= carry
    p.nod += carry
    p.look = 9*leap+13*toss
    p.tilt = 6*leap-8*toss
    p.mouth = track(t,(cue['open'],1),(1625*7/39,0),(cue['apex'],-.25),
                    (cue['land'],0),(1040,-.08),(cue['close'],1))
    p.breath = .5*pulse(t,222,438,484,864)
    p.blink = .6*pulse(t,715,771,799,895)
    p.sweep = track(t,(0,0),(196,-8),(310,2),(476,28),(620,19),(810,-12),
                    (985,6),(1110,4),(1220,-4),(1390,2),(1560,0))
    p.spread = 3*dip+17*pulse(t,276,515,600,815)+10*impact+3*toss
    p.flick = -17*dip+29*leap-22*impact+22*toss
    p.wag = track(t,(130,0),(339,30),(575,-25),(741,19),(902,-12),(1090,21),(1340,-9),(1550,0))


def acting(p,name,t,end):
    """Anticipation, impact and recovery accents."""
    if name=='hurt':
        recoil = pulse(t,8,86,105,359)
        squash = pulse(t,3,118,148,460)
        relax = pulse(t,337,458,462,601)
        p.blink = pulse(t,21,78,180,347)
        p.lift = -33*squash
        p.hips = -5*recoil+2*squash
        p.bend = -3*recoil+2*relax
        p.neck = -26*recoil+7*relax
        p.nod = 10*squash+5*relax
        p.tilt = 11*recoil
        p.look = -6*recoil
        p.sweep = track(t,(3,0),(98,41),(147,38),(341,-5),(465,4),(595,0))
        p.spread = 4*squash+9*recoil
        p.flick = -24*recoil
    elif name=='evade':
        spring = pulse(t,125,237,265,385)
        dip = pulse(t,38,102,112,165)
        land = pulse(t,344,431,452,644)
        offset = pulse(t,127,200,493,686)
        p.side,p.back = 40*offset,130*offset
        p.lift = track(t,(45,0),(99,-23),(163,23),(232,111),(334,48),(423,-27),
                       (509,17),(581,57),(673,23),(737,-16),(857,0))
        p.hips = 1.8*dip-4*spring+1.4*land
        p.roll = 12*spring
        p.twist = 19*spring
        p.look = -7*dip+22*pulse(t,116,219,241,436)-6*land
        p.tilt = -8*spring+5*land
        p.neck = 5*dip-11*spring+7*land
        p.nod = 8*spring
        p.sweep = -7*dip+11*spring-13*land
        p.spread = 6*spring+6*land
        p.wag = -29*spring+19*land
        p.flick = 20*spring
        rebound = pulse(t,482,561,586,701)
        p.hips += 7*rebound
        p.neck -= 8*rebound
        p.sweep += 19*rebound
        p.flick += 14*rebound
        p.blink = .46*pulse(t,351,394,414,486)
    elif name=='guard':
        set_pulse = pulse(t,43,250,277,667)
        p.breath = .19*(1-cos(4*pi*t/end))
        p.lift = -22-3*set_pulse
        p.hips = 2.6+.55*set_pulse
        p.bend = 1.1
        p.chest = 5
        p.neck = 12+2*set_pulse
        p.nod = 9+2*set_pulse+1.2*p.breath
        p.sweep = 39+8*set_pulse
        p.spread = 4
        p.blink = .16+.035*set_pulse
        p.flick = -19-6*set_pulse
    elif name=='displaced':
        up = pulse(t,88,216,258,399)
        rock = pulse(t,273,411,448,567)
        land = pulse(t,447,555,564,736)
        p.lift = track(t,(46,0),(82,-9),(226,81),(355,8),(405,-24),(485,-12),(553,-21),(754,0))
        p.hips = -11*up-7*rock+3*land
        p.bend = -4*up-3*rock
        p.neck = -16*up+9*rock+7*land
        p.nod = 16*up-4*land
        p.look = -10*up+6*land
        p.sweep = track(t,(61,0),(175,-32),(279,-18),(431,18),(569,-11),(761,0))
        p.spread = 14*up+7*rock
        p.flick = 29*up-21*rock
        p.blink = .84*pulse(t,242,332,466,666)
    else:
        gestures(p,name,t)


def other_legs(name,t,p,hind,side,down):
    dt = 6 if side=='R' else -6
    if name=='evade':
        if t>435:
            w = pulse(t,459+dt,533,641,711+dt)
            air = (8,-7,8,-20,-4) if hind else (-19,-30,55,-5)
            return mix(down,air,w),None if w else 0
        w = pulse(t,109+dt,169,330,397+dt)
        air = (-17,16,-8,12,-9) if hind else (4,-64,76,-4)
    elif name=='displaced':
        if hind:
            w = pulse(t,84+dt,151,289,364+dt)
            skid = -18*pulse(t,223,354,365,479)
            if skid:
                hip = origins(p)[0]
                down = plant(True,hip,p.hips,skid,p.lift*.15)
            air = (-16,14,13,-12,-4)
        else:
            w = pulse(t,72+dt,162,440,529+dt)
            air = (-16,-23,52,-5)
    elif name in ('hurt','guard','held'):
        return down,0
    else:
        return gesture_legs(name,t,p,hind,side,down)
    sliding = name=='displaced' and hind and 354<=t<479
    return mix(down,air,w),None if w or sliding else 0


def gestures(p,name,t):
    if name=='held':
        pull = pulse(t,48,638,651,755)
        recoil = pulse(t,658,754,761,924)
        tremble = sin(2*pi*(t-791)/109)*pulse(t,756,890,1210,1472)
        dart = pulse(t,928,1008,1090,1268)
        p.lift = -15-13*pull+6.6*tremble-3*recoil
        p.hips = 2+7*pull
        p.bend = 1-17*pull
        p.chest = 3-26*pull
        p.neck = 2-14*pull+6*recoil
        p.nod = 2+21*pull+3*recoil
        p.look = 4+17*dart
        p.tilt = -2-3*pull
        p.spread = 4+7*pull+5*recoil
        p.sweep = -5*pull+15*recoil
        p.wag = -9-18*pull+28*recoil
        p.flick = -25+21*pull-8*recoil+4*tremble
    elif name=='act.light':
        draw = pulse(t,134,254,260,380)
        emit = pulse(t,277,380,414,609)
        p.lift = -10*draw-20*emit
        p.hips = -2*draw+3*emit
        p.bend = -draw+1.5*emit
        p.neck = -13*draw+14*emit
        p.nod = -4*draw+14*emit
        p.blink = pulse(t,118,189,215,284)
        p.look = 4*draw
        p.sweep = -8*draw+16*emit
        p.spread = 20*emit
        p.flick = 17*emit
        p.horn_glow = track(t,(182,0),(332,.24),(380,1),(449,.59),(700,0))
        p.fur_glow = 1+.39*pulse(t,316,391,410,633)
    elif name=='act.heavy':
        charge = pulse(t,147,457,490,620)
        stamp = pulse(t,503,634,665,963)
        echo = pulse(t,706,838,847,1098)
        p.lift = -19*charge-27*stamp
        p.hips = -16*charge+2.5*stamp
        p.bend = -18*charge+1.5*stamp
        p.chest = -6*charge+3*stamp
        p.neck = 15*charge+16*stamp-6*echo
        p.nod = 9*charge+14*stamp
        p.look = -6*charge
        p.blink = pulse(t,361,431,492,557)
        p.sweep = 12*charge+14*stamp+14*echo
        p.spread = 31*charge+13*stamp
        p.flick = 27*charge-24*stamp
        p.horn_glow = track(t,(157,0),(491,.72),(620,1),(666,1),(863,.34),(1100,0))
        p.horn_phase = pulse(t,160,620,634,1084)
        p.fur_glow = 1+1.44*pulse(t,544,620,665,1012)
    elif name=='faint':
        collapse = smooth((t-461)/489)
        sway = pulse(t,62,287,312,712)
        p.blink = track(t,(71,0),(368,.37),(474,.23),(788,1))
        p.look = 13*sway-6*pulse(t,345,548,552,821)
        p.tilt = 10*sway
        fall = smooth((t-666)/284)
        bounce = pulse(t,950,990,993,1035)
        p.roll = 8*fall
        p.lift = -33*collapse-7*sway
        p.hips = 2*collapse+5*fall
        p.bend = 31*collapse-10*fall
        p.chest = 19*collapse+5*fall-1.9*bounce
        p.neck = 30*collapse+6*sway
        p.nod = -25*collapse+5*sway
        p.flick = -32*collapse
        p.spread = 25*collapse
        p.sweep = 19*collapse
    else:
        signature(p,name,t)


def gesture_legs(name,t,p,hind,side,down):
    dt = 9 if side=='R' else -9
    if name=='faint':
        if hind:
            return down,0
        w = smooth((t-458+dt)/310)
        air = (track(t,(450,10),(624,18),(897,-30)), -98,
               track(t,(610,77),(807,54),(915,54)), track(t,(600,-6),(873,8),(950,8)))
        return mix(down,air,w),None if w else 0
    if name=='act.heavy' and not hind:
        w = pulse(t,144+dt,329,513,612+dt*.6)
        return lift_paws(down,(15,-66,92,-5),w)
    if name==EMPATHY and not hind:
        w = pulse(t,235+dt,566,1260,1591+dt)
        return lift_paws(down,(21,-85,61,0),w)
    return down,0


def lift_paws(down,up,w):
    # Roll off the toe before curling the wrists inward as the chest rises.
    a,b,c,d = mix(down,up,w)
    roll = w*(1-w)
    return (a-9*roll,b-10*roll,c-20*roll,d),None if w else 0


def signature(p,name,t):
    if name==EMPATHY:
        rise = pulse(t,208,744,1095,1605)
        sigh = pulse(t,850,1248,1298,1722)
        gather = pulse(t,88,218,234,430)
        p.lift = -13*gather-26*rise-3*sigh
        p.hips = 1.5*gather-15*rise
        p.bend = -16*rise+3*sigh
        p.chest = 2*rise
        p.neck = 17*rise+4*sigh
        p.nod = 20*rise+6*sigh
        p.tilt = 12*rise
        p.look = 8*rise
        p.blink = pulse(t,405,778,1075,1448)+.92*pulse(t,1450,1527,1553,1695)
        p.sweep = -5*gather+7*rise-6*sigh
        p.spread = track(t,(106,0),(648,3),(909,6),(1225,3),(1530,2),(1780,0))
        p.flick = 16*rise-8*sigh
        p.breath = .5*pulse(t,97,725,798,1600)
        p.fur_glow = 1+1.7*pulse(t,145,850,919,1695)
        p.horn_glow = .88*pulse(t,231,638,1233,1642)
        p.horn_phase = .115*pulse(t,138,225,1642,1739)
    elif name==TRANCE:
        lower = pulse(t,170,697,1700,2002)
        orbit = (t-700)*2*pi/1000
        amplitude = pulse(t,595,700,1700,1805)
        p.lift = -21*lower
        p.hips = 2.5*lower
        p.bend = lower
        p.chest = 5*lower
        p.neck = 12*lower
        p.nod = 5*lower+3.6*amplitude*sin(2*orbit)
        p.look = 17*lower+8.6*amplitude*sin(orbit)
        p.sweep = 23*lower
        p.spread = 25*pulse(t,203,862,1591,1961)
        p.flick = -16*lower
        p.horn_glow = pulse(t,246,700,1700,1967)
        p.horn_phase = (t-700)%500/500 if 700<=t<1700 else 0
    else:
        raise KeyError(name)

