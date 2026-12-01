"""Held lid-only schedule, gated stills, and the unchanged fur-b2 delivery path."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import render_fur_b2 as previous

HERE = Path(__file__).resolve().parent
A = previous.A
O = A/'codex-runs/held-squint'
PROGRESS = A/'codex-runs/held-squint-progress.txt'
previous.O = O
previous.PROGRESS = PROGRESS
PICKS = [('held', i) for i in (0, 4, 12, 20, 30, 38)]+[('held_out', 9)]


def state(squint, wince=0.):
    return {eye: dict(close=0., squint=round(squint, 6), wince=wince)
            for eye in ('eye1', 'eye-1')}


def schedule():
    # Glances overlap the next strain's start. Keep the glance narrowed there,
    # then build to the next peak, rather than reopening for a single frame.
    # 19:23 strengthens both controls; 19:13 limits each step to .12.
    # A .75 peak four frames after the seam requires at least .27 at f0.
    keys = [(0, .27), (4, .75), (7, .42), (10, .6), (16, .6),
            (20, .75), (24, .27), (28, .6), (34, .6),
            (38, .75), (44, .27)]
    wince = [(0, 0.), (4, .4), (7, .1), (10, .15), (16, .15),
             (20, .4), (24, 0.), (28, .15), (34, .15),
             (38, .4), (42, 0.), (44, 0.)]
    def value(i, track):
        for (f, v), (g, w) in zip(track, track[1:]):
            if f <= i <= g:
                t = (i-f)/(g-f)
                return v+(w-v)*t
        raise ValueError(i)
    loop = {str(i): state(value(i, keys), round(value(i, wince), 6)) for i in range(45)}
    def ease(t):
        return t*t*(3-2*t)
    entry = {str(i): state(.27*ease(i/5)) for i in range(6)}
    exit_ = {str(i): state(.27*(1-ease(i/9))) for i in range(10)}
    assert loop['44'] == loop['0'] == entry['5'] == exit_['0']
    assert entry['0'] == exit_['9'] == state(0.)
    assert all(s['eye1'] == s['eye-1'] for c in (loop, entry, exit_) for s in c.values())
    return dict(held=loop, held_in=entry, held_out=exit_)


def schedule_proof(s):
    steps = []
    for clip, frames in s.items():
        sequence = list(frames.values())
        if clip == 'held':
            sequence += [sequence[0]]
        for i, (a, b) in enumerate(zip(sequence, sequence[1:])):
            for eye in ('eye1', 'eye-1'):
                for control in ('close', 'squint', 'wince'):
                    steps.append(dict(clip=clip, frame=i, eye=eye, control=control,
                                      step=round(abs(b[eye][control]-a[eye][control]), 6)))
    maximum = max(steps, key=lambda row: row['step'])
    assert maximum['step'] <= .120001, maximum
    return dict(maximum_step=maximum, steps=steps,
                authority='ORCHESTRATOR 19:13 and 19:23 in held-squint-progress.txt; includes wince ramps')


def revise_schedule():
    base = Path('C:/Users/njord/.claude/scratch-archive/xalians/2026-11-30')
    revision = 1
    while (base/f'held-squint-revision-{revision}').exists():
        revision += 1
    archive = base/f'held-squint-revision-{revision}'
    archive.mkdir(parents=True)
    for name in ('held-lids-schedule.json', 'schedule-proof.json', 'frames/gate',
                 'held-squint-sheet.png', 'blender-gate.log', 'render-gate.log',
                 'gate-eye-tracking.json', 'gate-proof.json', 'independent-gate-review.json'):
        path = O/name
        if path.exists():
            dest = archive/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), dest)
    s = schedule()
    (O/'held-lids-schedule.json').write_text(json.dumps(s, indent=2)+'\n')
    proof = schedule_proof(s)
    (O/'schedule-proof.json').write_text(json.dumps(proof, indent=2)+'\n')
    previous.milestone('SQUINT baked | revised per ORCHESTRATOR 19:23; both eyes squint/wince '
                       'f0=.27/0 f4=.75/.4 f7=.42/.1 f10-f16=.6/.15 f20=.75/.4 '
                       'f24=.27/0 f28-f34=.6/.15 f38=.75/.4 f44=.27/0; '
                       'in0/out9 open; in5/out0=.27 (required to reach .75 at f4 with max .12 steps); '
                       'superseded outputs moved to '+str(archive)+'; largest step='+str(proof['maximum_step'])+
                       '; poses unchanged; approved-rebake.log and current-cmp.log')


def command(clips, out, masks=False):
    args = previous.render_command('fur', clips, out)
    args[args.index('--schedule')+1] = str(O/'held-lids-schedule.json')
    args[3] = str(O/f'blender-{out.name}.log')
    if masks:
        cut = args.index('--', args.index('--')+1)
        args[cut:cut] = ['--masks']
    return args


def prepare():
    from PIL import Image
    import av
    assert Image and av
    O.mkdir(parents=True, exist_ok=True)
    assert not (O/'bake').exists(), 'Archive previous output before rerunning prepare'
    s = schedule()
    (O/'held-lids-schedule.json').write_text(json.dumps(s, indent=2)+'\n')
    proof = schedule_proof(s)
    (O/'schedule-proof.json').write_text(json.dumps(proof, indent=2)+'\n')
    commands = dict(gate=command('held,held_out', O/'frames/gate', True),
                    fur=command('held_in,held,held_out', O/'frames/fur-held_in,held,held_out'))
    commands['gate'] += ['--only', ','.join(f'{c}:{i}' for c, i in PICKS)]
    (O/'render-commands.json').write_text(json.dumps(commands, indent=2)+'\n')
    previous.milestone('READ done | both eyes close=0; squint smooth keys '+str(
        [(i, s['held'][str(i)]['eye1']['squint']) for i in range(45)])+
        '; wince=.4 at f4/f20/f38 with ramps per ORCHESTRATOR 19:13 and 19:23; '
        'glances f10-f16/f28-f34=.6/.15 squint/wince override overlapping strain starts; '
        'in0 open to .27 by in5; out0 .27 to open by out9; loop44=loop0=.27; '
        'largest step='+str(proof['maximum_step'])+'; motion unchanged')
    source = (A/'codex-runs/f15-h13/verify_approved.py').read_text()
    source = source.replace("O=A/('codex-runs/f15-h13/approved-rebake-final' if '--final' in sys.argv else 'codex-runs/f15-h13/approved-rebake')",
                            f'O=Path({str(O/"approved-rebake")!r})')
    source = source.replace("R=A/'codex-runs/f15-h13/rig' if '--final' in sys.argv else A/'rig-p8b'", "R=A/'rig-p8b'")
    (O/'verify_approved.py').write_text(source)
    previous.run([sys.executable, O/'verify_approved.py'], 'approved-rebake.log')
    previous.run([sys.executable, HERE/'akinza_clipset_b2.py', 'bake', previous.RIG, O/'bake',
                  '--clips', 'faint,held,held_in,held_out'], 'bake-current.log')
    with (O/'current-cmp.log').open('w') as log:
        for clip in ('faint', 'held', 'held_in', 'held_out'):
            p, q = O/'bake'/clip/'poses.json', A/'codex-runs/fur-b2/bake'/clip/'poses.json'
            subprocess.run(['C:/Program Files/Git/usr/bin/cmp.exe', str(p), str(q)], check=True)
            line = f'cmp {clip} IDENTICAL {hashlib.sha256(p.read_bytes()).hexdigest()}'
            print(line, file=log)
            print(line, flush=True)
    for name in ('breath_key.npz', 'breath_key.json'):
        shutil.copyfile(A/'clipset2/bake'/name, O/'bake'/name)
    previous.milestone('SQUINT baked | both eyes f0=.27/0 f4=.75/.4 f12=.6/.15 f20=.75/.4 '
                       'f30=.6/.15 f38=.75/.4 f44=.27/0 out9=0/0 (squint/wince); '
                       '13 approved clips and faint/held/held_in/held_out poses cmp IDENTICAL; '
                       'lid schedule external to poses; approved-rebake.log and current-cmp.log')


def gate_stills():
    assert not (O/'frames/gate').exists(), 'Archive previous gate renders before rerunning'
    args = json.loads((O/'render-commands.json').read_text())['gate']
    previous.run(args, 'render-gate.log')


def sheet():
    import numpy as np
    from PIL import Image, ImageDraw
    from compose_clips import font
    assert not (O/'held-squint-sheet.png').exists(), 'Archive previous sheet before rerunning'
    board = Image.new('RGB', (780*len(PICKS), 1390), (20, 20, 20))
    draw = ImageDraw.Draw(board)
    draw.text((12, 10), 'Held squint: tracked 160x160 eye crops from side 720 at 3x; sprites 192 at 4x nearest',
              font=font(26), fill='white')
    tracking = []
    s = json.loads((O/'held-lids-schedule.json').read_text())
    for j, (clip, frame) in enumerate(PICKS):
        frames = O/'frames/gate'
        cells = np.load(frames/f'masks/{clip}_side_{frame:04d}.npz')['eye1']
        opening = cells[(cells[:, 5] > .5) & (cells[:, 3] > 0)]
        assert len(opening)
        cx, cy = [int(round(float(v))) for v in np.median(opening[:, :2], axis=0)]
        box = (cx-80, cy-80, cx+80, cy+80)
        side = frames/clip/'side'/f'{frame:04d}.png'
        image = Image.open(side).convert('RGB')
        assert image.size == (720, 720)
        assert min(box[:2]) >= 0 and box[2] <= 720 and box[3] <= 720
        board.paste(image.crop(box).resize((480, 480), Image.Resampling.NEAREST), (j*780+150, 100))
        sprite = Image.open(frames/clip/'sprite'/f'{frame:04d}.png').convert('RGB')
        assert sprite.size == (192, 192)
        board.paste(sprite.resize((768, 768), Image.Resampling.NEAREST), (j*780+6, 610))
        st = s[clip][str(frame)]['eye1']
        draw.text((j*780+12, 55), f'{clip} f{frame}: squint {st["squint"]:g}, wince {st["wince"]:g}',
                  font=font(23), fill='white')
        tracking.append(dict(clip=clip, frame=frame, center=[cx, cy], crop_box=box,
                             source=str(side), source_sha256=hashlib.sha256(side.read_bytes()).hexdigest()))
    board.save(O/'held-squint-sheet.png')
    (O/'gate-eye-tracking.json').write_text(json.dumps(tracking, indent=2)+'\n')
    print('SHEET_READY', O/'held-squint-sheet.png', flush=True)


def response():
    lines = PROGRESS.read_text().splitlines()
    gates = [i for i, line in enumerate(lines) if line.startswith('GATE squint ')]
    assert gates, 'Missing squint gate'
    return [line for line in lines[gates[-1]+1:] if line.startswith('ORCHESTRATOR')]


def verify_gate():
    import numpy as np
    from PIL import Image
    s = json.loads((O/'held-lids-schedule.json').read_text())
    log = json.loads((O/'frames/gate/eyelids-log.json').read_text())
    assert len(log['frames']) == 2*len(PICKS)
    for row in log['frames']:
        assert row['state'] == s[row['clip']][str(row['frame'])]
    tracking = json.loads((O/'gate-eye-tracking.json').read_text())
    assert [(r['clip'], r['frame']) for r in tracking] == PICKS
    sheet_im = Image.open(O/'held-squint-sheet.png')
    proof = []
    for j, row in enumerate(tracking):
        path, clip, frame = Path(row['source']), row['clip'], row['frame']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row['source_sha256']
        crop = Image.open(path).convert('RGB').crop(row['crop_box']).resize((480, 480), Image.Resampling.NEAREST)
        assert np.array_equal(np.asarray(crop), np.asarray(sheet_im.crop((j*780+150, 100, j*780+630, 580))))
        sprite = Image.open(O/f'frames/gate/{clip}/sprite/{frame:04d}.png').convert('RGB')
        assert np.array_equal(np.asarray(sprite.resize((768, 768), Image.Resampling.NEAREST)),
                              np.asarray(sheet_im.crop((j*780+6, 610, j*780+774, 1378))))
        before = Image.open(A/f'codex-runs/fur-b2/frames/fur-held_in,held,held_out/{clip}/side/{frame:04d}.png').convert('RGB')
        delta = np.abs(np.asarray(Image.open(path).convert('RGB')).astype(int)-np.asarray(before).astype(int))
        mask = np.ones(delta.shape[:2], bool)
        x0, y0, x1, y1 = row['crop_box']
        mask[y0:y1, x0:x1] = False
        proof.append(dict(clip=clip, frame=frame, exact_crop3x=True, exact_sprite4x=True,
                          outside_eye_crop_max_change=int(delta[mask].max()),
                          outside_eye_crop_pixels_gt2=int(np.any(delta > 2, axis=2)[mask].sum())))
    (O/'gate-proof.json').write_text(json.dumps(dict(render_events=len(log['frames']),
        actual_states_match=True, panels=proof), indent=2)+'\n')
    print('GATE_PROOF', json.dumps(proof), flush=True)


def wait_gate():
    start = time.monotonic()
    while True:
        replies = response()
        if replies:
            print(replies[-1], flush=True)
            return
        if time.monotonic()-start >= 7200:
            previous.milestone('BLOCKED gate timeout')
            return
        print(f'WAIT squint {round(time.monotonic()-start)} seconds', flush=True)
        time.sleep(60)


def fur():
    replies = response()
    assert replies and re.match(r'^ORCHESTRATOR(?:\s+\d{1,2}:\d{2}:?)?\s+go(?:[.!;](?:\s|$)|\s*$)',
                                replies[-1], re.IGNORECASE), 'Full fur requires ORCHESTRATOR go'
    assert not (O/'frames/fur-held_in,held,held_out').exists(), 'Archive previous full fur before rerunning'
    previous.run(json.loads((O/'render-commands.json').read_text())['fur'], 'render-fur-held.log')


def deliver():
    assert not (O/'seq').exists(), 'Archive previous sequences before rerunning delivery'
    assert not list(O.glob('*-fur-*.mp4')), 'Archive previous media before rerunning delivery'
    assert not list(O.glob('*-fur-*.webm')), 'Archive previous media before rerunning delivery'
    previous.deliver_held()


def verify():
    """Bind source images, actual render controls, media, and protected originals."""
    from PIL import Image
    import numpy as np
    frames = O/'frames/fur-held_in,held,held_out'
    s = json.loads((O/'held-lids-schedule.json').read_text())
    schedule_proof(s)
    state_log = json.loads((frames/'eyelids-log.json').read_text())
    expected = {(c, i, v) for c, n in [('held_in', 6), ('held', 45), ('held_out', 10)]
                for i in range(n) for v in ('side', 'sprite')}
    actual = [(r['clip'], r['frame'], r['view']) for r in state_log['frames']]
    assert len(actual) == len(expected) and set(actual) == expected
    for row in state_log['frames']:
        assert row['state'] == s[row['clip']][str(row['frame'])], row
    metadata = json.loads((frames/'frames-fur.json').read_text())
    prior = json.loads((A/'codex-runs/fur-b2/frames/fur-held_in,held,held_out/frames-fur.json').read_text())
    for key in ('look', 'views', 'size', 'sprite', 'samples', 'box', 'spriteBox', 'cycles'):
        assert metadata[key] == prior[key], key
    images = {}
    for c, n in [('held_in', 6), ('held', 45), ('held_out', 10)]:
        for view, dim in [('side', 720), ('sprite', 192)]:
            paths = sorted((frames/c/view).glob('*.png'))
            assert len(paths) == n
            for i, path in enumerate(paths):
                assert int(path.stem) == i
                with Image.open(path) as image:
                    assert image.size == (dim, dim)
                    image.verify()
                images[str(path.relative_to(O))] = hashlib.sha256(path.read_bytes()).hexdigest()
    for c, i in PICKS:
        for view in ('side', 'sprite'):
            full, gate = frames/c/view/f'{i:04d}.png', O/'frames/gate'/c/view/f'{i:04d}.png'
            assert np.array_equal(np.asarray(Image.open(full)), np.asarray(Image.open(gate))), (c, i, view)
    for c in ('faint', 'held', 'held_in', 'held_out'):
        subprocess.run(['C:/Program Files/Git/usr/bin/cmp.exe', str(O/'bake'/c/'poses.json'),
                        str(A/'codex-runs/fur-b2/bake'/c/'poses.json')], check=True)
        print('cmp', c, 'IDENTICAL', flush=True)
    scaled = 0
    for clip in ('held', 'held_in', 'held_out'):
        sequence = O/'seq'/f'{clip}-fur'
        for path in (sequence/'sprite').glob('*.png'):
            with Image.open(path) as source, Image.open(sequence/'sprite3x'/path.name) as big:
                assert np.array_equal(np.asarray(source.resize((576, 576), Image.Resampling.NEAREST)),
                                      np.asarray(big)), path
            scaled += 1
        assert (O/f'{clip}-fur-keys.png').is_file()
    media = json.loads((O/'media-proof-held.json').read_text())
    assert len(media) == 18
    for name, proof in media.items():
        assert hashlib.sha256((O/name).read_bytes()).hexdigest() == proof['sha256']
    protected = json.loads((O/'protected-files-before.json').read_text())
    changed = [name for name, digest in protected.items()
               if not Path(name).is_file() or hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest]
    assert not changed, changed
    result = dict(images=images, source_pngs=len(images), actual_render_events=len(actual),
                  gate_correspondence='All seven side/sprite gate frames pixel-identical to full renders',
                  settings='All fur-b2 frame/cycles settings match', both_eye_states='Every actual render event matches schedule',
                  scaled_sprite_frames=scaled, videos=len(media), protected_files=len(protected),
                  changed_protected_files=changed, schedule_max_step=schedule_proof(s)['maximum_step'])
    (O/'delivery-proof.json').write_text(json.dumps(result, indent=2)+'\n')
    print('DELIVERY_VERIFIED', len(images), 'PNGs,', len(media), 'videos,', len(protected), 'protected files unchanged', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['prepare', 'revise_schedule', 'gate_stills', 'sheet', 'verify_gate', 'wait_gate', 'fur', 'deliver', 'verify'])
    args = parser.parse_args()
    os.environ.setdefault('XALIANS_POLL', '30')
    try:
        globals()[args.phase]()
    except Exception as error:
        previous.milestone(f'BLOCKED {type(error).__name__}: {error}')
        raise
