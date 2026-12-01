"""Build labeled atlas-1 pilot comparisons and verify actual rendered evidence."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from atlas1 import A, O, FAMILIES, PICKS, SAMPLING, historical, sha, write, milestone
from sprite_measures import downsample, font, fringe
from sprite_atlas import trim, bleed
from eyelids_core import parse_state

PILOT = O/'pilot'
BG = (247, 248, 247)


def label(clip):
    canonical = {'stalk': 'sig.night-stalk', 'light': 'act.light', 'heavy': 'act.heavy'}.get(clip, clip)
    canonical = canonical.replace('_in', '.start').replace('_out', '.end')
    return canonical if canonical == clip else f'{canonical} [{clip}]'


def save_sheet(sheet, path):
    if path.exists():
        source = path.resolve()
        assert source.is_relative_to(PILOT.resolve()) and source.is_file()
        root = Path('C:/Users/njord/.claude/scratch-archive/xalians/2026-11-30').resolve()
        archive = (root/f'atlas-1-review-{path.stem}-{time.time_ns()}').resolve()
        assert archive.is_relative_to(root)
        archive.mkdir(parents=True)
        shutil.move(str(source), str(archive/path.name))
    sheet.save(path)


def over(image, bg=BG):
    image = image.convert('RGBA')
    base = Image.new('RGBA', image.size, (*bg, 255))
    return Image.alpha_composite(base, image).convert('RGB')


def pad(image, size=(208, 192), bg=None):
    out = Image.new('RGBA' if bg is None else 'RGB', size, (0, 0, 0, 0) if bg is None else bg)
    out.paste(image, (size[0]-image.width, 0))
    return out


def rendered(stage, family, light, clip, view, frame):
    return PILOT/'frames'/f'{stage}-{family}-{light}'/clip/view/f'{frame:04d}.png'


def reference(family, clip, view, frame):
    if family == 'slice' and view == 'sprite':
        return A/'sprites1/frames'/clip/f'{frame:04d}.png'
    return historical(family, clip, view, frame)


def game(path):
    image = Image.open(path).convert('RGBA')
    if image.height == 384:
        image = Image.fromarray(downsample(np.asarray(image)/255, 2))
    assert image.height == 192 and image.width in (192, 208), (path, image.size)
    return pad(image)


def family_sheet(family):
    samples = [(c, f) for c in FAMILIES[family][1] for f in PICKS[c]]
    block_h, col_w = 1460, 860
    sheet = Image.new('RGB', (col_w*3, 94+block_h*len(samples)), '#fafafa')
    draw = ImageDraw.Draw(sheet)
    draw.text((18, 12), f'Akinza atlas-1 | {family} | historical / matched old-light control / pinned shared studio', fill='#161616', font=font(24))
    draw.text((18, 48), 'Side camera at 720 height, creature crop; game cell 208 x 192 at 1x and nearest 3x. Common historical background.', fill='#161616', font=font(19))
    for row, (clip, frame) in enumerate(samples):
        y = 94+row*block_h
        ref_side = Image.open(reference(family, clip, 'side', frame))
        # Historical frames have a colored sentinel at pixel 0,0. Sample the
        # untouched backdrop away from that sentinel for the common canvas.
        backdrop = np.asarray(ref_side.convert('RGB'))[3:20, 3:20]
        background = tuple(np.median(backdrop, axis=(0, 1)).astype(int))
        side_images, game_images = [], []
        for column in ('historical', 'old', 'studio'):
            side_path = reference(family, clip, 'side', frame) if column == 'historical' else rendered('matched', family, column, clip, 'side', frame)
            sprite_path = reference(family, clip, 'sprite', frame) if column == 'historical' else rendered('matched', family, column, clip, 'sprite', frame)
            side = Image.open(side_path)
            if side.height != 720:
                side = side.resize((round(side.width*720/side.height), 720), Image.Resampling.LANCZOS)
            side_images.append(over(side, background))
            game_images.append(over(game(sprite_path), background))
        control = Image.open(rendered('matched', family, 'old', clip, 'side', frame)).convert('RGBA')
        shared = Image.open(rendered('matched', family, 'studio', clip, 'side', frame)).convert('RGBA')
        union = np.maximum(np.asarray(control)[..., 3], np.asarray(shared)[..., 3])
        ys, xs = np.nonzero(union)
        crop = (max(0, int(xs.min())-12), max(0, int(ys.min())-12), min(control.width, int(xs.max())+13), min(720, int(ys.max())+13))
        for col, (column_label, side, sprite) in enumerate(zip(('Approved historical', 'Matched old light', 'Shared studio'), side_images, game_images)):
            x = col*col_w
            draw.text((x+16, y), f'{label(clip)} f{frame} | {column_label}', fill='#161616', font=font(23))
            if col == 0 and family == 'slice':
                detail = 'Side: native 480 displayed at 720; game: approved F41 384 -> 192'
            else:
                detail = '64 samples, seed 0, OIDN; '+('filter 2' if family == 'slice' else 'filter 1.5')
            draw.text((x+16, y+32), detail, fill='#343434', font=font(17))
            panel = Image.new('RGB', (col_w-20, 720), background)
            cut = side.crop(crop)
            panel.paste(cut, ((panel.width-cut.width)//2, (720-cut.height)//2))
            sheet.paste(panel, (x+10, y+64))
            draw.text((x+640, y+860), 'Game size 1x', fill='#161616', font=font(18))
            sheet.paste(sprite, (x+640, y+900))
            draw.text((x+16, y+800), 'Game size 3x nearest', fill='#161616', font=font(18))
            sheet.paste(sprite.resize((624, 576), Image.Resampling.NEAREST), (x+10, y+840))
    # The 1x inset lies beside the labels; allocate enough room for each 3x row.
    path = PILOT/f'{family}.png'
    save_sheet(sheet, path)
    return path


def overview():
    representative = {'faint': 35, 'move': 6}
    clips = [(family, c, representative.get(c, PICKS[c][0])) for family, (_, counts) in FAMILIES.items() for c in counts]
    width, height = 1288, 640
    sheet = Image.new('RGB', (width*3, 72+height*6), '#fafafa')
    draw = ImageDraw.Draw(sheet)
    draw.text((18, 14), 'Akinza atlas-1 | 17 clips | old light (left) and shared studio (right) | 208 x 192 cells at nearest 3x', font=font(27), fill='#161616')
    for i, (family, clip, frame) in enumerate(clips):
        x, y = (i%3)*width, 72+(i//3)*height
        draw.text((x+12, y), f'{label(clip)} f{frame} | old light                       shared studio', font=font(23), fill='#161616')
        for j, light in enumerate(('old', 'studio')):
            image = over(game(rendered('matched', family, light, clip, 'sprite', frame)))
            sheet.paste(image.resize((624, 576), Image.Resampling.NEAREST), (x+12+j*636, y+42))
    path = PILOT/'overview.png'
    save_sheet(sheet, path)
    write('overview-frames.json', [dict(family=f, source=c, clip=label(c), frame=n) for f, c, n in clips])
    return path


def saturation():
    rows = []
    for family, (_, counts) in FAMILIES.items():
        for clip in counts:
            for frame in PICKS[clip]:
                for light in ('old', 'studio'):
                    image = np.asarray(Image.open(rendered('matched', family, light, clip, 'side', frame)))
                    rgb = image[image[..., 3] >= 250, :3]
                    rows.append(dict(clip=label(clip), frame=frame, light=light, opaquePixels=len(rgb),
                                     pureWhite255Share=float(np.all(rgb == 255, axis=1).mean()),
                                     anyChannel255Share=float(np.any(rgb == 255, axis=1).mean()),
                                     nearWhite254Share=float(np.all(rgb >= 254, axis=1).mean())))
    write('saturation-proof.json', dict(rule='720-height native RGBA review images; opaque means alpha >= 250; exact 255 and near-white >= 254 are reported separately', rows=rows))


def verify(include_sampling=True):
    inventory = json.loads((O/'inventory.json').read_text())
    root = Path(__file__).resolve().parents[3]
    changed_code = {(root/p).resolve() for p in json.loads((O/'commit-paths.json').read_text())}
    protected = {p: v for p, v in inventory['inputs'].items() if Path(p).resolve() not in changed_code}
    assert all(sha(p) == v['sha256'] for p, v in protected.items()), 'Protected input changed'
    refs = json.loads((O/'historical-inputs.json').read_text())
    assert all(sha(p) == h for p, h in refs.items()), 'Historical frame changed'
    supplement = json.loads((O/'freeze-supplement.json').read_text())
    assert all(sha(p) == v['sha256'] for p, v in supplement['inputs'].items()), 'Supplemental source changed'
    from atlas1 import ROOT, P
    assert sha(ROOT/'art/pipeline/render/studio_light.py') == sha(P/'art/pipeline/render/studio_light.py')
    facts, lids, settings_checks = [], [], []
    references = {}
    for family, (_, counts) in FAMILIES.items():
        settings = {}
        sockets = {}
        for light in ('old', 'studio'):
            folder = PILOT/'frames'/f'matched-{family}-{light}'
            settings[light] = json.loads((folder/'frames-fur.json').read_text())
            sockets[light] = {c: json.loads((folder/c/'sockets.json').read_text()) for c in counts}
        assert settings['old']['cycles'] == settings['studio']['cycles']
        if family == 'faint':
            ground_rows = [json.loads((PILOT/'frames'/f'matched-faint-{light}'/'ground-proof.json').read_text()) for light in ('old', 'studio')]
            assert ground_rows[0] == ground_rows[1], 'Faint contact geometry changed with light'
        for clip in counts:
            assert sockets['old'][clip] == sockets['studio'][clip], (clip, 'socket drift')
            expected_sprite = (208, 192) if family == 'faint' else (192, 192)
            assert tuple(sockets['old'][clip]['imageSize']) == expected_sprite
            for frame in PICKS[clip]:
                for view in ('side', 'sprite'):
                    references[str(reference(family, clip, view, frame))] = sha(reference(family, clip, view, frame))
                for light in ('old', 'studio'):
                    path = rendered('matched', family, light, clip, 'sprite', frame)
                    assert Image.open(path).size == expected_sprite, path
                    side_path = rendered('matched', family, light, clip, 'side', frame)
                    assert Image.open(side_path).size == ((780, 720) if family == 'faint' else (720, 720)), side_path
                    image = game(path)
                    arr = np.asarray(image)
                    tile, offset = trim(image)
                    extended = bleed(tile, 2)
                    rebuilt = Image.new('RGBA', image.size)
                    rebuilt.paste(extended.crop((2, 2, extended.width-2, extended.height-2)), offset)
                    other = np.asarray(rebuilt)
                    assert np.array_equal(arr[..., 3], other[..., 3])
                    assert np.array_equal(arr[arr[..., 3] > 0], other[arr[..., 3] > 0])
                    alpha = arr[..., 3]
                    edge = bool(alpha[0].any() or alpha[-1].any() or alpha[:, 0].any() or alpha[:, -1].any())
                    assert not edge, (path, 'clipped alpha')
                    ys, xs = np.nonzero(alpha)
                    facts.append(dict(clip=clip, frame=frame, light=light, bounds=[int(xs.min()), int(ys.min()), int(xs.max())+1, int(ys.max())+1], reconstructed=True))
        if family in ('held', 'faint'):
            schedule_path = A/('codex-runs/held-squint/held-lids-schedule.json' if family == 'held' else 'codex-runs/fur-b2/faint-lids-schedule.json')
            schedule = json.loads(schedule_path.read_text())
            for stage in (('matched', 'sampling') if include_sampling else ('matched',)):
                for light in ('old', 'studio'):
                    path = PILOT/'frames'/f'{stage}-{family}-{light}'/'eyelids-log.json'
                    log = json.loads(path.read_text())
                    for row in log['frames']:
                        expected = schedule[row['clip']][str(row['frame'])]
                        expected = parse_state(expected) if isinstance(expected, str) else expected
                        assert row['state'] == expected
                        assert row['projectionMaxErrorPx'] < .001
                    lids.append(dict(stage=stage, family=family, light=light, renders=len(log['frames']),
                                     maxProjectionErrorPx=max(r['projectionMaxErrorPx'] for r in log['frames']), scheduleSha256=sha(schedule_path)))
        settings_checks.append(dict(family=family, matchedCyclesEqual=True, matchedSocketsEqual=True,
                                    matchedGroundGeometryEqual=True if family == 'faint' else None))
    write('pilot-reference-hashes.json', references)
    write('pilot-proof.json' if include_sampling else 'pilot-matched-proof.json',
          dict(protectedInputsUnchanged=len(protected), historicalFramesUnchanged=len(refs),
               reconstruction='All alpha and every RGBA pixel with nonzero alpha reconstruct exactly; transparent RGB receives the specified edge bleed.',
               cells=facts, lids=lids, settings=settings_checks))
    return facts


def sampling_sheet():
    samples = [(family, c, f) for family, (_, counts) in FAMILIES.items() for c in counts if c in SAMPLING for f in SAMPLING[c]]
    sheet = Image.new('RGB', (2560, 86+len(samples)*680), '#fafafa')
    draw = ImageDraw.Draw(sheet)
    draw.text((18, 14), 'Sampling test | matched family method vs F41: 384/416 alpha masters, 64 samples, filter 2, seed 0, OIDN', font=font(24), fill='#161616')
    rows = []
    for row, (family, clip, frame) in enumerate(samples):
        y = 86+680*row
        for col, (stage, light) in enumerate((('matched', 'old'), ('sampling', 'old'), ('matched', 'studio'), ('sampling', 'studio'))):
            path = rendered(stage, family, light, clip, 'sprite', frame)
            source_size = Image.open(path).size
            if stage == 'sampling':
                expected = (416, 384) if family == 'faint' else (384, 384)
            else:
                expected = (208, 192) if family == 'faint' else (192, 192)
            assert source_size == expected, (path, source_size, expected)
            image = game(path)
            method = f'direct {source_size[0]} x {source_size[1]}' if stage == 'matched' else f'F41 {source_size[0]} x {source_size[1]} -> {source_size[0]//2} x {source_size[1]//2}'
            draw.text((col*640+12, y), f'{label(clip)} f{frame} | {light}', font=font(21), fill='#161616')
            draw.text((col*640+12, y+30), method+'; final cell 208 x 192', font=font(18), fill='#343434')
            sheet.paste(over(image).resize((624, 576), Image.Resampling.NEAREST), (col*640+8, y+70))
            alpha = np.asarray(image)[..., 3]
            ys, xs = np.nonzero(alpha)
            assert not (alpha[0].any() or alpha[-1].any() or alpha[:, 0].any() or alpha[:, -1].any()), path
            rows.append(dict(clip=clip, frame=frame, light=light, stage=stage, sourceSize=Image.open(path).size,
                             reducedSize=image.size, bounds=[int(xs.min()), int(ys.min()), int(xs.max())+1, int(ys.max())+1],
                             nonzeroAlphaPixels=int(np.count_nonzero(alpha)), alphaCoverage=float(alpha.sum()/255),
                             edgeMetrics=fringe(np.asarray(image).astype(float)/255)))
    path = PILOT/'sampling-test.png'
    save_sheet(sheet, path)
    write('sampling-proof.json', dict(method='F41 linear-light premultiplied box reduction to straight RGBA, square padded 16 left once',
                                     rows=rows, sheet=str(path), subjectiveApproval='Nick decides; no light preference asserted'))
    return path


def eye_checks():
    """Run the anatomical cornea path on actual padded cells and exact lid states."""
    from atlas1 import ROOT, SBOX
    schedule = {}
    for path in (A/'codex-runs/held-squint/held-lids-schedule.json', A/'codex-runs/fur-b2/faint-lids-schedule.json'):
        schedule.update(json.loads(path.read_text()))
    write('pilot-lids-schedule.json', schedule)
    results = {}
    for light in ('old', 'studio'):
        base = O/'eye-checks'/light
        (base/'eyes').mkdir(parents=True)
        shutil.copyfile(A/'sprites1/eyes/eyes.npz', base/'eyes/eyes.npz')
        for family, (_, counts) in FAMILIES.items():
            for clip in counts:
                raw = base/'frames-raw'/clip
                frames = base/'frames'/clip
                raw.mkdir(parents=True)
                frames.mkdir(parents=True)
                shutil.copyfile(PILOT/'frames'/f'matched-{family}-{light}'/clip/'sockets.json', raw/'sockets.json')
                for frame in PICKS[clip]:
                    game(rendered('matched', family, light, clip, 'sprite', frame)).save(frames/f'{frame:04d}.png')
        command = [sys.executable, str(ROOT/'art/species-construction/anim/sprite_eyes.py'), str(base), str(A/'rig-p8b'),
                   str(A/'clips4/bake'), '--sprite-box='+SBOX, '--inventory', str(O/'profile.json'),
                   '--sampled', '--schedule', str(O/'pilot-lids-schedule.json')]
        result = subprocess.run(command, capture_output=True, text=True)
        (O/f'eye-checks-{light}.log').write_text(result.stdout+result.stderr)
        result.check_returncode()
        results[light] = json.loads((base/'eyes/eye-sockets.json').read_text())['summary']
    write('eye-checks-proof.json', results)


def main():
    if len(sys.argv) > 1:
        print(family_sheet(sys.argv[1]))
        return
    facts = verify()
    eye_checks()
    saturation()
    sheets = [family_sheet(f) for f in FAMILIES]
    sheets += [overview(), sampling_sheet()]
    timings = json.loads((O/'pilot-timings.json').read_text())
    rates = {t['tag']: {k: dict(frames=len(v), meanSeconds=float(np.mean(v)), totalSeconds=sum(v))
                          for k, v in t['renderSeconds'].items()} for t in timings}
    write('render-rates.json', rates)
    milestone(f'PILOT rendered | sheets {", ".join(map(str, sheets))} | times {O/"render-rates.json"} | {len(facts)} matched cells verified')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        milestone(f'BLOCKED {type(exc).__name__}: {exc}')
        raise
