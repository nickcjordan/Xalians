"""Render baked clip frames (akinza_clips.py) on the rig of record: clay or the fur of record, side and sprite views.

  run_blender.py clip_frames.py <log> -- <surface dir> <rig dir> <bake dir> <out dir> --clips idle,stalk
      [--look clay|fur] [--views side,sprite] [--size 720] [--sprite 192] [--samples 16]
      --box lo,hi --sprite-box lo,hi [--only 0,1] [--fur-checks] [--deep stalk:16]

Every frame's pose (bone rotations plus root move, legs already solved by the planted-feet IK) poses the skin
through rig_core (dual quaternions plus the corrective keys driven by that frame's swing angles), exactly as the
clay board and the crouch clips (motion_frames.py). Claws, eyes, nose and mouth follow their bones; with
--look fur the fur of record follows the skin (fur_bind). The root never moves, so there is no re-grounding.

Views, one fixed framing each for every frame of every clip:
  side    the clip's review camera (azimuth 90, elevation 3, as motion_frames.py), fitted to --box, square
          --size px;
  sprite  the look-dev `sprite` camera: side_left (azimuth 90, elevation 0) framed by lookdev.place_camera to
          --sprite-box (6 percent margin), --sprite px square;
  front, threequarter, back  (clip set batch 1 setup checks) the side view's fit to --box from azimuth 0, 45 or 180
          (elevation 3, 8 or 8), --size px square;
  crop_<name>  --crops name:azimuth:elevation:joint:half: a close clay view centred on that posed joint, half size in
          rig metres, --size px square.
Writes <out>/<clip>/<view>/NNNN.png and <out>/<clip>/frames.json (render seconds per frame and view).
--front-px N (batch 2 fix pass 3, a lying faint longer than the cell): the side, three-quarter and sprite views come out N
sprite pixels wider on the left (the side and three-quarter views N * size / sprite) at the same scale and ground line; the
front and back views and the crops are unchanged.

--fur-checks (fur look): per frame, the root error through fur_bind (each rebuilt root against its barycentric
point on the posed skin triangle, and against the nearest point of the posed skin surface), and the largest strand
length change; at frame 0 of the first clip and at each --deep clip:frame, the strands with a point more than
0.5 mm inside the posed skin (nearest surface point, signed by its normal). Writes <out>/fur-checks.json.

Sprites pass 1 (sprites-pass1-brief.md) adds two options that leave every pose untouched:
--alpha     film transparent, 8-bit RGBA PNG (Blender writes PNG alpha straight, not premultiplied);
--sockets   per frame, the asset contract's sockets projected into the sprite view, from the posed rig of that frame:
            ground (the floor point midway between the two planted ankles), head (the head bone's midpoint), eye_l and
            eye_r (the rig's eye centers on the head bone; +X is the creature's left, the near side), emitter (the
            front of the mouth: the midline skin vertex at the rig's mouth height that is farthest forward, posed),
            carry (midway between the two hand bones' midpoints); plus measuring points: the top of the head, jaw and
            ear skin (highest posed vertex whose strongest bone is head, jaw or an ear bone) and the head's column
            there, each ear's base and tip joints, and the posed skin's bounds. Coordinates are [u, v], the share of
            the sprite image from its top-left (v down), so they hold at any --sprite size. Writes
            <out>/<clip>/sockets.json. Also logs each frame's posing seconds (applySeconds).
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent/'surface'))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]/'pipeline/roster'))
import rig_core as rc  # noqa: E402
import akinza_clips as ac  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument('surface', type=Path)
p.add_argument('rig', type=Path)
p.add_argument('bake', type=Path)
p.add_argument('out', type=Path)
p.add_argument('--clips', default='idle,stalk')
p.add_argument('--look', choices=['clay', 'fur'], default='clay')
p.add_argument('--lighting', choices=['old', 'studio'], default='old')
p.add_argument('--exposure', type=float, default=None,
               help='absolute scene exposure override after the pinned studio adapter; default: keep the pinned exposure')
p.add_argument('--views', default='side,sprite')
p.add_argument('--size', type=int, default=720)
p.add_argument('--sprite', type=int, default=192)
p.add_argument('--front-px', type=int, default=0, help='batch 2 fix pass 3 (faint lies longer than the cell): widen the side, three-quarter '
               'and sprite frames by this many sprite pixels on the left (the front: Akinza faces left) at the same scale and ground '
               'line; the side and three-quarter views widen by front-px * size / sprite pixels. 0 leaves every frame as before')
p.add_argument('--samples', type=int, default=16)
p.add_argument('--box', required=True)
p.add_argument('--sprite-box', required=True)
p.add_argument('--only', default=None, help='clip:frame list (e.g. idle:0,stalk:16) to render only those frames')
p.add_argument('--fur-checks', action='store_true')
p.add_argument('--deep', default='stalk:16')
p.add_argument('--no-render', action='store_true', help='checks only')
p.add_argument('--seed', type=int, default=None, help='Cycles seed (fixed for every frame); default: keep the file\'s')
p.add_argument('--filter-width', type=float, default=None, help='Cycles pixel filter width (px); default: keep the file\'s')
p.add_argument('--variants', default=None, help='JSON list of {tag, samples, seed, filter_width, denoise}: every frame and view is '
               'rendered once per variant into <clip>/<view>-<tag>/ (render-setting tests)')
p.add_argument('--diag-frames', default=None, help='clip:frame list: classify the strands inside the skin there by the region '
               'their root is on and the region of skin they pass into (fur look, with --fur-checks)')
p.add_argument('--alpha', action='store_true', help='film transparent, straight-alpha 8-bit RGBA PNG')
p.add_argument('--sockets', action='store_true', help='per frame, the contract sockets in the sprite view: <out>/<clip>/sockets.json')
p.add_argument('--ground', action='store_true', help='clip set batch 2 (faint lies on the floor), fur look: per frame, how far the '
               'fur of record hangs below the floor (z = 0 in the rig): the lowest strand point and the strands with a point more '
               'than 1, 5 and 10 mm under it (the fur is not collided with the floor), into fur-checks.json')
p.add_argument('--crops', default=None, help='clay close views, name:azimuth:elevation:joint:half size (rig metres), comma separated; '
               'each renders as view crop_<name> at --size px')
p.add_argument('--tail-floor-squash', type=float, default=0., help='batch 2 faint fix pass 8, fur look (mm): the tail plumes rest on '
               'their fur (akinza_clipset_b2 lifts each tail until its fur envelope, the reach past the skin compressed by '
               'FAINT4 tail_fur_comp, meets the floor), and the fur, which is not collided, still reaches that share under it. Per '
               'frame, the points of strands rooted on the tail bones (tail_a/b/c, not the root) below this height over the floor '
               '(z = 0) are pressed up linearly, the band from the deepest tail fur point of the frame to this height mapped onto the '
               'floor to this height, so the tail fur ends on the floor; strands of every other region, every point above the band '
               'and every frame whose tail fur stays over the floor are untouched. 0 (default) leaves the fur as before')
a = p.parse_args(sys.argv[sys.argv.index('--')+1:])
if a.exposure is not None and (a.lighting != 'studio' or not math.isfinite(a.exposure)):
    p.error('--exposure requires --lighting studio and a finite value')
BOX_VIEWS = {'side': (90., 3.), 'front': (0., 3.), 'threequarter': (45., 8.), 'back': (180., 8.)}   # fitted to --box, square --size px
t0 = time.time()
R = a.rig
rig = json.loads((R/'rig.json').read_text())
J = json.loads((R/'joints.json').read_text())
s, off = rig['transform']['scale'], np.array(rig['transform']['offset'])
wt = np.load(R/'weights.npz')
idx = wt['idx'].astype(int)
w = np.round(wt['w'].astype(np.float64)*4096)/4096
w /= w.sum(1, keepdims=True)
KEYS = json.loads((R/'correctives.json').read_text())['keys']
cz = np.load(R/'correctives.npz')
DELTAS = {k['name']: (cz[k['name']+'__ids'], cz[k['name']+'__delta'].astype(np.float64)) for k in KEYS}
views = a.views.split(',')
clips = a.clips.split(',')
box = np.array([float(v) for v in a.box.split(',')])
sbox = np.array([float(v) for v in a.sprite_box.split(',')])
ONLY = None
if a.only:
    ONLY = {(x.split(':')[0], int(x.split(':')[1])) for x in a.only.split(',')}
DEEP = {(x.split(':')[0], int(x.split(':')[1])) for x in a.deep.split(',')} if a.deep else set()
DIAG = {(x.split(':')[0], int(x.split(':')[1])) for x in a.diag_frames.split(',')} if a.diag_frames else set()
VARIANTS = json.loads(a.variants) if a.variants else None

bpy.ops.wm.open_mainfile(filepath=str(a.surface/'surface.blend'))
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    if ob.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(ob)
skin = bpy.data.objects['akinza_continuous_construction']
fur = bpy.data.objects.get('Akinza fur')
if a.look == 'clay':
    import lookdev
    for o in list(bpy.data.objects):
        if o.type == 'CURVES' or 'ribbon' in o.name or o.name.startswith('catch light'):
            bpy.data.objects.remove(o, do_unlink=True)
    lookdev.setup_scene('CYCLES')
    sc.cycles.samples = a.samples
    for o in bpy.data.objects:
        if o.type == 'MESH':
            lookdev.apply_clay(o)
    for o in bpy.data.objects:
        if o.name == 'lookdev_ground':
            o.hide_render = True               # as motion_frames.py: the clay reads on the plain dark world
    lights = None
else:
    import lookdev
    import render_surface as render
    from eyeliner_styles import configured
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces = 64, 16, 48
    sc.cycles.transmission_bounces, sc.cycles.transparent_max_bounces = 48, 64
    sc.view_settings.view_transform = 'Standard'
    pals = json.loads((HERE.parent/'surface'/'akinza-palettes.json').read_text())
    render.apply_palette(pals['T7'], pals['T7'].get('skinFactor', pals['skinFactor']))
    configured(None)
    render.setup_world(sc)
    lights = render.make_rig()
    for o in bpy.data.objects:
        if o.type == 'CURVES' and o is not fur:
            o.hide_render = True
if a.seed is not None:
    sc.cycles.seed = a.seed
    sc.cycles.use_animated_seed = False
if a.filter_width is not None:
    sc.cycles.filter_width = a.filter_width
CYCLES = {k: getattr(sc.cycles, k, None) for k in ('samples', 'seed', 'use_animated_seed', 'use_denoising', 'denoiser',
                                                     'denoising_input_passes', 'denoising_prefilter', 'denoising_quality',
                                                     'use_adaptive_sampling', 'adaptive_threshold', 'filter_width', 'filter_type')}
CYCLES = {k: (v if isinstance(v, (int, float, bool, str, type(None))) else str(v)) for k, v in CYCLES.items()}
print('cycles settings', CYCLES, 'frame', sc.frame_current, flush=True)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
if a.alpha:
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.image_settings.color_depth = '8'
cam = bpy.data.objects.new('clip camera', bpy.data.cameras.new('clip camera'))
sc.collection.objects.link(cam)
sc.camera = cam


def world_co(o):
    c = np.empty(len(o.data.vertices)*3, np.float32)
    o.data.vertices.foreach_get('co', c)
    m = np.array(o.matrix_world)
    return c.reshape(-1, 3).astype(np.float64)@m[:3, :3].T+m[:3, 3]


def set_world_co(o, X):
    mi = np.linalg.inv(np.array(o.matrix_world))
    o.data.vertices.foreach_set('co', (X@mi[:3, :3].T+mi[:3, 3]).astype(np.float32).ravel())
    o.data.update()


skin_rest = world_co(skin)
others = {o.name: world_co(o) for o in bpy.data.objects if o.type == 'MESH' and o is not skin}
skin.data.calc_loop_triangles()
tri = np.empty(len(skin.data.loop_triangles)*3, np.int32)
skin.data.loop_triangles.foreach_get('vertices', tri)
tri = tri.reshape(-1, 3)
binding = None
if a.look == 'fur':
    import fur_bind
    binding = fur_bind.bind(skin_rest, tri, fur)
    offs = np.empty(len(fur.data.curves)+1, np.int32)
    fur.data.curve_offset_data.foreach_get('value', offs)
    root_ix = offs[:-1]
    rest_len = None
    print('fur bound', len(root_ix), round(time.time()-t0), flush=True)
to_m = lambda X: s*(X-off)
from_m = lambda X: X/s+off
REST_M = to_m(skin_rest)
STUDIO = None
if a.lighting == 'studio':
    if a.look != 'fur':
        raise ValueError('The studio adapter is calibrated for the fur path')
    import atlas_studio
    STUDIO = dict(centerMeters=((REST_M.min(0)+REST_M.max(0))/2).tolist(),
                  ground=atlas_studio.ground(s, off))
SHAPES = ac.load_shapes(a.bake)          # pass 2: the breath key, driven by each frame's shapes['breath']
SQUASH = None
if a.tail_floor_squash > 0 and binding is not None:
    _names = rc.ANIM_NAMES
    _rb = np.array([_names[b] for b in idx[:, 0][binding['Tr'][:, 0]]])        # each strand's root bone (its root vertex's strongest)
    _tail = np.array([n.startswith(('tail_a', 'tail_b', 'tail_c')) for n in _rb])
    SQUASH = dict(points=np.flatnonzero(_tail[binding['curve_of']]), band=a.tail_floor_squash/1000)
    print('tail floor squash', a.tail_floor_squash, 'mm on', int(_tail.sum()), 'strands', len(SQUASH['points']), 'points', flush=True)


def squash_tail_fur(pts):
    """Fix pass 8: the tail strands' points under the band height pressed up so the deepest lands on the floor (see
    --tail-floor-squash). Returns the points and the depth pressed out (rig metres, 0 when nothing is under the floor)."""
    h = SQUASH['band']
    ix = SQUASH['points']
    z = s*(pts[ix, 2]-off[2])                                  # rig metres over the floor
    d = max(0., -float(z.min()))
    if d == 0.:
        return pts, 0.
    lo = z < h
    out = pts.copy()
    out[ix[lo], 2] = h*(z[lo]+d)/(h+d)/s+off[2]               # [-d, h] onto [0, h]
    return out, d


# batch 2 faint fix pass 6: the hind claws follow the toe-curl keys (toe_corrective.py turns the toes up about the toe joint's X
# axis; a claw on the foot bone stayed put and went 10 to 19 mm into the floor). The keys weigh zero in every other clip, so
# their claws are placed exactly as before. A frame may also carry `claws` (side -> degrees): the claws retracted further about the
# toe joint (faint: the foot rolled onto its toe pads pushed them into the floor); no other clip's frames carry it
TOE = json.loads((R/'toe-corrective.json').read_text())['params'] if (R/'toe-corrective.json').exists() else None


def toe_turned(X, vals, side, extra=0.):
    """Rest-space points of a hind claw turned up with the toes by the toe keys' share of their angle, plus the frame's own
    retraction (`extra`, a faint frame's `claws`); unchanged when both are off."""
    if TOE is None:
        return X
    ang = float(TOE['angle'])*(vals.get(f'toe_curl.{side}', 0.)+float(TOE['mid_share'])*vals.get(f'toe_curl_mid.{side}', 0.))+extra
    if ang <= 0:
        return X
    j = np.array(J[f'toe.{side}'])
    c, sn = math.cos(math.radians(-ang)), math.sin(math.radians(-ang))
    Rx = np.array([[1., 0., 0.], [0., c, -sn], [0., sn, c]])
    return (X-j)@Rx.T+j


def strand_lengths(pts):
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    seg[offs[1:-1]-1] = 0                     # no segment between one strand's tip and the next strand's root
    return np.add.reduceat(np.r_[seg, 0.], offs[:-1])


def frame_camera(view):
    if view.startswith('crop_'):
        return crop_camera(view)
    if view in BOX_VIEWS:
        az, el = BOX_VIEWS[view]
        lo, hi = box[:3], box[3:]
        center = (lo+hi)/2
        ar, er = math.radians(az), math.radians(el)
        d = Vector((math.sin(ar)*math.cos(er), -math.cos(ar)*math.cos(er), math.sin(er)))
        c = Vector(tuple(center))
        cam.location = c+d*10
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.view_layer.update()
        inv = cam.matrix_world.inverted()
        xs, ys = [], []
        for k in range(8):
            q = inv@Vector((hi[0] if k & 1 else lo[0], hi[1] if k & 2 else lo[1], hi[2] if k & 4 else lo[2]))
            xs.append(q.x)
            ys.append(q.y)
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = max(max(xs)-min(xs), max(ys)-min(ys))*1.08
        size = a.size
    else:
        import lookdev
        az, el = lookdev.CAMERAS['side_left']
        lo, hi = sbox[:3], sbox[3:]
        c = Vector(tuple((lo+hi)/2))
        lc = lookdev.place_camera('lookdev_cam_sprite', (Vector(tuple(lo)), Vector(tuple(hi))), az, el)
        cam.location, cam.rotation_euler = lc.location.copy(), lc.rotation_euler.copy()
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = lc.data.ortho_scale
        xs = ys = None
        size = a.sprite
    cam.data.clip_end = 100
    sc.camera = cam
    sc.render.resolution_x = sc.render.resolution_y = size
    if a.look == 'fur':
        sh = (cam.data.shift_x, cam.data.shift_y)
        loc, rot_e, osc = cam.location.copy(), cam.rotation_euler.copy(), cam.data.ortho_scale
        render.place(cam, lights, (az, el, c, osc, size, size))
        cam.location, cam.rotation_euler = loc, rot_e            # place() aims at c; keep the framing's own aim
    if view in BOX_VIEWS:
        cam.data.shift_x = (max(xs)+min(xs))/2/cam.data.ortho_scale
        cam.data.shift_y = (max(ys)+min(ys))/2/cam.data.ortho_scale
    else:
        lc = bpy.data.objects['lookdev_cam_sprite']
        cam.data.shift_x, cam.data.shift_y = lc.data.shift_x, lc.data.shift_y
    if a.front_px and view in ('side', 'sprite', 'threequarter'):
        # the frame widened on the left by `extra` pixels at the same pixels per metre and the same ground line: the
        # orthographic scale spans the (now larger) width, the shifts are in units of it, and the frame's centre moves
        # left by half the extra width
        extra = int(round(a.front_px*size/a.sprite))
        o0 = cam.data.ortho_scale
        o1 = o0*(size+extra)/size
        sx, sy = cam.data.shift_x*o0, cam.data.shift_y*o0
        cam.data.sensor_fit = 'AUTO'
        cam.data.ortho_scale = o1
        cam.data.shift_x = (sx-extra/2*o0/size)/o1
        cam.data.shift_y = sy/o1
        sc.render.resolution_x = size+extra
    bpy.context.view_layer.update()


CROPS = {}
for _c in (a.crops.split(',') if a.crops else []):
    _n, _az, _el, _j, _h = _c.split(':')
    CROPS['crop_'+_n] = (float(_az), float(_el), _j, float(_h))
    if 'crop_'+_n not in views:
        views.append('crop_'+_n)


def crop_camera(view):
    """A close square view on a posed joint: azimuth and elevation as the look-dev cameras, half size in rig metres. With the
    fur look the slice's three lights are placed for this camera as for the box views (render_surface.place), so a close
    view is lit as the full views are."""
    az, el, jn, half = CROPS[view]
    b = next(b for b, _, h, t in rc.ANIM_BONES if h == jn or t == jn)
    Rb, tb = LAST['T'][b]
    c = Vector(tuple(from_m(Rb@np.array(J[jn], float)+tb)))
    ar, er = math.radians(az), math.radians(el)
    d = Vector((math.sin(ar)*math.cos(er), -math.cos(ar)*math.cos(er), math.sin(er)))
    cam.location = c+d*10
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2*half/s
    cam.data.shift_x = cam.data.shift_y = 0.
    cam.data.clip_end = 100
    sc.camera = cam
    if a.look == 'fur':
        loc, rot_e = cam.location.copy(), cam.rotation_euler.copy()
        render.place(cam, lights, (az, el, c, cam.data.ortho_scale, a.size, a.size))
        cam.location, cam.rotation_euler = loc, rot_e
    sc.render.resolution_x = sc.render.resolution_y = a.size
    bpy.context.view_layer.update()


fur_rows = []


def region_of_bone(b):
    if b.startswith('tail'):
        return 'tail_root' if b == 'tail_root' else 'tail_'+b[5]
    base = rc.base_of(b)
    if base in ('thigh', 'glute', 'hip'):
        return 'thigh_'+b[-1]
    if base in ('shin', 'foot'):
        return 'lower_leg'
    if base in ('pelvis', 'root'):
        return 'pelvis'
    # (clip set batch 1 fur check: the arms, paws, head and ears apart, so fur through an arm or a paw in front of the face
    # can be read; the slice's own rows lumped them as other)
    if base in ('upperarm', 'forearm', 'clavicle'):
        return 'arm_'+b[-1]
    if base == 'hand':
        return 'paw_'+b[-1]
    if base in ('head', 'jaw', 'neck'):
        return 'head'
    if b.startswith('ear_'):
        return 'ear'
    if base in ('chest', 'spine'):
        return 'chest'
    return 'other'


DOM = idx[:, 0]                      # each skin vertex's strongest bone


def inside_strands(Px, pts, classify=False):
    bvh = BVHTree.FromPolygons(Px.tolist(), tri.tolist(), all_triangles=True)
    keep = np.ones(len(pts), bool)
    keep[root_ix] = False
    bad = np.zeros(len(pts), bool)
    hit_tri = np.full(len(pts), -1, np.int64)
    for i in np.flatnonzero(keep):
        q = Vector(pts[i])
        loc, nrm, k, dist = bvh.find_nearest(q, .05)
        if loc is not None and (q-loc).dot(nrm) < -.0005/s:
            bad[i] = True
            hit_tri[i] = k
    curve_of = binding['curve_of']
    out = [int(len(np.unique(curve_of[bad]))), int(bad.sum())]
    if classify:
        names = rc.ANIM_NAMES
        root_reg = np.array([region_of_bone(names[b]) for b in DOM[binding['Tr'][:, 0]]])
        hits = np.flatnonzero(bad)
        hit_reg = np.array([region_of_bone(names[DOM[tri[k, 0]]]) for k in hit_tri[hits]])
        pairs = {}
        for c, (r1, r2) in zip(curve_of[hits], zip(root_reg[curve_of[hits]], hit_reg)):
            pairs.setdefault(f'{r1} -> {r2}', set()).add(int(c))
        out.append({k: len(v) for k, v in sorted(pairs.items(), key=lambda kv: -len(kv[1]))})
        # strands rooted on the tail roots and bases, and how many of them have any point inside other skin
        tail_base = np.isin(root_reg, ['tail_root'])|np.isin(np.array([names[b] for b in DOM[binding['Tr'][:, 0]]]), ['tail_a1', 'tail_b1', 'tail_c1'])
        out.append(dict(tail_base_strands=int(tail_base.sum()),
                        tail_base_strands_inside=int(len(set(curve_of[hits]) & set(np.flatnonzero(tail_base).tolist())))))
    return out


LAST = {}
GROUND_ROWS = []


def apply(fr, clip):
    global rest_len
    pose, lift = fr['pose'], fr['lift']
    Pm, _, vals = rc.posed_skin(ac.apply_shapes(REST_M, fr, SHAPES), idx, w, J, pose, lift, KEYS, DELTAS)
    Px = from_m(Pm)
    set_world_co(skin, Px)
    T = rc.bone_transforms(J, pose, bones=rc.ANIM_BONES, root_translate=tuple(rc.lift_vec(lift)))
    LAST.update(Px=Px, T=T)
    for o in bpy.data.objects:
        if o.type != 'MESH' or o is skin or o.name not in others:
            continue
        nm = o.name.lower()
        side = 'L' if '+1' in nm else 'R'
        bone = f'hand.{side}' if 'fore claw' in nm else f'foot.{side}' if 'hind claw' in nm else 'head'
        Rb, tb = T[bone]
        Xm = to_m(others[o.name])
        if 'hind claw' in nm:
            Xm = toe_turned(Xm, vals, side, float(fr.get('claws', {}).get(side, 0.)))
        set_world_co(o, from_m(Xm@Rb.T+tb))
    if binding is not None:
        pts = fur_bind.rebuild(binding, Px)
        if SQUASH is not None:
            pts, dq = squash_tail_fur(pts)
            print('tail floor squash', clip, fr['frame'], 'deepest tail fur', round(dq*1000, 2), 'mm pressed onto the floor', flush=True)
        fur_bind.write(binding, pts)
        if a.ground:
            # Ground evidence is available without the expensive skin-intersection audit.
            pm = to_m(pts)
            names = np.array([rc.ANIM_NAMES[b] for b in idx[:, 0][binding['Tr'][:, 0]]])
            row = dict(clip=clip, frame=fr['frame'], fur_lowest_mm=float(pm[:, 2].min()*1000), tails={})
            for tail in ('tail_a', 'tail_b', 'tail_c'):
                mask = np.array([n.startswith(tail) for n in names])[binding['curve_of']]
                tp = pts[mask]
                row['tails'][tail] = dict(lowest_mm=float(to_m(tp)[:, 2].min()*1000),
                                         points_under_floor=int(np.sum(to_m(tp)[:, 2] < -1e-7)))
            LAST['fur_points'] = pts
            GROUND_ROWS.append(row)
        if a.fur_checks:
            t1 = time.time()
            Tr, Bc = binding['Tr'], binding['B']
            anchor = (Bc[:, :, None]*Px[Tr]).sum(1)
            err = np.linalg.norm(pts[root_ix]-anchor, axis=1)*s*1000
            bvh = BVHTree.FromPolygons(Px.tolist(), tri.tolist(), all_triangles=True)
            surf = np.array([bvh.find_nearest(Vector(r))[3] for r in pts[root_ix]])*s*1000
            L = strand_lengths(pts)
            if rest_len is None:
                rest_len = strand_lengths(binding['rest'])
            live = rest_len > 1e-6                # culled strands of the fur of record are zero length
            dl = np.abs(L[live]/rest_len[live]-1)*100
            row = dict(clip=clip, frame=fr['frame'], root_error_max_mm=round(float(err.max()), 4),
                       root_to_surface_max_mm=round(float(surf.max()), 4), root_to_surface_p99_mm=round(float(np.quantile(surf, .99)), 4),
                       length_change_max_pct=round(float(dl.max()), 4), nonfinite=int((~np.isfinite(pts)).sum()))
            if (clip, fr['frame']) in DIAG:
                row['strands_inside_skin'], row['points_inside_skin'], row['inside_by_region'], row['tail_base'] = \
                    inside_strands(Px, pts, classify=True)
            elif (clip, fr['frame']) in DEEP or (clip == clips[0] and fr['frame'] == 0):
                row['strands_inside_skin'], row['points_inside_skin'] = inside_strands(Px, pts)
            if a.ground:
                zm = to_m(pts)[:, 2]
                low = np.minimum.reduceat(zm, offs[:-1])           # each strand's lowest point (rig metres)
                row['fur_lowest_mm'] = round(float(zm.min())*1000, 2)
                row['strands_under_floor'] = {f'{k}mm': int(np.sum(low < -k/1000)) for k in (1, 5, 10)}
                row['skin_lowest_mm'] = round(float(to_m(Px)[:, 2].min())*1000, 2)
            row['seconds'] = round(time.time()-t1, 1)
            fur_rows.append(row)
            print('fur check', row, flush=True)
    bpy.context.view_layer.update()
    return vals


# ---------------------------------------------------------------- sockets (--sockets)
MOUTH_V = None
HEAD_SET = None
if a.sockets:
    mz = float(rig['mouthZ'])
    band = np.flatnonzero((np.abs(skin_rest[:, 0]) < .006) & (np.abs(skin_rest[:, 2]-mz) < .006))
    MOUTH_V = int(band[np.argmin(skin_rest[band, 1])])            # the creature faces -Y: the most forward lip point
    names = rc.ANIM_NAMES
    HEAD_SET = np.flatnonzero(np.array([names[b] in ('head', 'jaw') or names[b].startswith('ear_') for b in range(len(names))])[DOM])
    EYES = {('eye_l' if c[0] > 0 else 'eye_r'): to_m(np.asarray(c, float)) for c in rig['eyeCentres']}
    print('sockets: mouth vertex', MOUTH_V, skin_rest[MOUTH_V].round(4).tolist(), 'head and ear vertices', len(HEAD_SET), flush=True)


def project(X):
    """World points -> normalized top-left coordinates of the actual rectangular image."""
    from atlas_projection import project as ortho_project
    return ortho_project(sc, cam, X)


def socket_row(fr):
    from bpy_extras.object_utils import world_to_camera_view
    Px, T = LAST['Px'], LAST['T']

    def carried(bone, p_m):
        R, t = T[bone]
        return from_m(R@np.asarray(p_m, float)+t)

    def mid(j0, j1):
        return (np.asarray(J[j0], float)+np.asarray(J[j1], float))/2
    g = (carried('foot.L', J['ankle.L'])+carried('foot.R', J['ankle.R']))/2
    g[2] = rc.FLOOR_Z
    pts = dict(ground=g, head=carried('head', mid('head_base', 'head_top')),
               eye_l=carried('head', EYES['eye_l']), eye_r=carried('head', EYES['eye_r']), emitter=Px[MOUTH_V],
               carry=(carried('hand.L', mid('wrist.L', 'fingertip.L'))+carried('hand.R', mid('wrist.R', 'fingertip.R')))/2)
    aux = {}
    for sd in ('L', 'R'):
        aux[f'ear_base_{sd}'] = carried(f'ear_1.{sd}', J[f'ear0.{sd}'])
        aux[f'ear_tip_{sd}'] = carried(f'ear_4.{sd}', J[f'ear4.{sd}'])
    names = list(pts)+list(aux)
    uv = project(np.array([pts[k] for k in pts]+[aux[k] for k in aux]))
    # the numpy projection against Blender's own, on the head point
    ref = world_to_camera_view(sc, cam, Vector(tuple(pts['head'])))
    assert abs(ref.x-uv[1, 0]) < 1e-5 and abs((1-ref.y)-uv[1, 1]) < 1e-5, (tuple(ref), uv[1])
    hv = project(Px[HEAD_SET])
    top = int(np.argmin(hv[:, 1]))
    allv = project(Px)
    row = dict(frame=fr['frame'], uv={k: [round(float(x), 6) for x in uv[i]] for i, k in enumerate(names) if k in pts},
               aux={k: [round(float(x), 6) for x in uv[i]] for i, k in enumerate(names) if k in aux})
    row['aux']['head_ear_top'] = [round(float(x), 6) for x in hv[top]]
    row['aux']['skin_bounds'] = [round(float(x), 6) for x in (*allv.min(0), *allv.max(0))]
    return row


log = dict(look=a.look, views=views, size=a.size, sprite=a.sprite, samples=a.samples, box=box.tolist(), spriteBox=sbox.tolist(),
           cycles=CYCLES if a.look == 'fur' or a.seed is not None else None, variants=VARIANTS, alpha=a.alpha, renderSeconds={},
           applySeconds={}, lighting=a.lighting, studio=STUDIO, lightViews={})
for clip in clips:
    frames = json.loads((a.bake/clip/'poses.json').read_text())
    if clip == 'idle':
        frames = [f for f in frames if f['frame'] < 90]          # frame 90 is the seam copy of frame 0
    for v in views:
        (a.out/clip/v).mkdir(parents=True, exist_ok=True)
    sock_rows = []
    for fr in frames:
        if ONLY is not None and (clip, fr['frame']) not in ONLY:
            continue
        t1 = time.time()
        apply(fr, clip)
        log['applySeconds'].setdefault(clip, []).append(round(time.time()-t1, 2))
        if a.sockets:
            frame_camera('sprite')
            sock_rows.append(socket_row(fr))
            (a.out/clip).mkdir(parents=True, exist_ok=True)
            (a.out/clip/'sockets.json').write_text(json.dumps(dict(sprite=a.sprite, imageSize=[sc.render.resolution_x, sc.render.resolution_y], spriteBox=sbox.tolist(), rows=sock_rows), indent=0))
        if a.no_render:
            continue
        for v in views:
            frame_camera(v)
            if STUDIO is not None:
                log['lightViews'][v] = atlas_studio.apply(sc, STUDIO['centerMeters'], s, off)
                if a.exposure is not None:
                    sc.view_settings.exposure = a.exposure
                    log['lightViews'][v]['exposureOverride'] = a.exposure
                    log['lightViews'][v]['effectiveView']['exposure'] = sc.view_settings.exposure
            if a.ground and binding is not None:
                # Project the actual tail envelope and the floor at those same depths.
                pts = LAST['fur_points']
                if SQUASH is not None:
                    pts = pts[SQUASH['points']]
                floor = pts.copy()
                floor[:, 2] = off[2]
                mi = np.array(cam.matrix_world.inverted())
                vf = cam.data.view_frame(scene=sc)
                y0, y1 = min(p.y for p in vf), max(p.y for p in vf)
                height = sc.render.resolution_y
                x0, x1 = min(p.x for p in vf), max(p.x for p in vf)
                pix_x = (pts@mi[:3, :3].T+mi[:3, 3])[:, 0]
                pix_x = (pix_x-x0)/(x1-x0)*sc.render.resolution_x
                pix_y = lambda x: (y1-(x@mi[:3, :3].T+mi[:3, 3])[:, 1])/(y1-y0)*height
                tail_y, floor_y = pix_y(pts), pix_y(floor)
                GROUND_ROWS[-1].setdefault('views', {})[v] = dict(
                    tail_x_range=[float(pix_x.min()), float(pix_x.max())],
                    tail_envelope_low_y=float(tail_y.max()),
                    floor_at_lowest_tail_pixel_y=float(floor_y[int(np.argmax(tail_y))]),
                    floor_y_range=[float(floor_y.min()), float(floor_y.max())])
            for var in (VARIANTS or [None]):
                tag = v
                if var is not None:
                    tag = f"{v}-{var['tag']}"
                    sc.cycles.samples = var.get('samples', a.samples)
                    if 'seed' in var:
                        sc.cycles.seed = var['seed']
                        sc.cycles.use_animated_seed = False
                    if 'filter_width' in var:
                        sc.cycles.filter_width = var['filter_width']
                    if 'denoise' in var:
                        sc.cycles.use_denoising = bool(var['denoise'])
                    (a.out/clip/tag).mkdir(parents=True, exist_ok=True)
                t1 = time.time()
                sc.render.filepath = str(a.out/clip/tag/f"{fr['frame']:04d}.png")
                bpy.ops.render.render(write_still=True)
                log['renderSeconds'].setdefault(f'{clip}/{tag}', []).append(round(time.time()-t1, 2))
        print('frame', clip, fr['frame'], {k: v[-1] for k, v in log['renderSeconds'].items()}, round(time.time()-t0), flush=True)
log['seconds'] = round(time.time()-t0)
a.out.mkdir(parents=True, exist_ok=True)
(a.out/f'frames-{a.look}.json').write_text(json.dumps(log, indent=1))
if fur_rows:
    (a.out/'fur-checks.json').write_text(json.dumps(fur_rows, indent=1))
if GROUND_ROWS:
    (a.out/'ground-proof.json').write_text(json.dumps(GROUND_ROWS, indent=1))
print('CLIP_FRAMES_DONE', log['seconds'])
