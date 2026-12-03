"""Close comparisons of resting and braced mouths, with action and clay views."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw
import numpy as np
from readiness.mouth_sheet import BG, cell, font


def compose(run, candidate, preview, baseline, rig=None, reference=None):
    endpoint_actions = (preview/'actions/attack/head-front.png').exists()
    sheet = Image.new('RGB', (1500, 2110 if rig or endpoint_actions else 1230), BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 12), f'Hypnopet relaxed-{candidate}: resting lips and retained candidate11 tension',
              fill='black', font=font(25))
    columns = [('Standby / smile', baseline/'renders/standby-planning'),
               ('Tense / braced candidate11', baseline/'renders/closed-neutral-guard'),
               ('Relaxed / neutral / guard / charge', preview/'renders')]
    if rig:
        columns = [(columns[0][0], rig/'renders/standby-planning'),
                   (columns[1][0], rig/'renders/tense-closed-brace'),
                   (columns[2][0], rig/'renders/closed-neutral-guard')]
    def picture(path, x, y, label, view):
        crop = (140, 245, 665, 585) if view == 'head-front' else (100, 220, 650, 580)
        im = Image.open(path).convert('RGBA').crop(crop)
        im.thumbnail((480, 345), Image.Resampling.LANCZOS)
        back = Image.new('RGBA', im.size, BG+(255,))
        back.alpha_composite(im)
        sheet.paste(back.convert('RGB'), (x+(500-im.width)//2, y+32))
        draw.text((x+12, y), label, fill='black', font=font(20))
    for row, view in enumerate(['head-front', 'head-threequarter-left']):
        for col, (label, folder) in enumerate(columns):
            picture(folder/(view+'.png'), col*500, 60+row*380, label, view)
    if rig or endpoint_actions:
        actions = [('Charge / relaxed' if rig else 'Attack / relaxed preview', 'attack-signature-charge'),
                   ('Attack / tense (preferred)' if rig else 'Attack / tense comparison', 'attack-tense'),
                   ('Hit / knockout / tense', 'hit-knockout')]
        for row, view in enumerate(['head-front', 'head-threequarter-left']):
            for col, (label, name) in enumerate(actions):
                folder = (rig/'renders'/name if rig else
                          preview/'actions/attack' if col == 0 else
                          baseline/'renders/attack-signature-charge' if col == 1 else
                          baseline/'renders/hit-knockout')
                picture(folder/(view+'.png'), col*500, 830+row*380, label, view)
        metrics = json.loads(((rig or baseline)/'metrics.json').read_text())
        for col, name in enumerate(['closed-neutral-guard', 'attack-tense', 'hit-knockout']):
            m = (metrics['poses'][name] if rig else
                 json.loads((preview/'preview-metrics.json').read_text()) if col == 0 else
                 metrics['poses']['attack-signature-charge' if col == 1 else 'hit-knockout'])
            draw.multiline_text((col*500+12, 1600),
                f"{name}\nNew pairs {m['newIntersectingPairs']}\nCrushed {100*m['crushedShare']:.5f}% / stretched {100*m['stretchedShare']:.6f}%",
                fill='black', font=font(17), spacing=5)
        y = 1765
        if not rig:
            draw.text((510, y+270), 'Endpoint + rigid-lid previews. Full control proof belongs to the selected rig.',
                      fill='black', font=font(16))
    else:
        draw.text((16, 825), 'Endpoint preview. Combined action/lid verification pending.', fill='black', font=font(22))
        y = 895
    if reference:
        sheet.paste(cell(reference, size=320, crop=(200, 170, 950, 920)), (0, y))
        draw.text((12, y-25), 'Approved clay reference', fill='black', font=font(22))
    draw.multiline_text((510, y+20), 'mouth: -1 wide, 0 unchanged smile, 1 closed\nmouthTension: 0 relaxed, 1 retained tense11\nblink: 0 open, 0.5 attack, 1 hit\n\nInherited hairline slit remains; see report.\nMetrics and full motion samples accompany the rig.',
                        fill='black', font=font(22), spacing=8)
    sheet.save(run/f'poses-{candidate}.jpg', quality=94)


def auxiliary(rig, run, candidate, build):
    """Save actual pose frames and the mouth's anatomical midline section."""
    order = ['wide-open-cry-bite', 'standby-planning', 'quarter-close', 'half-close',
             'three-quarter-close', 'closed-neutral-guard', 'tense-closed-brace',
             'attack-signature-charge', 'hit-knockout', 'closed-neutral-guard',
             'three-quarter-close', 'half-close', 'quarter-close', 'standby-planning']
    frames = [cell(rig/'renders'/name/'head-front.png', size=480) for name in order]
    frames[0].save(run/f'motion-{candidate}.gif', save_all=True, append_images=frames[1:],
                   duration=180, loop=0)
    patch = np.load(rig/'closed-neutral-guard-surface.npz')
    source = np.load(build/'blockout.npz')
    q, triangles = patch['target'], patch['triangles']
    labels = source['part_id'][patch['ids']]
    tongue = list(source['partKeys']).index('tongue')
    section = Image.new('RGB', (1100, 850), 'white')
    draw = ImageDraw.Draw(section)
    cut = triangles[(q[triangles, 0].min(1) <= 0) & (q[triangles, 0].max(1) > 0)]
    for triangle in cut:
        points, crossings = q[triangle], []
        for i, j in [(0, 1), (1, 2), (2, 0)]:
            if points[i, 0]*points[j, 0] < 0:
                v = points[i]+(points[j]-points[i])*(-points[i, 0])/(points[j, 0]-points[i, 0])
                crossings.append((100+(v[1]+.29)*8500, 780-(v[2]-.310)*8500))
        if len(crossings) == 2:
            draw.line(crossings, fill=(180, 35, 30) if np.any(labels[triangle] == tongue) else 'black', width=2)
    draw.rectangle((0, 0, 1100, 50), fill='white')
    draw.text((20, 15), 'Relaxed midline: tongue red, skin black. Front at left. Inherited slit remains.',
              font=font(21), fill='black')
    section.save(run/f'section-{candidate}.png')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for name in ['run', 'preview', 'baseline', 'rig', 'reference']:
        ap.add_argument('--'+name, type=Path, required=name in ['run', 'preview', 'baseline'])
    ap.add_argument('--candidate', required=True)
    a = ap.parse_args()
    compose(a.run, a.candidate, a.preview, a.baseline, a.rig, a.reference)
