"""Hypnopet's test skeleton and poses for the sculpt-stage body (sculpt-14 onward), for the deformation audit.

    python art/studio/blockout/hypnopet/rig_sculpt.py --out <skeleton.json>

Joints are placed by the orchestrator over side, front and top slices of the body against rabbit skeleton photos
(research/hypnopet/NOTES.md, hind-limb and forepaw sheets), and revised after the independent critic's audit of
audit-2 (2026-10-23):
- spine in the dorsal third of the trunk, the pelvis root inside the rump;
- hip in the upper rear of the haunch; femur forward and down to a knee at the haunch's front, near the belly;
  tibia back and down to a hock low at the back; the tarsus and metatarsals from the hock forward along the ground
  (no vertical "ankle" bone pivoting on the sole: a rabbit's metatarsals start at the hock);
- the head bone runs from the atlas to the snout so the muzzle and upper lip ride on the head, a skull bone to the
  crown, the jaw hinge behind the mouth corner (audit-2: the jaw carried the nose);
- forelimb: shoulder inside the chest, elbow tucked at the chest line, forearm down to the wrist;
- ear chain from a root on the side of the crown over the arch and down the blade's medial line, four bones (a
  lop ear: stiff root tube, one fold, a blade that bends along its length);
- a two-bone tail stub.
Poses keep planted feet planted by solving the leg angles with the same forward kinematics the rig test uses
(world-axis rotations about each bone's posed head, parents first), and stay inside LIMITS, which are set from the
rest pose's own joint angles and the reference ranges (stifle 54 to 132, hock 66 to 137, hip a 74 degree span).
Flexion signs in this rig: hip, shoulder and elbow flex with negative x; the knee flexes with positive x; the hock
flexes with negative x on the tarsus.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

# Body joints retain the sculpt-315 placements. The head, jaw, tongue and ear
# sections below are refitted to sculpt-654. The planted hock is held.
# The ball and toe follow a broad central toe, clear of the new intertoe slots.
# hind leg on sculpt-31's slices (audit-9 critic: the shin ran 5.6 cm in front of the shank through the air notch
# under the haunch): the knee at the front of the haunch; the hock at the bottom of the shank column (centered
# x 0.076, y 0.21 from z 0.07 to 0.12), where it meets the foot; the metatarsals forward along the foot (centered
# x 0.09 to 0.10 after warps-7 moved the feet in; warps-9 narrowed the foot about x 0.10)
# the knee 1 cm higher than the first placement, so the straight shin clears the tip of the air notch under the
# haunch by about 6 mm rather than 2 (audit-12 critic)
HIND = {'hip': [0.072, 0.175, 0.19765], 'knee': [0.08842, 0.118, 0.14844], 'hock': [0.077, 0.212, 0.075],
        'tarsus': [0.0845, 0.185, 0.045], 'ball': [0.123, 0.075, 0.028], 'toe': [0.123, 0.035, 0.027]}
# the paw and toe joints follow warps-8's shorter forepaw (y about -0.1 scaled by 0.85)
FORE = {'shoulder': [0.045, -0.11, 0.26], 'elbow': [0.05, -0.08, 0.185], 'wrist': [0.048, -0.095, 0.07],
        'paw': [0.05, -0.104, 0.035], 'toe': [0.052, -0.151, 0.025]}
# the toe bone ends inside the second toe: on the foot's midline it fell in the split between the middle toes
# (sculpt-27 toes; audit-6 found it outside the skin)
# the blade joints sit on its thickest line, found as the deepest inside point of each horizontal slice of the
# grid (re-measured on grid-skin-5f after warps-9's 15 degree rake and 3 degree swing): a lop ear is cupped, so a slice's centroid falls in the cup, outside the skin (audit-3)
# the root in the ear's root where it joins the crown (audit-9 critic: ear1 sat in the air notch under the arch),
# then the outer shoulder of the arch, along the root tube's center line (audit-12: 1.2 cm low, it pivoted the ear on
# the tube's lower front edge)
# Sculpt-654: deepest local blade sections, rather than the centroid of the cup.
EAR = [[0.073, -0.100, 0.526], [0.109, -0.061, 0.515], [0.1655, -0.091, 0.4205],
       [0.210, -0.038, 0.280], [0.217, 0.040, 0.1105]]


def bone(name, head, tail, parent=None, chain='core', mirror=False, connect=True):
    return {'name': name, 'head': list(head), 'tail': list(tail), 'parent': parent, 'chain': chain, 'mirror': mirror,
            'snap': {}, 'connect': connect and parent is not None}


def bones():
    H, F, E = HIND, FORE, EAR
    return [
        # the spine 1.5 cm higher than the first placement, about a quarter of the trunk's depth under the back
        # (audit-12: at 35 percent a back arch would over-compress the back)
        bone('pelvis', [0, 0.19, 0.25066], [0, 0.075, 0.25996]),
        bone('spine', [0, 0.075, 0.25996], [0, -0.05, 0.272], 'pelvis'),
        bone('chest', [0, -0.05, 0.272], [0, -0.085, 0.295], 'spine'),
        bone('neck', [0, -0.085, 0.295], [0, -0.12, 0.37], 'chest'),
        # A standard quarter-turn roll stabilizes the almost touching oral-roof
        # quads under the same world-axis poses, without moving either joint.
        dict(bone('head', [0, -0.12, 0.37], [0, -0.245, 0.400], 'neck'), rollDegrees=90),
        bone('skull', [0, -0.13, 0.40], [0, -0.13, 0.52], 'head', connect=False),
        # the back of the cranium (to y -0.05) is 5 to 8 cm behind the skull bone; without a core bone there the ear
        # chains owned it and creased it when the ears moved (audit-9)
        bone('occiput', [0, -0.12, 0.44], [0, -0.085, 0.4505], 'head', connect=False),
        # the jaw carries only what lies below the lip line: the gap's midline at the front, the mouth corner (kept
        # under the opening's roof, 0.375 to 0.381 there), then back along the cheek to below the hinge (sculpt-18
        # mouth; heat weights put jaw weight in the upper lip); the fade is 7 mm either side, so the mouth's back wall
        # stretches evenly when the jaw opens (audit-8: a 4 mm fade creased it into a ragged curtain); and nothing
        # below the chin and the top of the throat (audit-9: the jaw dragged the throat down to z 0.30 in a V crease).
        # The hinge sits higher and further back, behind and above the mouth corners (audit-9 critic); the tip in the
        # chin, under the deeper mouth of sculpt-37
        # (lines and tip moved by sculpt.py's lower-face map with the sculpt, sculpt-48)
        dict(bone('jaw', [0, -0.172, 0.385], [0, -0.2365, 0.3455], 'head', chain='jaw', connect=False),
             # The separator keeps the lower lip and tongue on the jaw and the upper lip on the head.
             weightBelow=[[-0.40, 0.360], [-0.255, 0.362], [-0.237, 0.370], [-0.226, 0.370], [-0.212, 0.370],
                          [-0.200, 0.367], [-0.150, 0.3604], [0.20, 0.355]],
             weightAbove=[[-0.40, 0.295], [-0.235, 0.312], [-0.200, 0.3278], [-0.160, 0.3428], [0.20, 0.35]],
             weightRamp=0.007, weightFloor=0.005),
        # Sculpt-292 tongue labels keep these weights off the upper lip and nose.
        dict(bone('tongue1', [0, -0.224, 0.350], [0, -0.237, 0.351],
                  'jaw', chain='jaw', connect=False), weightPart='tongue'),
        dict(bone('tongue2', [0, -0.237, 0.351], [0, -0.248, 0.351],
                  'tongue1', chain='jaw'), weightPart='tongue'),
        bone('thigh', H['hip'], H['knee'], 'pelvis', 'hind', True, connect=False),
        bone('shin', H['knee'], H['hock'], 'thigh', 'hind', True),
        bone('ankle', H['hock'], H['tarsus'], 'shin', 'hind', True),
        bone('foot', H['tarsus'], H['ball'], 'ankle', 'hind', True),
        bone('toes', H['ball'], H['toe'], 'foot', 'hind', True),
        bone('upperarm', F['shoulder'], F['elbow'], 'chest', 'fore', True, connect=False),
        bone('forearm', F['elbow'], F['wrist'], 'upperarm', 'fore', True),
        bone('hand', F['wrist'], F['paw'], 'forearm', 'fore', True),
        bone('paw', F['paw'], F['toe'], 'hand', 'fore', True),
        # Sculpt-292: tail root carried with the rump and the tip shortened inside the new nub.
        # The tail stub follows the shortened nub (center y 0.229, z 0.253), its
        # weight kept to the stub (audit-17: the chain sat in the stub's bottom third and its weight covered a 13 cm
        # patch of rump, the seam around the haunches)
        dict(bone('tail1', [0, 0.206, 0.24415], [0, 0.226, 0.251], 'pelvis', 'tail', connect=False),
             weightNear=[0, 0.229, 0.253, 0.018, 0.008]),
        dict(bone('tail2', [0, 0.226, 0.251], [0, 0.238, 0.253], 'tail1', 'tail'),
             weightNear=[0, 0.229, 0.253, 0.018, 0.008]),
        bone('ear1', E[0], E[1], 'skull', 'ear', True, connect=False),
        bone('ear2', E[1], E[2], 'ear1', 'ear', True),
        bone('ear3', E[2], E[3], 'ear2', 'ear', True),
        bone('ear4', E[3], E[4], 'ear3', 'ear', True),
    ]


def mirrored(bs):
    out = []
    for b in bs:
        if not b['mirror']:
            out.append(dict(b))
            continue
        for side, sx in (('L', 1), ('R', -1)):
            c = dict(b)
            c['name'] = f"{b['name']}_{side}"
            c['head'] = [sx*b['head'][0], *b['head'][1:]]
            c['tail'] = [sx*b['tail'][0], *b['tail'][1:]]
            if b['parent'] and any(o['name'] == b['parent'] and o['mirror'] for o in bs):
                c['parent'] = f"{b['parent']}_{side}"
            out.append(c)
    return out


def rot(axis, deg):
    k = np.asarray(axis, float)
    k = k/np.linalg.norm(k)
    a = math.radians(deg)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3)+math.sin(a)*K+(1-math.cos(a))*K@K


def fk(bs, steps, transforms=False):
    """Posed (head, tail) per bone, with the rig test's semantics: steps sorted by bone order, each a world-axis
    rotation about the bone's posed head (or a parent-frame axis 'px'), carried down to its descendants. With
    transforms, also each bone's (R, t), which carries a rest point rigidly with that bone."""
    names = [b['name'] for b in bs]
    kids = {n: [] for n in names}
    for b in bs:
        if b['parent']:
            kids[b['parent']].append(b['name'])
    R = {n: np.eye(3) for n in names}
    t = {n: np.zeros(3) for n in names}
    rest = {b['name']: (np.array(b['head'], float), np.array(b['tail'], float)) for b in bs}
    by = {b['name']: b for b in bs}

    def desc(n):
        out = [n]
        for c in kids[n]:
            out += desc(c)
        return out

    for name, axis, val in sorted(steps, key=lambda s: names.index(s[0])):
        h = R[name]@rest[name][0]+t[name]
        if axis == 'move':
            M, off = np.eye(3), np.asarray(val, float)
        else:
            a = np.array({'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis[-1]], float)
            if axis[0] == 'p' and by[name]['parent']:
                a = R[by[name]['parent']]@a
            M = rot(a, val)
            off = h-M@h
        for d in desc(name):
            R[d] = M@R[d]
            t[d] = M@t[d]+off
    out = {n: (R[n]@rest[n][0]+t[n], R[n]@rest[n][1]+t[n]) for n in names}
    return (out, {n: (R[n], t[n]) for n in names}) if transforms else out


def solve(bs, base, free, targets, x0=None):
    """Angles for the `free` (bone, axis) pairs that put each target bone's posed point (head or tail) on its goal,
    with `base` steps applied first. Least squares by a small Gauss-Newton loop."""
    x = np.zeros(len(free)) if x0 is None else np.asarray(x0, float)

    def resid(xv):
        p = fk(bs, base+[[b, a, float(v)] for (b, a), v in zip(free, xv)])
        return np.concatenate([p[n][0 if end == 'head' else 1]-np.asarray(g, float) for n, end, g in targets])
    for _ in range(60):
        r = resid(x)
        J = np.stack([(resid(x+np.eye(len(x))[i]*0.05)-r)/0.05 for i in range(len(x))], axis=1)
        dx = np.linalg.lstsq(J, -r, rcond=None)[0]
        x = x+np.clip(dx, -10, 10)
        if np.abs(dx).max() < 1e-4:
            break
    return [round(float(v), 2) for v in x], float(np.abs(resid(x)).max())


def joint_angle(a, b, c):
    u, v = np.asarray(a)-np.asarray(b), np.asarray(c)-np.asarray(b)
    return math.degrees(math.acos(np.clip(u@v/np.linalg.norm(u)/np.linalg.norm(v), -1, 1)))


def poses_and_limits():
    bs = mirrored(bones())
    rest = fk(bs, [])
    def plant_hind(s):
        # Flex the short tarsus 18 degrees about the fixed metatarsal root. The
        # hock lowers while the metatarsals and toes keep their rest frame.
        pivot = rest[f'foot_{s}'][0]
        hock = pivot+rot([1, 0, 0], -18)@(rest[f'ankle_{s}'][0]-pivot)
        return [(f'ankle_{s}', 'head', hock), (f'foot_{s}', 'head', pivot),
                (f'foot_{s}', 'tail', rest[f'foot_{s}'][1])]
    plant_fore = lambda s: [(f'hand_{s}', 'head', rest[f'hand_{s}'][0]), (f'paw_{s}', 'tail', rest[f'paw_{s}'][1])]  # noqa: E731
    report = {}
    # crouch: the body down 3.5 cm and back 2.5 cm, level, with all four feet planted, so the
    # elbows flex as the chest lowers (audit-9 critic: tipping the hips 10 degrees nose-up made a sit-back on locked
    # forelegs; tipping it nose-down took the shoulder past its limit)
    base = [['pelvis', 'move', [0, 0.025, -0.035]], ['neck', 'x', -3], ['tail1', 'x', -25], ['tail2', 'x', -15]]
    crouch = list(base)
    for s in ('L', 'R'):
        # The foot counter-rotates at the tarsus so the lowered hock cannot rock the sole.
        ang, err = solve(bs, crouch, [(f'{b}_{s}', 'x') for b in ('thigh', 'shin', 'ankle', 'foot')], plant_hind(s))
        crouch += [[f'{b}_{s}', 'x', a] for b, a in zip(('thigh', 'shin', 'ankle', 'foot'), ang)]
        report[f'crouch hind {s}'] = err
        ang, err = solve(bs, crouch, [(f'upperarm_{s}', 'x'), (f'forearm_{s}', 'x'), (f'hand_{s}', 'x')], plant_fore(s))
        crouch += [[f'upperarm_{s}', 'x', ang[0]], [f'forearm_{s}', 'x', ang[1]], [f'hand_{s}', 'x', ang[2]]]
        report[f'crouch fore {s}'] = err
    # stride: the stance legs stay on the ground: the left hind in mid-stance, the right fore trailing (solved like
    # the crouch: the toe 1 cm back with the wrist level); the swing legs are
    # posed freely, the right hind swinging forward folded and the left fore reaching forward with the elbow bent
    # the reaching forepaw hangs curled at the wrist (audit-9: bent up 25 degrees it showed its sole). The paw's angle
    # is the sum of shoulder, elbow and wrist, and the wrist curls with +x in this rig (audit-12: -20 bent it further
    # back, sole forward): -25 - 40 + 60 leaves the paw hanging level (80 folded it into the forearm, audit-13)
    stride = [['thigh_R', 'x', -25], ['shin_R', 'x', 24], ['ankle_R', 'x', -10],
              ['upperarm_L', 'x', -25], ['forearm_L', 'x', -40], ['hand_L', 'x', 60],
              ['tail1', 'z', 12], ['neck', 'x', 6]]
    goal = lambda b, end, d: (b, end, (rest[b][0 if end == 'head' else 1]+np.asarray(d, float)).tolist())  # noqa: E731
    # the left hind is in mid-stance, planted where it stands: a push-off that extends hip, knee and hock needs the
    # foot well behind the hip, which a single frame with the body still cannot give (audit-9: solving for a foot 4.5
    # to 13 cm back gave a flexed hock every time, and the hip past its limit)
    ang, err = solve(bs, stride, [('upperarm_R', 'x'), ('forearm_R', 'x'), ('hand_R', 'x')],
                     [goal('paw_R', 'tail', [0, 0.01, 0]), goal('hand_R', 'head', [0, 0.01, 0])])
    stride += [['upperarm_R', 'x', ang[0]], ['forearm_R', 'x', ang[1]], ['hand_R', 'x', ang[2]]]
    report['stride fore R'] = err
    poses = {
        'stride': stride,
        'crouch': crouch,
        # head turned and lifted, jaw a little wider (a laugh, not a yawn), the near ear lifted clear of the thigh it
        # swings toward (audit-4: it passed through the haunch) with its blade sagging back toward vertical along
        # its length (audit-9: posed only at the root, the blade stayed a rigid plank), the far ear held in a little
        # so it hangs rather than splaying out with the turn (audit-17: lifted 8 degrees it swung 5 cm out); no paw
        # raised on the turning side went through the muzzle in audit-3; the elbow fold is tested in extreme)
        'look': [['neck', 'z', 22], ['head', 'pz', 13], ['head', 'px', -12], ['jaw', 'x', 8],
                 ['ear1_L', 'y', -20], ['ear3_L', 'y', 4], ['ear4_L', 'y', 4], ['ear1_R', 'y', -4]],
        # the deepest folds the limits allow: the left knee and hip flexed with the foot lifted; the right forelimb
        # in a grooming tuck: the shoulder 30 degrees forward and a little out, the elbow folded 75, the wrist curled
        # 100 so the paw hangs below the forearm (net -5 degrees; audit-9: a palm forward read as a high five; audit-12:
        # the wrist sign was wrong; audit-17: a 45 degree shoulder and 85 degree elbow held the paw out pointing up,
        # with the elbow collapsing to a knife edge into the chest; audit-4 with the shoulder back: 236 faces through
        # the chest); the neck turned 50 degrees with most of it in the neck (a 32 and 18 split creased the throat in a
        # V where the head and neck weights meet), the near ear lifted off the shoulder and the far ear swung out so it
        # clears the tucked leg (a lop ear drapes over a leg; it never passes through it), the tail swung
        'extreme': [['thigh_L', 'x', -38], ['shin_L', 'x', 24], ['ankle_L', 'x', -12],
                    ['upperarm_R', 'x', -30], ['upperarm_R', 'y', 10], ['forearm_R', 'x', -75], ['hand_R', 'x', 100],
                    ['neck', 'z', 38], ['head', 'pz', 12], ['head', 'px', -18], ['jaw', 'x', 12],
                    ['ear1_L', 'y', -22], ['ear2_L', 'y', -10], ['ear3_L', 'y', 10], ['ear4_L', 'y', 8],
                    ['ear1_R', 'y', 18], ['ear2_R', 'y', 8], ['ear3_R', 'y', -10], ['ear4_R', 'y', -10],
                    ['tail1', 'z', 25], ['tail2', 'z', 18]],
        'mouth-closed': [['jaw', 'x', -12], ['tongue1', 'px', 10], ['tongue2', 'px', 0]],
        'mouth-open': [['jaw', 'x', 15]],
    }
    knee = joint_angle(HIND['hip'], HIND['knee'], HIND['hock'])
    hock = joint_angle(HIND['knee'], HIND['hock'], HIND['ball'])
    elbow = joint_angle(FORE['shoulder'], FORE['elbow'], FORE['wrist'])
    limits = {
        'thigh': {'x': [-40, 35], 'y': [-12, 12], 'z': [-12, 12],
                  'source': 'hip span about 74 deg (paca 44-118, est. for rabbit), split around the standing rest'},
        'shin': {'x': [round(knee-132), round(knee-54)],
                 'source': f'stifle 54-132 deg (paca); rest knee angle {knee:.0f}; +x flexes'},
        'ankle': {'x': [round(-(hock-40)), round(137-hock)],
                  'source': f'hock 66-137 deg in hopping (Hall et al. 2022), 40 allowed in a crouch; rest hock angle {hock:.0f}; -x flexes'},
        'foot': {'x': [-30, 30], 'source': 'est.'},
        'toes': {'x': [-30, 30], 'source': 'est.'},
        'upperarm': {'x': [-55, 35], 'y': [-12, 12], 'z': [-12, 12], 'source': 'est. from face washing and standing'},
        'forearm': {'x': [round(-(elbow-40)), round(180-elbow)],
                    'source': f'elbow folds to about 40 deg when face washing and straightens to 180; rest elbow angle {elbow:.0f}; -x flexes'},
        'hand': {'x': [-40, 100], 'source': 'est.: the carpus curls the paw under to about 100 degrees when a rabbit '
                 'tucks or grooms; extension kept to 40'},
        'neck': {'x': [-30, 30], 'z': [-45, 45], 'source': 'est.; turns past 45 are split onto the head'},
        'head': {'x': [-30, 25], 'z': [-30, 30], 'source': 'est.'},
        'jaw': {'x': [-15, 15], 'source': 'happy open mouth 15-25 deg total (dog photos); the rest is already open'},
        'tongue1': {'x': [0, 60], 'source': 'estimated soft tongue fold inside the oral cavity; not a skeletal range'},
        'tongue2': {'x': [-30, 60], 'source': 'estimated flexible tongue tip; bounded by oral clearance'},
        'skull': {'source': 'carries the crown; not posed'},
        'ear1': {'x': [-20, 20], 'y': [-25, 25], 'source': 'lop ear root: a short stiff tube'},
        'ear2': {'x': [-30, 30], 'y': [-30, 30], 'source': 'lop ear fold'},
        'ear3': {'x': [-40, 40], 'y': [-40, 40], 'source': 'lop ear blade'},
        'ear4': {'x': [-40, 40], 'y': [-40, 40], 'source': 'lop ear blade'},
        'tail1': {'x': [-30, 30], 'z': [-30, 30], 'source': 'mostly rigid stub (research/hypnopet tail)'},
        'tail2': {'x': [-25, 25], 'z': [-25, 25], 'source': 'mostly rigid stub'},
    }
    report['rest angles'] = {'knee': round(knee, 1), 'hock': round(hock, 1), 'elbow': round(elbow, 1)}
    return poses, limits, report


def root_weight_fields():
    """Keep local tail, elbow and ventral trunk ownership continuous."""
    fields = []
    # Head-family bones have the same pose. Consolidate their root skin so
    # surface diffusion can soften the new ear attachment against one parent.
    fields.append({'chain': ['skull', 'occiput'], 'parent': 'head',
                   'blend': [{'axis': 2, 'range': [.44, .48]}]})
    # Keep the nub's underside on the rump until its broad attachment begins to turn.
    fields.append({'chain': ['tail1', 'tail2'], 'parent': 'pelvis', 'root': 'tail1', 'preserveChain': True,
                   'blend': [{'axis': 0, 'absolute': True, 'range': [.06, .035]},
                             {'axis': 1, 'range': [.17, .195]}, {'axis': 2, 'range': [.20, .225]}],
                   'field': [{'axis': 1, 'range': [.202, .246]}]})
    for s in ('L', 'R'):
        fields.append({'chain': [f'{b}_{s}' for b in ('forearm', 'hand', 'paw')],
                       'parent': f'upperarm_{s}', 'root': f'forearm_{s}',
                       'blend': [{'axis': 2, 'range': [.09, .12]}, {'axis': 2, 'range': [.28, .25]},
                                 {'axis': 1, 'range': [-.03, -.065]}],
                       'field': [{'axis': 2, 'range': [.25, .10]}]})
        # Dense pair localization places the remaining extreme forelimb contacts
        # at the wrist, below the elbow field. Keep the planted sole outside it.
        fields.append({'chain': [f'hand_{s}', f'paw_{s}'], 'parent': f'forearm_{s}', 'root': f'hand_{s}',
                       'blend': [{'axis': 2, 'range': [.025, .045]}, {'axis': 2, 'range': [.14, .115]},
                                 {'axis': 1, 'range': [-.02, -.05]}],
                       'field': [{'axis': 2, 'range': [.12, .025]}]})
    # The ventral midline must follow the trunk, without stray forelimb influences.
    fields.append({'chain': [b['name'] for b in mirrored(bones()) if b['name'] != 'pelvis'],
                   'parent': 'pelvis',
                   'blend': [{'axis': 0, 'absolute': True, 'range': [.03, .012]},
                             {'axis': 1, 'range': [-.015, .005]}, {'axis': 1, 'range': [.05, .025]},
                             {'axis': 2, 'range': [.15, .17]}, {'axis': 2, 'range': [.205, .185]}]})
    return fields


def hanging_turn_ears(sign):
    """Drape the rear blade around the flank and the forward blade beside the chest.

    World-axis bends return the lower chain toward gravity after the head turns.
    Reflect x rotations evenly and y rotations oddly for the opposite turn.
    The crown attachment and the original binding remain unchanged.
    """
    bends = {'L': [(-.03, -25), (-10.98, -.08), (7.91, -18.22), (18.95, 22.27)],
             'R': [(9.86, 17.92), (25.48, 22.31), (4.03, -40), (-15.63, -10.77)]}
    return [[f'ear{i}_{side if sign == 1 else ("R" if side == "L" else "L")}', axis, value]
            for side, chain in bends.items() for i, (x, y) in enumerate(chain, 1)
            for axis, value in [('x', x), ('y', y*sign)]]


def skeleton():
    poses, limits, report = poses_and_limits()
    poses['look-blink'] = list(poses['look'])
    for side, sign in [('left', 1), ('right', -1)]:
        poses['head-turn-'+side] = [['neck', 'z', 45*sign], ['head', 'pz', 30*sign],
                                   ['head', 'px', -18],
                                   *hanging_turn_ears(sign)]
    return {'creature': 'hypnopet', 'source': 'rig_sculpt.py: sculpt-654 refit over skin sections, carrying the rump warp; rabbit '
            'skeleton reference, revised after the audit-2 critic', 'bones': bones(),
            'separate': {name: 'head' for name in ['eye-left', 'eye-right',
                'lid-upper-left', 'lid-upper-right', 'lid-lower-left', 'lid-lower-right']},
            'poses': poses, 'limits': limits,
            'blinkAmounts': {'look-blink': 1.0},
            'rigidHeadRegion': {'z': [.378, .395], 'y': [-.105, -.145], 'x': [.125, .095]},
            'jawWeightRegion': [[-.08, .08], [-.4, -.165], [.29, .415]],
            'jawWeightConfig': {'jawHalfWidth': .045, 'jawSideFade': .025, 'jawRamp': .028},
            'orbitalAuditBox': [[-.09, .09], [-.30, -.15], [.399, .48]],
            'facialPoses': facial_poses(),
            'skinning': 'dual-quaternion', 'solve': report, 'stanceOffsets': {'stride': {'fore_R': [0, 0.01, 0]}},
            'rootWeightFields': root_weight_fields(),
            'surfaceWeightSmoothing': [{'chain': ['thigh_L', 'thigh_R'], 'parent': 'pelvis',
                'box': [[-.15, .15], [.035, .27], [.155, .31]], 'fade': .025, 'iterations': 4000,
                'sideFade': {'width': .03, 'signs': {'thigh_L': 1, 'thigh_R': -1}}},
                {'chain': ['tail1', 'tail2'], 'parent': 'pelvis',
                 'box': [[-.045, .045], [.175, .265], [.205, .295]], 'fade': .012, 'iterations': 450},
                *[{'chain': [f'{b}_{s}' for b in ('forearm', 'hand', 'paw')], 'parent': f'upperarm_{s}',
                   'box': [[-.11, .11], [-.16, -.03], [.12, .255]], 'fade': .025, 'iterations': 500,
                   'sideFade': {'width': .03, 'signs': {f'{b}_{s}': (1 if s == 'L' else -1)
                                                        for b in ('forearm', 'hand', 'paw')}}}
                  for s in ('L', 'R')],
                *[{'chain': [f'hand_{s}', f'paw_{s}'], 'parent': f'forearm_{s}',
                   'box': [[.01, .10] if s == 'L' else [-.10, -.01], [-.155, -.04], [.025, .14]],
                   'fade': .02, 'iterations': 700}
                  for s in ('L', 'R')],
                *[{'chain': [f'ear{i}_{s}' for i in range(1, 5)], 'parent': 'head',
                   'box': [[.025, .165] if s == 'L' else [-.165, -.025], [-.165, -.005], [.47, .575]],
                   'fade': .025, 'iterations': 1200}
                  for s in ('L', 'R')]],
            'stanceContacts': {'stride': ['hind_L', 'fore_R'], 'crouch': ['hind_L', 'hind_R', 'fore_L', 'fore_R']},
            'weightAuditRegions': {'nose': {'part': 'nose'}, 'tongue': {'part': 'tongue'},
                'frontUpperLip': {'part': 'mouth', 'box': [[None, None], [None, -0.235], [0.378, 0.403]]}},
            'weightAuditFamilies': {'headFamily': ['head', 'skull', 'occiput'],
                                   'jawFamily': ['jaw', 'tongue1', 'tongue2'],
                                   'tongueChain': ['tongue1', 'tongue2']}}


def facial_poses():
    """Facial coverage only; the consuming game still owns acting and timing."""
    return {'standby-planning': {'mouth': 0., 'blink': 0., 'mouthTension': 0.},
            'closed-neutral-guard': {'mouth': 1., 'blink': 0., 'mouthTension': 0.},
            'tense-closed-brace': {'mouth': 1., 'blink': 0., 'mouthTension': 1.},
            'attack-signature-charge': {'mouth': 1., 'blink': .5, 'mouthTension': 0.},
            'attack-tense': {'mouth': 1., 'blink': .5, 'mouthTension': 1.},
            'hit-knockout': {'mouth': 1., 'blink': 1., 'mouthTension': 1.},
            'wide-open-cry-bite': {'mouth': -1., 'blink': 0.},
            'quarter-close': {'mouth': .25, 'blink': 0.},
            'half-close': {'mouth': .5, 'blink': 0.},
            'three-quarter-close': {'mouth': .75, 'blink': 0.}}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    sk = skeleton()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(sk, indent=1), encoding='utf-8')
    print('wrote', a.out, json.dumps(sk['solve']))
