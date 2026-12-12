"""Run install(rig) on a V39 look copy before assigning imported Hypnopet actions.

The native chest and spine scalar rotation channels already have breathing
drivers. Importing actions alone cannot transfer the additive terms.
"""
def install(rig):
    animation = rig.animation_data_create()
    for name,default in (('fur_glow',1.),('horn_glow',0.),('horn_phase',0.)):
        if name not in rig:
            rig[name] = default
    for bone in ('spine','chest'):
        key = 'clip_'+bone
        path = rig.pose.bones[bone].path_from_id('rotation_axis_angle')
        curve = animation.drivers.find(path,index=0)
        if curve is None:
            raise ValueError('Missing native driver '+path)
        if key not in rig:
            rig[key] = 0.
        driver = curve.driver
        prop = '["'+key+'"]'
        if any(v.type=='SINGLE_PROP' and v.targets[0].id==rig and
               v.targets[0].data_path==prop and v.name in driver.expression
               for v in driver.variables):
            continue
        var = driver.variables.new()
        var.name = 'bend'
        var.type = 'SINGLE_PROP'
        var.targets[0].id = rig
        var.targets[0].data_path = prop
        driver.expression += '+'+var.name
    rig.id_properties_ui('fur_glow').update(max=3.,soft_max=3.)
    rig.update_tag()


def matrices(rig,bones):
    import numpy as np
    return np.array([rig.pose.bones[name].matrix for name in bones],dtype=np.float32)


def check(rig,body,folder=None,actions=None):
    """Compare every imported action with the reopened 24 fps scene. Restore playback."""
    import json
    from pathlib import Path
    import bpy
    import numpy as np

    base = Path(folder) if folder else Path(__file__).resolve().parent
    clips = json.loads((base/'clips.json').read_text())
    actions = bpy.data.actions if actions is None else actions
    scene = bpy.context.scene
    anim = rig.animation_data
    state = anim.action,anim.action_slot,scene.frame_current,scene.frame_subframe
    results = {}
    failed = []
    try:
        with np.load(base/'reference.npz',allow_pickle=False) as data:
            bones = data['bones'].tolist()
            props = data['properties'].tolist()
            for clip in clips:
                name = clip['name']
                anim.action = actions[name]
                reference = data[name]
                channels = data[name+'_controls']
                count = clip['frames24']+1
                if len(reference)!=count:
                    raise ValueError('Reference length mismatch for '+name)
                rows = results[name] = []
                for i in range(count):
                    scene.frame_set(i+1)
                    graph = bpy.context.evaluated_depsgraph_get()
                    pose = rig.evaluated_get(graph)
                    mesh = body.evaluated_get(graph)
                    delta = np.abs(matrices(pose,bones)-reference[i])
                    worst = np.max(delta,axis=(1,2))
                    error = float(worst.max())
                    control_error = float(np.max(np.abs(np.array([pose[p] for p in props])-channels[i])))
                    verts = mesh.data.vertices
                    pos = np.empty(len(verts)*3,dtype=np.float32)
                    verts.foreach_get('co',pos)
                    row = mesh.matrix_world[2]
                    z = pos[2::3]*row[2]+row[3]
                    if row[0] or row[1]:
                        z += pos[0::3]*row[0]+pos[1::3]*row[1]
                    floor = 1000*float(z.min())
                    ok = error<=1e-6 and control_error<=1e-6 and floor>=-1.0
                    entry = dict(frame=i+1,maxMatrixDelta=error,bone=bones[int(worst.argmax())],
                                 maxPropertyDelta=control_error,floorMm=floor,passed=ok)
                    rows.append(entry)
                    print('BRIDGE',name,json.dumps(entry),flush=True)
                    if not ok:
                        failed.append((name,entry))
    finally:
        anim.action = state[0]
        if state[1] is not None:
            anim.action_slot = state[1]
        scene.frame_set(state[2],subframe=state[3])
    if failed:
        raise ValueError(f'{len(failed)} transfer failures. First failure {failed[0]}')
    return results


def check_file(filename):
    """Check an existing set or append the actions to a clean V39 copy in memory."""
    import json
    from pathlib import Path
    import bpy

    base = Path(__file__).resolve().parent
    bpy.ops.wm.open_mainfile(filepath=str(filename))
    names = [row['name'] for row in json.loads((base/'clips.json').read_text())]
    present = [name for name in names if name in bpy.data.actions]
    if not present:
        with bpy.data.libraries.load(str(base/'animated.blend'),link=False) as (_,dest):
            dest.actions = names
    elif len(present)!=len(names):
        raise ValueError('Partial action set. Missing '+str(sorted(set(names)-set(present))))
    rig = bpy.data.objects['rig']
    install(rig)
    return check(rig,bpy.data.objects['body'],base)


if __name__=='__main__':
    import sys
    filename, = sys.argv[sys.argv.index('--')+1:]
    results = check_file(filename)
    print('BRIDGE PASS',len(results),'clips',sum(map(len,results.values())),'frames')

