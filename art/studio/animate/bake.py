"""Use runner.py blender. Sample action channels directly, then evaluate the saved rig."""
import argparse
import ctypes as ct
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import bpy
import numpy as np
from mathutils import Euler, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from animate import hypnopet_clips as clips
from readiness.hypnopet_actions import breath_pose


def prepare(rig):
    anim = rig.animation_data_create()
    previous = anim.action
    anim.action = None
    if previous and previous.name=='Hypnopet calm breathing idle':
        bpy.data.actions.remove(previous)
    for n in ['fur_glow','horn_glow','horn_phase']:
        if n not in rig:
            rig[n] = float(n=='fur_glow')
    from animate.rig_bridge import install
    install(rig)
    for pb in rig.pose.bones:
        if pb.name not in ('spine','chest','jaw'):
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion.identity()
        pb.location = (0,0,0)


def channels(rig,p):
    for name,value in p['controls'].items():
        yield '["'+name+'"]', (value,)
    breath = breath_pose(p['controls']['breath'])
    for name,xyz in p['angles'].items():
        pb = rig.pose.bones[name]
        if name in ('spine','chest'):
            angle = math.radians(xyz[0])
            if name=='chest':
                # The pelvis rolls under the collapsed trunk. Keep breath as the
                # driver's scalar component and key the relative axis as well.
                frame = pb.bone.matrix_local.to_quaternion()
                axis = frame.inverted() @ Vector((1,0,0))
                if xyz[1] or xyz[2]:
                    q = Euler(tuple(map(math.radians,xyz))).to_quaternion()
                    axis,angle = (frame.inverted() @ q @ frame).to_axis_angle()
                yield pb.path_from_id('rotation_axis_angle'), (None,*axis)
            yield '["clip_'+name+'"]', (angle-math.radians(breath[name+'Degrees']),)
            continue
        frame = pb.bone.matrix_local.to_quaternion()
        q = Euler(tuple(map(math.radians,xyz))).to_quaternion()
        yield pb.path_from_id('rotation_quaternion'), frame.inverted() @ q @ frame
        if name=='pelvis':
            yield pb.path_from_id('location'), frame.inverted() @ Vector((p['side'],p['back'],p['lift']))*.001


def bake(rig,name,fps,ear_follow=False):
    clip = clips.CLIPS[name]
    count = clip.frames(fps)
    action = bpy.data.actions.new(name)
    assert action.name==name
    action.use_fake_user = True
    action.use_cyclic = clip.loop
    rig.animation_data.action = action
    # Four samples per displayed frame keep the solved arcs through subframe interpolation.
    frames = {1+i/4:clip.ms*i/(4*count) for i in range(4*count+1)}
    for ms in clips.contact_boundaries(name):
        frames[1+ms*count/clip.ms] = ms
    for label,ms in clip.events.items():
        marker = action.pose_markers.new(label)
        marker.frame = 1+round(ms*count/clip.ms)
        frames[1+ms*count/clip.ms] = ms
    wrap_keys = set()
    if name==clips.TRANCE:
        for ms in (1200,1700):
            # Blender can merge keys 0.001 frame apart on update. Hold for
            # 0.625 ms at 24 fps, with less than 0.0013 turn of phase error.
            pre = 1+ms*count/clip.ms-.015
            frames[pre] = (pre-1)*clip.ms/count
            wrap_keys.add(pre)
            frames[1+ms*count/clip.ms] = ms
    curves = {}
    for f,t in sorted(frames.items()):
        for path,values in channels(rig,clips.sample(name,t,ear_follow=ear_follow)):
            for i,value in enumerate(values):
                if value is None:
                    continue
                curves.setdefault((path,i),[]).extend((f,value))
    for (path,i),values in curves.items():
        fc = action.fcurve_ensure_for_datablock(rig,path,index=i)
        fc.keyframe_points.add(len(values)//2)
        fc.keyframe_points.foreach_set('co',values)
        for k in fc.keyframe_points:
            # Hold the last hue before each wrap, avoiding a reverse spin.
            wrap = path=='["horn_phase"]' and any(abs(k.co.x-f)<.0001 for f in wrap_keys)
            k.interpolation = 'CONSTANT' if wrap else 'LINEAR'
        fc.update()
        if path=='["horn_phase"]' and wrap_keys:
            assert sum(k.interpolation=='CONSTANT' for k in fc.keyframe_points)==2
    action.frame_range = (1,count+1)
    return action


def array(seq,prop,dtype='f',width=3):
    data = np.empty((len(seq),width),dtype=dtype)
    seq.foreach_get(prop,data.ravel())
    return data


def action_hashes(rows):
    """Compare the original keys with the saved and reopened action data."""
    result = {}
    for row in rows:
        action = bpy.data.actions[row['name']]
        markers = [(m.name,m.frame) for m in action.pose_markers]
        header = (row,action.use_cyclic,tuple(action.frame_range),markers)
        digest = hashlib.sha256(json.dumps(header,sort_keys=True).encode())
        curves = action.layers[0].strips[0].channelbag(action.slots[0]).fcurves
        for curve in sorted(curves,key=lambda c:(c.data_path,c.array_index)):
            keys = curve.keyframe_points
            digest.update(json.dumps((curve.data_path,curve.array_index,len(keys))).encode())
            digest.update(array(keys,'co',width=2))
            digest.update(array(keys,'interpolation','i',1))
        result[action.name] = digest.hexdigest()
    return result


def ptr(a):
    assert a.flags.c_contiguous
    return ct.c_void_p(a.ctypes.data)


class Clay:
    def __init__(self,path,body):
        groups = {g.index for g in body.vertex_groups if g.name.startswith('ear')}
        verts = body.data.vertices
        self.ears = np.fromiter((any(g.group in groups and g.weight>.45 for g in v.groups)
                                 for v in verts),bool,count=len(verts))
        assert self.ears.any()
        self.lib = ct.CDLL(str(path))
        self.lib.draw.restype = self.lib.shade.restype = None
        self.views = []
        self.topology = {}
        self.colors = np.array([[213,201,188],[40,21,18],[14,9,12],[74,34,16],[140,69,25],
                                [194,111,37],[228,150,62],[91,42,37]],'f')
        for az,el in clips.SPRITE_VIEWS:
            a,e = map(math.radians,(az,el))
            u = [math.sin(a),math.cos(a),0]
            v = [math.cos(a)*math.cos(e),-math.sin(a)*math.cos(e),math.sin(e)]
            self.views.append(np.asarray([u,np.cross(v,u),v],'f'))

    def mesh(self,obj):
        me = obj.data
        pos = array(me.vertices,'co')
        norm = array(me.vertices,'normal')
        if obj.name not in self.topology:
            tris = array(me.loop_triangles,'vertices','i')
            mat = np.zeros(len(tris),'i')
            if obj.name.startswith('eye'):
                gaze = np.array(obj.get('gaze',(0,-1,0)))
                gaze = gaze/np.linalg.norm(gaze)
                settings = dict(pupilDeg=30,irisDeg=58,rimDeg=66)
                settings.update(json.loads(obj.get('shading','{}')))
                uv = pos[tris].mean(1)
                uv /= np.linalg.norm(uv,axis=1)[:,None]
                angle = np.degrees(np.arccos(np.clip(uv@gaze,-1,1)))
                mat[:] = np.where(angle<settings['pupilDeg'],2,
                                  np.where(angle<settings['irisDeg'],np.clip(5-uv[:,2]*3,3,6),1))
            if obj.name=='body':
                mat[:] = array(me.loop_triangles,'material_index','i',1).ravel()*7
                ear = self.ears[tris[:,0]]
                self.blades = tris[ear],mat[ear]
                tris,mat = tris[~ear],mat[~ear]
            if obj.name.endswith('-left'):
                mat += 10
            self.topology[obj.name] = tris,mat
        if obj.name!='body':
            matrix = np.asarray(obj.matrix_world,'f')
            pos = pos@matrix[:3,:3].T+matrix[:3,3]
            norm = norm@matrix[:3,:3].T
        return pos,norm,*self.topology[obj.name]

    def render(self,meshes,path):
        size = 840
        scale,center = ct.c_float(size/.936),ct.c_float(.375)
        images,coverage = [],[]
        points,normals = meshes[0][:2]
        meshes.append((points,normals,*self.blades))
        for view in self.views:
            z = np.zeros((size,size,5),'f')
            material = z.view(np.int32)[:,:,4]
            for j,(points,normals,tris,mats) in enumerate(meshes):
                if j==len(meshes)-1:
                    visible = int((material>=10).sum())
                self.lib.draw(size,ptr(z),len(points),ptr(points),ptr(normals),len(tris),ptr(tris),
                              ptr(mats),ptr(view),scale,center)
            assert not (z[[0,-1],:,0].any() or z[:,[0,-1],0].any()),('Frame cropped',path)
            left = material>=10
            assert visible>0
            coverage.append([visible-int(left.sum()),visible])
            material[left] -= 10
            rgb = np.empty((size,size,3),'B')
            self.lib.shade(size,ptr(z),ptr(self.colors),ptr(view),scale,center,ptr(rgb))
            images.append(rgb)
        np.stack(images).tofile(path)
        return coverage


class Intersections:
    def __init__(self,body,path):
        self.lib = ct.CDLL(str(path))
        self.lib.candidates.restype = None
        me = body.data
        assert np.all(array(me.polygons,'loop_total','i',1)==4)
        self.faces = array(me.loops,'vertex_index','i',1).reshape(-1,4)

    def count(self,points,rest):
        from readiness.rig_test import overlaps
        flags = np.zeros(len(self.faces),'B')
        self.lib.candidates(len(flags),ptr(self.faces),ptr(points),ptr(flags))
        subset = self.faces[flags!=0]
        if not len(subset):
            return 0,[]
        indices,reverse = np.unique(subset.ravel(),return_inverse=True)
        pairs = overlaps(points[indices],reverse.reshape(-1,4).tolist())
        if not pairs:
            return 0,[]
        involved = rest[subset[list({a for pair in pairs for a in pair})].ravel()]
        return len(pairs),[involved.min(0).tolist(),involved.max(0).tolist()]


def verify(rig,body,args,names):
    sc = bpy.context.scene
    from animate.rig_bridge import matrices
    extend = getattr(args,'extend',False)
    write_reference = (getattr(args,'save',False) or extend) and not args.keys and args.fps==24
    bones = sorted(rig.pose.bones.keys())
    props = list(clips.CONTROLS)+['clip_spine','clip_chest']
    reference = dict(bones=bones,properties=props)
    if extend and write_reference:
        with np.load(args.rig.parent/'reference.npz') as previous:
            assert previous['bones'].tolist()==bones and previous['properties'].tolist()==props
            reference.update(previous)
    clay = Clay(args.out/'clay.dll',body) if args.draw else None
    test = Intersections(body,args.out/'broadphase.dll') if args.pairs else None
    rest = array(body.data.vertices,'co')
    x,y,z = rest.T
    def extreme(mask,coords):
        return int(np.argmax(np.where(mask,coords,-np.inf)))
    landmarks = dict(nose=extreme(z>.37,-y),horn=int(z.argmax()),
                     withers=extreme((abs(x)<.018)&(abs(y+.028)<.012)&(z<.41),z),
                     rump=extreme((y>.13)&(abs(x)<.015),z),
                     chin=extreme((abs(x)<.026)&(y<-.215)&(z>.29),-z),
                     tail=extreme((abs(x)<.018)&(z>.2),y))
    for side,sign in [('L',1),('R',-1)]:
        landmarks['ear_'+side] = extreme(x*sign>.193,-z)
    print('landmarks',{k:rest[i].round(4).tolist() for k,i in landmarks.items()},flush=True)
    # The four sole patches are disjoint in the rest skin.
    patches = {}
    for side,sign in [('L',1),('R',-1)]:
        for group,y in [('fore',-1),('hind',1)]:
            ids = np.flatnonzero((rest[:,0]*sign>0)&(rest[:,1]*y>0)&(rest[:,2]<.01))
            patches[group+'_'+side] = ids[rest[ids,2]<rest[ids,2].min()+.001]
    print('patch counts', {n:len(v) for n,v in patches.items()},flush=True)
    for name in names:
        start = time.monotonic()
        clip = clips.CLIPS[name]
        action = bpy.data.actions[name]
        rig.animation_data.action = action
        assert action.use_fake_user and action.use_cyclic==clip.loop
        assert {m.name:m.frame for m in action.pose_markers}=={
            k:1+round(t*clip.frames(args.fps)/clip.ms) for k,t in clip.events.items()}
        reference[name] = []
        reference[name+'_controls'] = []
        folder = args.out/name
        folder.mkdir(exist_ok=True)
        log = []
        n = clip.frames(args.fps)
        frames = range(n+1) if not args.keys else sorted({0,round(n*clip.key/clip.ms),n})
        for i in frames:
            t = i*clip.ms/n
            sc.frame_set(i+1)
            p = clips.sample(name,t,ear_follow=getattr(args,'ear_follow',False))
            for prop,value in p['controls'].items():
                assert abs(rig[prop]-value)<.0002,(name,i,prop,rig[prop],value)
            for bone in ('spine','chest'):
                angle = math.degrees(rig.pose.bones[bone].rotation_axis_angle[0])
                xyz = p['angles'][bone]
                target = math.degrees(Euler(tuple(map(math.radians,xyz))).to_quaternion().angle) if xyz[1] or xyz[2] else xyz[0]
                assert abs(angle-target)<.002,(name,i,bone,angle,target)
            dg = bpy.context.evaluated_depsgraph_get()
            if write_reference:
                pose = rig.evaluated_get(dg)
                reference[name].append(matrices(pose,bones))
                reference[name+'_controls'].append([pose[prop] for prop in props])
            ob = body.evaluated_get(dg)
            points = array(ob.data.vertices,'co')
            feet = {}
            for k,ids in patches.items():
                delta = (points[ids]-rest[ids])*1000
                off = p['plants'].get(k)
                slip = float(np.linalg.norm(delta-[p['side']+off.imag,p['back']+off.real,0],axis=1).max()) if off is not None else None
                feet[k] = (float(points[ids,2].min()*1000),slip)
            low = int(points[:,2].argmin())
            row = dict(frame=i+1,t=t,lift=p['lift'],feet=feet,controls=p['controls'],
                       min=float(points[low,2]*1000),lowest=points[low].tolist(),rest=rest[low].tolist(),
                       sha=hashlib.sha256(points).hexdigest())
            row['points'] = {k:points[ix].tolist() for k,ix in landmarks.items()}
            row['reachMm'] = [float(f(v))*1000 for v in points.T for f in (np.min,np.max)]
            if clay and (not args.step or i%args.step==0 or i==round(n*clip.key/clip.ms)):
                objects = [o.evaluated_get(dg) for o in sc.objects if o.type=='MESH']
                meshes = [clay.mesh(o) for o in sorted(objects,key=lambda o:o.name)]
                row['eye'] = clay.render(meshes,folder/f'{i}.rgb')
            if test:
                row['pairs'],row['bounds'] = test.count(points,rest)
            log.append(row)
            if row.get('pairs'):
                print('collision',name,i,np.round(row['bounds'],3).tolist(),flush=True)
            print(name,i,row.get('pairs',''),round(row['min'],3),round(max(v[1] or 0 for v in feet.values()),3),
                  round(time.monotonic()-start,2),flush=True)
        (folder/'check.json').write_text(json.dumps(log,indent=1))
    if write_reference:
        np.savez_compressed(args.out/'reference.npz',**reference)


def subframes(rig,body,args,names):
    """Check the saved quaternion interpolation between display frames on rigid sole landmarks."""
    # Only change visibility in this disposable session, after saving and evaluating the real skin.
    sc = bpy.context.scene
    def previous(filename):
        return json.loads((args.rig.parent/filename).read_text()) if args.extend else {}
    ground = previous('ground.json')
    for name in names:
        rig.animation_data.action = bpy.data.actions[name]
        clip = clips.CLIPS[name]
        n = clip.frames(args.fps)
        times = {i*clip.ms/(4*n) for i in range(4*n) if i%4}
        times.update(clips.contact_boundaries(name))
        times.update(clip.events.values())
        minimum = (float('inf'),0)
        for t in sorted(times):
            frame = 1+n*t/clip.ms
            sc.frame_set(int(frame),subframe=frame-int(frame))
            ob = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            low = float(array(ob.data.vertices,'co')[:,2].min()*1000)
            minimum = min(minimum,(low,t))
        print('GROUND',name,minimum,flush=True)
        ground[name] = minimum
    (args.out/'ground.json').write_text(json.dumps(ground,indent=1))
    assert all(low>=-1 for low,t in ground.values()),ground
    for ob in sc.objects:
        if ob.type=='MESH':
            ob.hide_viewport = True
    results = previous('subframes.json')
    for name in names:
        rig.animation_data.action = bpy.data.actions[name]
        c = clips.CLIPS[name]
        count = c.frames(args.fps)
        times = {c.ms*j/(count*8) for j in range(8*count+1)}
        times.update(u+d for u in clips.contact_boundaries(name) for d in (-1,0,1))
        times.update(c.events.values())
        if name==clips.TRANCE:
            times.update(u+d for u in (1200,1700) for d in (-4,-1,-.5,-.1,-.02,.02,.1,.5,1,4))
        worst = (0.,0.,'')
        for t in sorted(times):
            f = 1+count*t/c.ms
            sc.frame_set(int(f),subframe=f-int(f))
            pose = clips.sample(name,t,ear_follow=getattr(args,'ear_follow',False))
            if name==clips.TRANCE and t not in (1200,1700):
                phase = pose['controls']['horn_phase']
                assert abs(rig['horn_phase']-phase)<.003,(name,t,rig['horn_phase'],phase)
            if t in c.events.values():
                for prop,expected in pose['controls'].items():
                    delta = abs(rig[prop]-expected)
                    if prop=='horn_phase':
                        delta = min(delta,abs(1-delta))
                    assert delta<.003,(name,t,prop,rig[prop],expected)
            for key,offset in pose['plants'].items():
                hind = key.startswith('hind')
                sign = 1 if key.endswith('L') else -1
                probes = [('foot',.086,.074),('toes',.14,.037)] if hind else [('paw',.026,-.18),('paw',.07,-.153)]
                for bone,x,y in probes:
                    pb = rig.pose.bones[bone+key[-2:]]
                    point = Vector((x*sign,y,.002))
                    motion = pb.matrix @ pb.bone.matrix_local.inverted()
                    error = ((motion @ point-point)*1000-Vector((pose['side']+offset.imag,pose['back']+offset.real,0))).length
                    worst = max(worst,(error,t,key))
        print('SUBFRAME',name,worst,flush=True)
        results[name] = worst
    (args.out/'subframes.json').write_text(json.dumps(results,indent=1))
    assert all(w[0]<1 for w in results.values()),results


def binding():
    """Hash rest transforms, mesh vertices, shape targets and the complete per-vertex weight stream."""
    rig = bpy.data.objects['rig']
    mesh = bpy.data.objects['body']
    checks = {}
    for bone in rig.data.bones:
        checks[bone.name] = hashlib.sha256(np.array(bone.matrix_local).tobytes()).hexdigest()
    for ob in bpy.data.objects:
        if ob.type=='MESH':
            checks[ob.name] = hashlib.sha256(array(ob.data.vertices,'co')).hexdigest()
    for key in mesh.data.shape_keys.key_blocks:
        checks['shape/'+key.name] = hashlib.sha256(array(key.data,'co')).hexdigest()
    checks['loops'] = hashlib.sha256(array(mesh.data.loops,'vertex_index','i',1)).hexdigest()
    from struct import Struct
    digest = hashlib.sha256()
    pack = Struct('<IIf').pack
    for vertex in mesh.data.vertices:
        for group in vertex.groups:
            digest.update(pack(vertex.index,group.group,group.weight))
    checks['weights'] = digest.hexdigest()
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('rig',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('names',nargs='*')
    ap.add_argument('--fps',type=int,default=24)
    ap.add_argument('--ear-follow',action='store_true')
    ap.add_argument('--extend',action='store_true',
                    help='Keep all actions from the input set and bake only appended clips at 24 fps')
    ap.add_argument('--step',type=int,default=1)
    for k in ('draw','keys','save','reopen','pairs','subframes'):
        ap.add_argument('--'+k,action='store_true')
    args = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    names = args.names or list(clips.CLIPS)
    if args.extend:
        if (args.rig.parent.resolve()==args.out.resolve() or args.names or args.fps!=24
                or args.reopen or args.keys or not args.ear_follow):
            ap.error('Use --extend --ear-follow with a full set at 24 fps and a separate output directory')
        old = json.loads((args.rig.parent/'clips.json').read_text())
        if not old or clips.manifest()[:len(old)]!=old or len(old)>=len(names):
            ap.error('The input manifest must be an unchanged prefix of the new set')
        names = names[len(old):]
    bpy.ops.wm.open_mainfile(filepath=str(args.rig))
    if args.save:
        before = binding()
    if not args.reopen:
        sc = bpy.context.scene
        rig = bpy.data.objects['rig']
        if args.extend:
            assert set(bpy.data.actions.keys())=={row['name'] for row in old}
            frozen = action_hashes(old)
        else:
            prepare(rig)
        sc.render.fps = args.fps
        sc.render.fps_base = 1
        for name in names:
            bake(rig,name,args.fps,args.ear_follow)
        first = 'idle' if args.extend else names[0]
        rig.animation_data.action = bpy.data.actions[first]
        sc.frame_start,sc.frame_end = 1,clips.CLIPS[first].frames(args.fps)
        sc.frame_set(1)
        if args.save:
            target = args.out/'animated.blend'
            assert target.resolve()!=args.rig.resolve()
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=str(target))
            bpy.ops.wm.open_mainfile(filepath=str(target))
    if args.save:
        after = binding()
        assert before==after, 'Binding changed after save and reopen'
        if args.extend:
            preserved = action_hashes(old)
            assert frozen==preserved, 'Existing action keys changed after save and reopen'
            print('FROZEN',json.dumps(dict(before=frozen,after=preserved)),flush=True)
        (args.out/'binding.json').write_text(json.dumps(after,indent=1))
        rows = [r for r in clips.manifest() if args.extend or r['name'] in names]
        (args.out/'clips.json').write_text(json.dumps(rows,indent=2)+'\n')
    verify(bpy.data.objects['rig'],bpy.data.objects['body'],args,names)
    if args.subframes:
        subframes(bpy.data.objects['rig'],bpy.data.objects['body'],args,names)
    print('CHECK COMPLETE',flush=True)


if __name__=='__main__':
    main()
