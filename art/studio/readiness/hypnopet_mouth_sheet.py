"""Compose current-mouth renders with historical and photographic references."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from readiness.mouth_sheet import font


def compose(run, candidate, audit=None):
    audit = audit or run/f'audit-{candidate}'
    info = json.loads((audit/'candidate.json').read_text())
    canvas = Image.new('RGB', (3220, 2070), '#f5f5f5')
    draw = ImageDraw.Draw(canvas)
    draw.text((16, 12), f'Sculpt-654 closed-mouth candidate {candidate}', font=font(30), fill='black')
    columns = [('Rest', 'rest'), ('Jaw only, rig4', 'jaw-only'),
               ('Relaxed closed', 'relaxed'), ('Tense closed', 'tense')]
    for col, (title, name) in enumerate(columns):
        x = 10+col*480
        draw.text((x+10, 60), title, font=font(24), fill='black')
        for row, view in enumerate(['front', 'threequarter', 'side']):
            im = Image.open(audit/'renders'/name/(view+'.png')).convert('RGBA')
            bg = Image.new('RGBA', im.size, '#f5f5f5'); bg.alpha_composite(im)
            canvas.paste(bg.convert('RGB'), (x, 100+row*480))
        data = np.load((run/(name+'-section.npz')) if name == 'jaw-only' else audit/(name+'-surface.npz'))
        for segment, part in zip(data['segments'], data['parts']):
            if np.all((segment[:, 1] < -.19) & (segment[:, 2] > .31) & (segment[:, 2] < .412)):
                draw.line([(x+25+(p[1]+.295)*4000, 1990-(p[2]-.310)*4000) for p in segment],
                          fill='#c94343' if part == 11 else 'black', width=2)
        value = info['states'].get(name, {}).get('chinSetbackMm', 10.968)
        draw.text((x+10, 1550), f'Chin setback {value:.2f} mm', font=font(22), fill='black')
    old = Image.open(run.parent/'mouth3/poses-13.jpg')
    draw.text((1940, 60), 'Mouth3 relaxed-13', font=font(24), fill='black')
    for row, top in enumerate([90, 380, 670]):
        im = old.crop((1200, top, 1595, top+263))
        im.thumbnail((480, 480))
        canvas.paste(im, (1940, 100+row*480+100))
    draw.multiline_text((1940, 1550), 'Historical reference\n18.17 mm setback\n\nSection: front at left\nRed: tongue\nBlack: skin\n\nSame measurement windows:\nupper pad z .365 to .395\nchin z .322 to .358', font=font(21), fill='black', spacing=9)
    ref = Image.open('C:/dev/art-data/studio/research/hypnopet/mouth-rest-sheet.jpg').convert('RGB')
    ref.thumbnail((780, 1350))
    canvas.paste(ref, (2430, 100))
    draw.multiline_text((2440, 1500), 'Part A comparison\nRetained chin under upper lip\nSoft level corners, no opening\nNo puff or front width gain\n\nBuilder candidate, not owner approval.\nCollision counts are in candidate.json.\nA dark seam is not proof of lip contact.', font=font(22), fill='black', spacing=12)
    draw.text((15, 2020), 'Mouth: -1 wide, 0 approved open smile, 1 closed. Tension: 0 relaxed, 1 pressed. All current cells 480 px.', font=font(23), fill='black')
    out = run/f'closed-{candidate}.jpg'
    canvas.save(out, quality=94)
    print(out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--candidate', required=True)
    ap.add_argument('--audit', type=Path)
    compose(**vars(ap.parse_args()))
