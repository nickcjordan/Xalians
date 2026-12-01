"""Atlas 1 input freeze and pilot driver. Outputs stay in the authorized run."""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

A = Path('C:/dev/art-data/species-construction/akinza/anim')
O = A/'codex-runs/atlas-1'
ROOT = Path(__file__).resolve().parents[3]
P = Path('C:/dev/src/xalians-creature-pipeline')
FAMILIES = {
    'slice': ('clips4', {'idle': 90, 'stalk': 45}),
    'batch1': ('clipset1', {'hurt': 15, 'evade': 18, 'guard_in': 7, 'guard': 27, 'guard_out': 8}),
    'batch3': ('clipset3', {'move_in': 6, 'move': 24, 'move_out': 10, 'light': 27, 'heavy': 42}),
    'displaced': ('clipset2', {'displaced': 21}),
    'faint': ('codex-runs/fur-b2', {'faint': 36}),
    'held': ('codex-runs/held-squint', {'held_in': 6, 'held': 45, 'held_out': 10}),
}
PICKS = {'idle': [0, 46], 'stalk': [18], 'hurt': [3], 'evade': [5], 'guard': [7],
         'move': [0, 6], 'light': [11], 'heavy': [19], 'displaced': [5],
         'held': [4, 12, 20, 30, 38], 'faint': [0, 2, 4, 18, 35]}
PICKS.update(guard_in=[3], guard_out=[4], move_in=[3], move_out=[5], held_in=[3], held_out=[5])
SAMPLING = {'idle': [0, 46], 'stalk': [18], 'heavy': [19], 'held': [12], 'faint': [2, 35]}
BOX = '-0.5375,-0.5567,-0.987,0.6738,0.7639,0.932'
SBOX = '-0.5675,-0.5867,-1.017,0.7038,0.7939,0.962'


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write(name, data):
    (O/name).write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')


def milestone(line):
    with (A/'codex-runs/atlas-1-progress.txt').open('a', encoding='utf-8') as f:
        f.write(line+'\n')
    print(line, flush=True)


def freeze():
    if (O/'inventory.json').exists():
        raise ValueError('Frozen inventory already exists; do not replace the original evidence')
    files, clips = set(), {}
    for family, (folder, counts) in FAMILIES.items():
        bake = A/folder/'bake'
        files.update(f for f in bake.iterdir() if f.is_file())
        for src, count in counts.items():
            path = bake/src/'poses.json'
            frames = json.loads(path.read_text())
            played = [f for f in frames if f['frame'] < count]
            assert [f['frame'] for f in played] == list(range(count)), path
            assert all(f['frame'] == count for f in frames[count:]), path
            name = {'stalk': 'sig.night-stalk', 'light': 'act.light', 'heavy': 'act.heavy'}.get(src, src)
            name = name.replace('_in', '.start').replace('_out', '.end')
            row = dict(source=src, family=family, bake=str(bake), poses=str(path), frameCount=count,
                       fps=30, durationMs=count*1000/30, loop=src in ('idle', 'move', 'guard', 'held'))
            row['markers'] = [dict(name=n, frame=f, timeMs=f*1000/30) for n, f in {
                'stalk': [('set', 18), ('recover', 29)], 'hurt': [('impact', 2)],
                'evade': [('clear', 6)], 'guard': [('set', 7)], 'move': [('foot_down', 0), ('foot_down', 12)],
                'light': [('hit', 11), ('recover', 21)], 'heavy': [('hit', 19), ('recover', 33)],
                'displaced': [('impact', 2), ('settle', 18)], 'faint': [('down', 27)]}.get(src, [])]
            if src == 'faint':
                row['terminal'] = 'hold'
            elif src.endswith('_in'):
                row.update(entry=dict(clip='idle', frame=0), then=dict(clip=src[:-3], frame=7 if src == 'guard_in' else 0))
            elif src.endswith('_out'):
                row.update(entry=dict(clip=src[:-4], frame=0, boundary='nextLoop'), then=dict(clip='idle', frame=0))
            elif not row['loop']:
                row.update(entry=dict(clip='idle', frame=0), then=dict(clip='idle', frame=0))
            travel = {'move': 1.392, 'move_in': .232, 'move_out': .1901}.get(src)
            if travel is not None:
                row['travelM'] = travel
            if src in ('light', 'heavy'):
                row['reachM'] = .4426 if src == 'light' else .5567
            clips[name] = row
            files.add(path)
    assert len(clips) == 17 and sum(c['frameCount'] for c in clips.values()) == 437
    for folder in (A/'rig-p8b', A/'eyelids/lids-p4'):
        files.update(f for f in folder.rglob('*') if f.is_file())
    for path in (A.parent/'surface/fur-steps/s12-29c-legs3b/surface.blend',
                 A/'codex-runs/fur-b2/faint-lids-schedule.json',
                 A/'codex-runs/held-squint/held-lids-schedule.json',
                 A/'sprites1/atlas/manifest.json', A/'sprites1/sprites.json',
                 ROOT/'docs/design/species-construction/akinza/clip-set-plan.md',
                 P/'docs/design/creature-asset-contract.md', P/'art/pipeline/render/studio_light.py',
                 A/'codex-runs/atlas-1-brief.md', A/'codex-runs/atlas-plan.md'):
        files.add(path)
    for folder in ('art/species-construction/anim', 'art/species-construction/surface'):
        files.update(f for f in (ROOT/folder).iterdir() if f.suffix in ('.py', '.json'))
    frozen = {str(f): dict(sha256=sha(f), bytes=f.stat().st_size) for f in sorted(files)}
    write('inventory.json', dict(frameCount=437, clipCount=17, cell=dict(w=208, h=192),
                               pixelsPerMeter=109.2635, anchor=[104.637, 176.517], clips=clips, inputs=frozen))
    milestone(f'FROZEN | {O / "inventory.json"} | 437 frames, 17 clips | inventory sha256 {sha(O/"inventory.json")} | studio sha256 {sha(P/"art/pipeline/render/studio_light.py")}')


def historical(family, clip, view, frame):
    if family == 'slice':
        folder = A/'clips4/frames'/('fur-idle' if clip == 'idle' else 'fur')
    elif family == 'held':
        folder = A/'codex-runs/held-squint/frames/fur-held_in,held,held_out'
    elif family == 'faint':
        folder = A/'codex-runs/fur-b2/frames/fur-faint'
    else:
        folder = A/FAMILIES[family][0]/'frames/fur'
    return folder/clip/view/f'{frame:04d}.png'


def pilot():
    inventory = json.loads((O/'inventory.json').read_text())
    profile = dict(inventory)
    for clip in profile['clips'].values():
        if clip['source'].endswith('_out'):
            clip['entry']['boundary'] = 'nextLoop'
    profile['sourceInventorySha256'] = sha(O/'inventory.json')
    write('profile.json', profile)
    refs = {}
    for family, (_, counts) in FAMILIES.items():
        for clip in counts:
            for frame in PICKS[clip]:
                for view in ('side', 'sprite'):
                    path = historical(family, clip, view, frame)
                    refs[str(path)] = sha(path)
    write('historical-inputs.json', refs)
    commands, timings = [], []
    for stage, selection in (('matched', PICKS), ('sampling', SAMPLING)):
        for family, (folder, counts) in FAMILIES.items():
            selected = {c: selection[c] for c in counts if c in selection}
            if not selected:
                continue
            for light in ('old', 'studio'):
                tag = f'{stage}-{family}-{light}'
                out = O/'pilot/frames'/tag
                if out.exists():
                    raise ValueError(f'Pilot output already exists: {out}')
                args = [str(A.parent/'surface/fur-steps/s12-29c-legs3b'), str(A/'rig-p8b'),
                        str(A/folder/'bake'), str(out), '--clips', ','.join(selected), '--look', 'fur',
                        '--lighting', light, '--views', 'side,sprite' if stage == 'matched' else 'sprite',
                        '--size', '720', '--sprite', '384' if stage == 'sampling' else '192',
                        '--samples', '64', '--seed', '0', '--filter-width',
                        '2' if stage == 'sampling' or family == 'slice' else '1.5',
                        '--box='+BOX, '--sprite-box='+SBOX, '--alpha', '--sockets',
                        '--only', ','.join(f'{c}:{f}' for c, fs in selected.items() for f in fs)]
                if family == 'faint':
                    args += ['--front-px', '32' if stage == 'sampling' else '16', '--tail-floor-squash', '30', '--ground']
                script = 'clip_frames.py'
                if family in ('held', 'faint'):
                    script = 'eyelid_frames.py'
                    schedule = A/('codex-runs/held-squint/held-lids-schedule.json' if family == 'held' else 'codex-runs/fur-b2/faint-lids-schedule.json')
                    args = ['--lids', str(A/'eyelids/lids-p4'), '--schedule', str(schedule), '--', *args]
                command = [sys.executable, str(ROOT/'art/species-construction/anim/run_blender.py'), script,
                           str(O/f'blender-{tag}.log'), '--', *args]
                commands.append(command)
                write('pilot-commands.json', commands)
                print('START', tag, flush=True)
                start = time.time()
                with (O/f'wrapper-{tag}.log').open('w') as log:
                    subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
                settings = json.loads((out/'frames-fur.json').read_text())
                timings.append(dict(tag=tag, elapsedSeconds=time.time()-start, renderSeconds=settings['renderSeconds'],
                                    applySeconds=settings['applySeconds'], settings=settings))
                write('pilot-timings.json', timings)
                print('RENDERED', tag, round(time.time()-start, 2), flush=True)


if __name__ == '__main__':
    try:
        {'freeze': freeze, 'pilot': pilot}[sys.argv[1] if len(sys.argv) > 1 else 'freeze']()
    except Exception as exc:
        milestone(f'BLOCKED {type(exc).__name__}: {exc}')
        raise
