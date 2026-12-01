"""Reproduce the gated faint eyelid and batch 2 fur delivery without changing motion.

Run prepare and clay, then submit a sheet and wait for the orchestrator.
The 17:36 revision uses gate_stills and gate_sheet instead of the original sheet.
After direct inspection, append GATE to the progress file and run wait_gate.
Only an external go authorizes fur. Once faint finishes, run floor_report and
deliver_faint; after the held family finishes, run deliver_held. All generated
files live in the durable fur-b2 run directory. Archive outputs before reruns.
"""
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

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
ROOT = HERE.parents[2]
A = Path('C:/dev/art-data/species-construction/akinza/anim')
O = A/'codex-runs/fur-b2'
PROGRESS = A/'codex-runs/fur-b2-progress.txt'
SURFACE = A.parent/'surface/fur-steps/s12-29c-legs3b'
RIG = A/'rig-p8b'
LIDS = A/'eyelids/lids-p4'
BOX = '--box=-0.5375,-0.5567,-0.987,0.6738,0.7639,0.932'
SBOX = '--sprite-box=-0.5675,-0.5867,-1.017,0.7038,0.7939,0.962'


def milestone(line):
    with PROGRESS.open('a', encoding='utf-8') as f:
        f.write(line+'\n')
    print(line, flush=True)


def run(args, log):
    with (O/log).open('w', encoding='utf-8') as f:
        subprocess.run(list(map(str, args)), cwd=ROOT, stdout=f,
                       stderr=subprocess.STDOUT, check=True)


def render_command(look, clips, out, crops=False):
    faint = clips == 'faint'
    log = O/f'blender-{look}-{"crops" if crops else clips}.log'
    args = [sys.executable, HERE/'run_blender.py', 'eyelid_frames.py', log, '--',
            '--lids', LIDS, '--schedule', O/'faint-lids-schedule.json', '--',
            SURFACE, RIG, O/'bake', out, '--clips', clips,
            '--look', look, '--views', 'side' if crops else 'side,sprite',
            '--samples', '64', '--seed', '0', '--filter-width', '1.5', BOX, SBOX]
    if faint:
        args += ['--front-px', '16']
    if look == 'fur' and faint:
        args += ['--tail-floor-squash', '30', '--ground']
    if crops:
        cut = args.index('--', args.index('--')+1)
        args[cut:cut] = ['--eye-crops', 'head_side:90:3:0.25']
        args += ['--only', ','.join(f'faint:{i}' for i in [*range(7), 35])]
    return list(map(str, args))


def prepare():
    from PIL import Image  # Confirm the CPU delivery dependency before rendering.
    import av
    assert Image and av
    O.mkdir(parents=True, exist_ok=True)
    assert not (O/'bake').exists(), 'Existing output must be archived before a rerun'
    schedule = {'faint': {str(i): f'L={min(i/4, 1):g},R={min(i/4, 1):g}' for i in range(36)}}
    (O/'faint-lids-schedule.json').write_text(json.dumps(schedule, indent=2)+'\n')
    commands = {c: render_command('fur', c, O/f'frames/fur-{c}')
                for c in ('faint', 'held_in,held,held_out')}
    (O/'fur-commands.json').write_text(json.dumps(commands, indent=2)+'\n')
    milestone('READ done | both eyes f0-f6 0,0.25,0.5,0.75,1,1,1; closed through f35; '
              +' | '.join(subprocess.list2cmdline(v) for v in commands.values()))
    source = (A/'codex-runs/f15-h13/verify_approved.py').read_text()
    source = source.replace("O=A/('codex-runs/f15-h13/approved-rebake-final' if '--final' in sys.argv else 'codex-runs/f15-h13/approved-rebake')",
                            "O=Path('C:/dev/art-data/species-construction/akinza/anim/codex-runs/fur-b2/approved-rebake')")
    source = source.replace("R=A/'codex-runs/f15-h13/rig' if '--final' in sys.argv else A/'rig-p8b'", "R=A/'rig-p8b'")
    proof = O/'verify_approved.py'
    proof.write_text(source)
    run([sys.executable, proof], 'approved-rebake.log')
    run([sys.executable, HERE/'akinza_clipset_b2.py', 'bake', RIG, O/'bake',
         '--clips', 'faint,held,held_in,held_out'], 'bake-current.log')
    with (O/'current-cmp.log').open('w') as f:
        for clip in ('faint', 'held', 'held_in', 'held_out'):
            p = O/'bake'/clip/'poses.json'
            q = A/'codex-runs/f15-h13/bake'/clip/'poses.json'
            subprocess.run(['C:/Program Files/Git/usr/bin/cmp.exe', str(p), str(q)], check=True)
            line = f'cmp {clip} IDENTICAL {hashlib.sha256(p.read_bytes()).hexdigest()}'
            print(line, file=f)
            print(line, flush=True)
    for name in ('breath_key.npz', 'breath_key.json'):
        shutil.copyfile(A/'clipset2/bake'/name, O/'bake'/name)
    milestone('LIDS baked | f0-f6 both eyes close=0,0.25,0.5,0.75,1,1,1; squint=wince=0; '
              'schedule outside unchanged poses; 13 approved and faint/held/held_in/held_out cmp IDENTICAL; '
              +str(O/'approved-rebake.log')+'; '+str(O/'current-cmp.log'))


def clay():
    run(render_command('clay', 'faint', O/'frames/clay'), 'render-faint-lids-clay.log')
    run(render_command('clay', 'faint', O/'frames/clay-crops', True), 'render-faint-lids-crops.log')


def crops():
    run(render_command('clay', 'faint', O/'frames/clay-crops', True), 'render-faint-lids-crops.log')


def gate_stills():
    """The orchestrator's 17:36 change request authorizes four fur gate stills."""
    for look, picks in (('clay', [*range(7), 12, 19, 35]), ('fur', [0, 2, 4, 35])):
        args = render_command(look, 'faint', O/f'frames/gate2-{look}')
        cut = args.index('--', args.index('--')+1)
        args[cut:cut] = ['--masks']
        if look == 'clay':
            args[args.index('--views')+1] = 'side'
        args[3] = str(O/f'blender-gate2-{look}.log')
        args += ['--only', ','.join(f'faint:{i}' for i in picks)]
        run(args, f'render-gate2-{look}.log')


def gate_sheet():
    from PIL import Image, ImageDraw
    import numpy as np
    from compose_clips import font
    columns = [*range(7), 12, 19, 35]
    board = Image.new('RGB', (500*len(columns), 1970), (20, 20, 20))
    draw = ImageDraw.Draw(board)
    draw.text((12, 10), 'Faint lids gate 2: tracked 160x160 crops from side 780x720, shown 3x; fur sprites 208x192 shown 4x nearest',
              font=font(25), fill='white')
    tracking = []
    for look, picks, top in (('clay', columns, 85), ('fur', [0, 2, 4, 35], 665)):
        frames = O/f'frames/gate2-{look}'
        for i in picks:
            x = columns.index(i)*500 if look == 'clay' else picks.index(i)*1250
            masks = np.load(frames/f'masks/faint_side_{i:04d}.npz')
            cells = masks['eye1']
            opening = cells[(cells[:, 5] > .5) & (cells[:, 3] > 0)]
            assert len(opening), (look, i)
            center = np.median(opening[:, :2], axis=0)
            cx, cy = map(lambda z: int(round(float(z))), center)
            box = (cx-80, cy-80, cx+80, cy+80)
            im = Image.open(frames/f'faint/side/{i:04d}.png').convert('RGB')
            assert im.size == (780, 720)
            assert min(box[:2]) >= 0 and box[2] <= im.width and box[3] <= im.height
            crop = im.crop(box)
            board.paste(crop.resize((480, 480), Image.Resampling.NEAREST), (x+(10 if look == 'clay' else 385), top+40))
            draw.text((x+12, top), f'{look} f{i}; close {min(i/4, 1):.2f}; eye ({cx},{cy})', font=font(18), fill='white')
            tracking.append(dict(look=look, frame=i, center=center.tolist(), crop_box=box,
                                 source=str(frames/f'faint/side/{i:04d}.png'),
                                 source_sha256=hashlib.sha256((frames/f'faint/side/{i:04d}.png').read_bytes()).hexdigest()))
            if look == 'fur':
                sprite = Image.open(frames/f'faint/sprite/{i:04d}.png').convert('RGB')
                assert sprite.size == (208, 192)
                board.paste(sprite.resize((832, 768), Image.Resampling.NEAREST), (x+209, 1190))
    board.save(O/'faint-lids-sheet.png')
    (O/'gate2-eye-tracking.json').write_text(json.dumps(tracking, indent=2)+'\n')
    print('GATE2_SHEET_READY', O/'faint-lids-sheet.png', flush=True)


def sheet():
    from PIL import Image, ImageDraw
    from compose_clips import font
    picks = [*range(7), 35]
    w, h = 840, 1600
    im = Image.new('RGB', (w*8, h), (20, 20, 20))
    d = ImageDraw.Draw(im)
    d.text((10, 10), 'Faint eyelids: 720 head crops above; 192 sprites at 4x nearest below',
           font=font(26), fill='white')
    for col, i in enumerate(picks):
        x = col*w
        crop = Image.open(O/f'frames/clay-crops/faint/crop_head_side/{i:04d}.png').convert('RGB')
        assert crop.size == (720, 720)
        sprite = Image.open(O/f'frames/clay/faint/sprite/{i:04d}.png').convert('RGB')
        assert sprite.size == (208, 192)
        d.text((x+12, 52), f'f{i} | both lids {min(i/4, 1):.2f}', font=font(24), fill='white')
        im.paste(crop, (x+60, 92))
        im.paste(sprite.resize((832, 768), Image.Resampling.NEAREST), (x+4, 826))
    im.save(O/'faint-lids-sheet.png')
    print(O/'faint-lids-sheet.png', flush=True)


def fur():
    lines = PROGRESS.read_text().splitlines()
    gates = [i for i, line in enumerate(lines) if line.startswith('GATE lids-clay ')]
    assert gates, 'Missing clay gate'
    replies = [line for line in lines[gates[-1]+1:] if line.startswith('ORCHESTRATOR')]
    assert replies and re.match(r'^ORCHESTRATOR(?:\s+\d{1,2}:\d{2}:?)?\s+go(?:[.!;](?:\s|$)|\s*$)', replies[-1], re.IGNORECASE), \
        'Fur requires an explicit ORCHESTRATOR go after the latest gate'
    for clips in ('faint', 'held_in,held,held_out'):
        run(render_command('fur', clips, O/f'frames/fur-{clips}'), f'render-fur-{clips}.log')


def wait_gate():
    lines = PROGRESS.read_text().splitlines()
    gates = [i for i, line in enumerate(lines) if line.startswith('GATE lids-clay ')]
    assert gates, 'Missing clay gate'
    start = time.monotonic()
    while True:
        lines = PROGRESS.read_text().splitlines()
        replies = [line for line in lines[gates[-1]+1:] if line.startswith('ORCHESTRATOR')]
        if replies:
            print(replies[-1], flush=True)
            return
        if time.monotonic()-start >= 7200:
            milestone('BLOCKED gate timeout')
            return
        print(f'WAIT lids-clay {round(time.monotonic()-start)} seconds', flush=True)
        time.sleep(60)


def deliver(clips=('faint', 'held', 'held_in', 'held_out')):
    """Build the earlier scripts' in-context movies, plus standalone entry and exit movies."""
    from PIL import Image, ImageDraw
    import av
    import numpy as np
    from compose_clips import font
    import compose_clipset as compose
    media = {}
    for clip in clips:
        frames = O/('frames/fur-faint' if clip == 'faint' else 'frames/fur-held_in,held,held_out')
        expected_count = {'faint': 36, 'held': 45, 'held_in': 6, 'held_out': 10}[clip]
        assert len(list((frames/clip/'side').glob('*.png'))) == expected_count
        assert len(list((frames/clip/'sprite').glob('*.png'))) == expected_count
        if clip in ('faint', 'held'):
            compose.seq(frames, A/'clipset1/frames/fur-idle720', O/'seq', clip, tag='fur')
        else:
            for view in ('side', 'sprite'):
                dest = O/'seq'/f'{clip}-fur'/view
                dest.mkdir(parents=True, exist_ok=True)
                big = dest.parent/'sprite3x'
                big.mkdir(exist_ok=True)
                for p in sorted((frames/clip/view).glob('*.png')):
                    shutil.copyfile(p, dest/p.name)
                    if view == 'sprite':
                        im = Image.open(p)
                        im.resize((im.width*3, im.height*3), Image.Resampling.NEAREST).save(big/p.name)
        sequence = O/'seq'/f'{clip}-fur'
        run([sys.executable, HERE/'encode_video_av.py', sequence, O, f'{clip}-fur', '--fps', '30'],
            f'encode-{clip}-fur.log')
        # Key sheets keep the native frame's aspect ratio, and identify the actual look.
        parts = ([(clip, p) for p in sorted((frames/clip/'side').glob('*.png'))])
        if clip == 'held':
            parts = [(c, p) for c in ('held_in', 'held', 'held_out')
                     for p in sorted((frames/c/'side').glob('*.png'))]
        tile, columns = 240, 9
        sheet_im = Image.new('RGB', (tile*columns, 50+268*((len(parts)+columns-1)//columns)), (20, 20, 20))
        draw = ImageDraw.Draw(sheet_im)
        draw.text((10, 10), f'Akinza {clip}, fur, 30 fps; every frame', font=font(24), fill='white')
        for j, (c, path) in enumerate(parts):
            im = Image.open(path).convert('RGB')
            im.thumbnail((240, 240), Image.Resampling.LANCZOS)
            x, y = j % columns*tile, 50+j//columns*268
            sheet_im.paste(im, (x, y+240-im.height))
            draw.text((x+5, y+244), f'{c} f{int(path.stem)}', font=font(17), fill='white')
        sheet_im.save(O/f'{clip}-fur-keys.png')
        for view in ('side', 'sprite', 'sprite3x'):
            sources = sorted((sequence/view).glob('*.png'))
            expected_size = Image.open(sources[0]).size
            sample_indices = {0, len(sources)//2, len(sources)-1}
            if (sequence/'order.json').exists():
                order = json.loads((sequence/'order.json').read_text())['order']
                critical = {'faint': [0, 2, 4, 12, 19, 35], 'held_in': [0, 2, 5],
                            'held': [0, 4, 10, 12, 16, 20, 28, 30, 34, 38, 44],
                            'held_out': [0, 2, 5, 9]}
                for c, picks in critical.items():
                    for frame_number in picks:
                        token = f'{c}:{frame_number}'
                        if token in order:
                            sample_indices.add(order.index(token))
            for ext in ('mp4', 'webm'):
                path = O/f'{clip}-fur-{view}.{ext}'
                container = av.open(str(path))
                stream = container.streams.video[0]
                assert (stream.width, stream.height) == expected_size
                assert float(stream.average_rate) == 30
                count, errors = 0, []
                for j, frame in enumerate(container.decode(video=0)):
                    if j in sample_indices:
                        actual = frame.to_ndarray(format='rgb24').astype(float)
                        expected = np.asarray(Image.open(sources[j]).convert('RGB')).astype(float)
                        errors.append(float(np.abs(actual-expected).mean()))
                    count += 1
                container.close()
                assert count == len(sources), (path, count, len(sources))
                assert max(errors) < 4, (path, errors)
                media[path.name] = dict(frames=count, size=expected_size, fps=30,
                                        sampled_indices=sorted(sample_indices), sampled_mean_errors=errors,
                                        sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    if len(clips) == 4:
        manifest = O/'media-proof.json'
    else:
        manifest = O/('media-proof-faint.json' if clips == ('faint',) else 'media-proof-held.json')
    manifest.write_text(json.dumps(media, indent=2)+'\n')
    if (O/'media-proof-faint.json').exists() and (O/'media-proof-held.json').exists():
        combined = json.loads((O/'media-proof-faint.json').read_text())
        combined.update(json.loads((O/'media-proof-held.json').read_text()))
        assert len(combined) == 24
        (O/'media-proof.json').write_text(json.dumps(combined, indent=2)+'\n')
    print('DELIVERY_DECODE_VERIFIED', len(media), flush=True)
    if 'held' in clips:
        milestone('FUR held rendered | '+str(O/'frames/fur-held_in,held,held_out')+
                  '; held/held_in/held_out side/sprite/sprite3x MP4/WebM and key sheets; '+str(manifest))


def deliver_faint():
    deliver(('faint',))


def deliver_held():
    deliver(('held', 'held_in', 'held_out'))


def floor_report():
    from PIL import Image, ImageDraw
    import numpy as np
    from compose_clips import font
    frames = O/'frames/fur-faint'
    ground = json.loads((frames/'ground-proof.json').read_text())
    rows = []
    for g in ground:
        i = g['frame']
        image = np.asarray(Image.open(frames/f'faint/side/{i:04d}.png').convert('RGB')).astype(float)
        mean = sum(np.roll(np.roll(image, y, 0), x, 1) for y in (-1, 0, 1) for x in (-1, 0, 1))/9
        bg = np.median(image[:, -40:].reshape(-1, 3), axis=0)
        mask = np.abs(mean-bg).max(2) > 6
        mask[:3] = mask[-3:] = False
        mask[:, :3] = mask[:, -3:] = False
        gx = g['views']['side']['tail_x_range']
        left, right = max(3, int(gx[0])-2), min(image.shape[1]-3, int(gx[1])+3)
        y, x = np.nonzero(mask[:, left:right])
        row = dict(frame=i, lowest_fur_pixel_y=int(y.max()),
                   lowest_pixel_x=[int(x[y == y.max()].min()+left), int(x[y == y.max()].max()+left)],
                   tail_columns=[left, right], floor_y_range=g['views']['side']['floor_y_range'],
                   floor_at_lowest_tail_pixel_y=g['views']['side']['floor_at_lowest_tail_pixel_y'],
                   tail_envelope_low_y=g['views']['side']['tail_envelope_low_y'], tails=g['tails'])
        if i >= 19:
            # Independent visual review identifies this plume-only region after contact.
            py, px = np.nonzero(mask[:, 380:521])
            row['isolated_rest_plume'] = dict(columns=[380, 521], lowest_pixel_y=int(py.max()),
                                              lowest_x_range=[int(px[py == py.max()].min()+380),
                                                              int(px[py == py.max()].max()+380)])
        rows.append(row)
    (O/'faint-fur-floor-proof.json').write_text(json.dumps(dict(
        method='3x3 mean differs from right-edge background by >6 levels in any RGB channel; '
               'tail columns from posed fur projection; floor projected at the actual strand depths; '
               'the column scan can include overlapping body or paws; the single floor reference is at the '
               'lowest projected tail centerline point, not a segmented raster pixel; geometry minima are '
               'strand centerlines and pixels include their radii and filtering. For f19-f35 the independently '
               'inspected plume-only columns x380:521 exclude the forepaw and hind-paw/claw extrema.', rows=rows), indent=2)+'\n')
    picks = (15, 20, 25, 27, 35)
    board = Image.new('RGB', (780*len(picks), 500), (20, 20, 20))
    draw = ImageDraw.Draw(board)
    for j, i in enumerate(picks):
        row = rows[i]
        im = Image.open(frames/f'faint/side/{i:04d}.png').convert('RGB')
        # Keep native pixels, with the lowest floor area enlarged beneath it.
        crop = im.crop((0, 510, 780, 720))
        board.paste(crop, (j*780, 70))
        zoom = im.crop((250, 640, 600, 705)).resize((700, 130), Image.Resampling.NEAREST)
        board.paste(zoom, (j*780+40, 330))
        floor_ref = row['floor_at_lowest_tail_pixel_y']
        plume = row.get('isolated_rest_plume', {}).get('lowest_pixel_y', 'n/a')
        draw.text((j*780+10, 12), f'f{i}: broad y{row["lowest_fur_pixel_y"]}; plume ROI y{plume}; floor ref y{floor_ref:.2f}',
                  font=font(18), fill='white')
        draw.text((j*780+10, 42), f'tail centerline minima mm: '+', '.join(f'{t["lowest_mm"]:.5f}' for t in row['tails'].values()),
                  font=font(17), fill='white')
        # Mark the floor only in the image margin, leaving the actual fur visible.
        yy = round(floor_ref)-510+70
        draw.line((j*780, yy, j*780+24, yy), fill=(240, 80, 60), width=1)
        if 'isolated_rest_plume' in row:
            draw.rectangle((j*780+300, 330, j*780+582, 459), outline=(240, 200, 60), width=1)
    board.save(O/'faint-fur-floor-sheet.png')
    rest = rows[35]
    milestone('FUR faint rendered | '+str(frames)+
              '; f35 plume-only x380:521 lowest pixel y'+str(rest['isolated_rest_plume']['lowest_pixel_y'])+
              ' versus floor at lowest projected tail centerline y'+str(rest['floor_at_lowest_tail_pixel_y'])+
              '; broad tail-column scan y'+str(rest['lowest_fur_pixel_y'])+' includes the forepaw'+
              '; '+str(O/'faint-fur-floor-proof.json'))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=['prepare', 'clay', 'crops', 'sheet', 'gate_stills', 'gate_sheet',
                                   'wait_gate', 'fur', 'deliver', 'deliver_faint', 'deliver_held', 'floor_report'])
    args = p.parse_args()
    os.environ.setdefault('XALIANS_POLL', '30')
    try:
        globals()[args.phase]()
    except Exception as e:
        milestone(f'BLOCKED {type(e).__name__}: {e}')
        raise
