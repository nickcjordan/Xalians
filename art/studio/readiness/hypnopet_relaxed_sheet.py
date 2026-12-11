"""Labeled native-size comparisons for the mouth5 option selection."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from readiness.mouth_sheet import font
from readiness.hypnopet_action_sheet import gif, opaque


def package_actions(run, number):
    """Deliver the two requested GIFs from mouth4's corrected scene renderer."""
    renders = run/f'audit-{number}/motion-renders'
    manifest = json.loads((renders/'render-manifest.json').read_text())
    for action in ['alert', 'sniff']:
        frames = []
        for path in manifest['gifs'][action]:
            frame = opaque(renders/path)
            draw = ImageDraw.Draw(frame)
            draw.rectangle((0, 0, 480, 28), fill='#f5f5f5')
            draw.text((8, 4), f'R2, audit {number}: {action}', fill='black', font=font(18))
            frames.append(frame)
        durations = [80, 80, 90]*(len(frames)//3)+[80]*(len(frames)%3)
        gif(frames, run/f'actions-{action}.gif', durations)
        contact = Image.new('RGB', (480*4, 515), '#f5f5f5')
        for column, index in enumerate([0, len(frames)//3, 2*len(frames)//3, len(frames)-1]):
            contact.paste(frames[index], (480*column, 30))
        ImageDraw.Draw(contact).text((10, 5), f'{action}: anticipation, hold, action, recovery',
                                     fill='black', font=font(19))
        contact.save(run/f'actions-{action}-contact.jpg', quality=95)


def paste(canvas, path, xy):
    im = Image.open(path).convert('RGBA')
    bg = Image.new('RGBA', im.size, '#f5f5f5')
    bg.alpha_composite(im)
    canvas.paste(bg.convert('RGB'), xy)


def compose(run, option, number):
    audit = run/f'audit-{number}'
    old = run.parent/'mouth4/audit-14/closed-proof'
    info = json.loads((audit/'candidate.json').read_text())
    oldinfo = json.loads((old/'candidate.json').read_text())
    canvas = Image.new('RGB', (1460, 2320), '#f5f5f5')
    draw = ImageDraw.Draw(canvas)
    draw.text((15, 10), f'{option}: relaxed mouth option, sculpt-654 rest retained', font=font(27), fill='black')
    cols = [('Rest, open smile', run/'baseline-renders/rest', old/'rest-surface.npz', oldinfo['states']['rest']),
            ('mouth4, too rigid', run/'baseline-renders/relaxed', old/'relaxed-surface.npz', oldinfo['states']['relaxed']),
            (option, audit/'renders', audit/'relaxed-surface.npz', info['states']['relaxed'])]
    for i, (title, folder, surface, metric) in enumerate(cols):
        x = 10+i*480
        draw.text((x+8, 58), title, font=font(24), fill='black')
        for j, view in enumerate(['front', 'threequarter', 'side']):
            paste(canvas, folder/(view+'.png'), (x, 95+j*480))
        paste(canvas, folder/'sprite.png', (x+144, 1575))
        draw.text((x+8, 1790), f"Chin setback {metric['chinSetbackMm']:.2f} mm", font=font(22), fill='black')
        data = np.load(surface)
        for segment, part in zip(data['segments'], data['parts']):
            if np.all((segment[:, 1] < -.19) & (segment[:, 2] > .31) & (segment[:, 2] < .412)):
                draw.line([(x+25+(p[1]+.295)*4000, 2260-(p[2]-.310)*4000) for p in segment],
                          fill='#c94343' if part == 11 else 'black', width=2)
    draw.text((15, 2280), 'Native close-ups 480 px. Sprites 192 px. Sections: front at left; red tongue.', font=font(21), fill='black')
    path = run/f'relaxed-{option}.jpg'
    canvas.save(path, quality=95)
    print(path)


def combined(run, selected):
    old = run/'baseline-renders'
    cols = [('Rest, open smile', old/'rest'), ('mouth4, too rigid', old/'relaxed')]
    cols += [(name, run/f'audit-{number}/renders') for name, number in selected.items()]
    canvas = Image.new('RGB', (len(cols)*480+20, 1070), '#f5f5f5')
    draw = ImageDraw.Draw(canvas)
    draw.text((15, 8), 'Hypnopet relaxed options: Nick chooses the look', font=font(28), fill='black')
    for i, (label, folder) in enumerate(cols):
        x = 10+480*i
        draw.text((x+8, 55), label, font=font(24), fill='black')
        for j, view in enumerate(['front', 'threequarter']):
            paste(canvas, folder/(view+'.png'), (x, 90+j*480))
    canvas.save(run/'relaxed-options.jpg', quality=95)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--option')
    ap.add_argument('--number', type=int)
    ap.add_argument('--selected', type=Path)
    ap.add_argument('--actions-only', action='store_true')
    args = ap.parse_args()
    if args.actions_only:
        package_actions(args.run, args.number)
    elif args.selected:
        selected = json.loads(args.selected.read_text())
        for name, number in selected.items():
            compose(args.run, name, number)
        combined(args.run, selected)
    else:
        compose(args.run, args.option, args.number)
