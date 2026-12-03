"""Compose the mouth pose sheet, motion preview and labeled midline section."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


BG = (245, 245, 245)


def font(size):
    try:
        return ImageFont.truetype('arial.ttf', size)
    except OSError:
        return ImageFont.load_default()


def cell(path, size=440, crop=None):
    im = Image.open(path).convert('RGBA')
    if crop:
        im = im.crop(crop)
    im.thumbnail((size, size), Image.Resampling.LANCZOS)
    result = Image.new('RGB', (size, size), BG)
    rgba = Image.new('RGBA', im.size, BG+(255,))
    rgba.alpha_composite(im)
    result.paste(rgba.convert('RGB'), ((size-im.width)//2, (size-im.height)//2))
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rig', type=Path, required=True)
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--candidate', required=True)
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--reference', type=Path, required=True)
    a = ap.parse_args()
    metrics = json.loads((a.rig/'metrics.json').read_text())
    sheet = Image.new('RGB', (1760, 2980), BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 16), 'Hypnopet '+a.candidate+': smile, neutral action face, rigid blink and wider jaw',
              font=font(27), fill='black')
    views = ['head-front', 'head-threequarter-left', 'head-side-left']
    names = ['standby-planning', 'closed-neutral-guard', 'attack-signature-charge',
             'hit-knockout', 'wide-open-cry-bite']
    labels = ['Standby / planning', 'Closed / neutral / guard', 'Attack / signature / charge',
              'Hit / knockout response', 'Wide open / cry / bite']
    for row, (name, label) in enumerate(zip(names, labels)):
        y = 65+row*480
        if row == 0:
            sheet.paste(cell(a.reference, crop=(200, 170, 950, 920)), (0, y+30))
            draw.text((15, y), 'Approved clay reference', font=font(21), fill='black')
        for col, view in enumerate(views):
            x = (col+1)*440 if row == 0 else col*440
            sheet.paste(cell(a.rig/'renders'/name/(view+'.png')), (x, y+30))
            draw.text((x+15, y), label if col == 0 else view.removeprefix('head-'), font=font(21), fill='black')
        if row:
            m = metrics['poses'][name]
            lines = [label, '', f"Mouth {m['controls']['mouth']:g} / blink {m['controls']['blink']:g}",
                     f"New pairs: {m['newIntersectingPairs']}",
                     f"Lip contact: {m['lipContactCandidates']}",
                     f"Other faults: {m['tongueOrOtherFaultPairs']}",
                     f"Crushed area: {100*m['crushedShare']:.5f}%",
                     f"Stretched area: {100*m['stretchedShare']:.6f}%"]
            draw.multiline_text((1340, y+60), '\n'.join(lines), font=font(21), fill='black', spacing=9)
    for col, name in enumerate(['quarter-close', 'half-close', 'three-quarter-close']):
        y = 2465
        sheet.paste(cell(a.rig/'renders'/name/'head-front.png'), (col*440, y+30))
        draw.text((col*440+15, y), name.replace('-', ' '), font=font(21), fill='black')
    draw.multiline_text((1340, 2510), 'One mouth control\n-1 wide, 0 smile, 1 closed\n\nRegenerated dense corrective\nNo stored vertex indices\n\nSee metrics.json for the\ncontinuous motion samples.',
                        font=font(21), fill='black', spacing=9)
    sheet.save(a.run/('poses-'+a.candidate.removeprefix('mouth-')+'.jpg'), quality=94)
    order = ['standby-planning', 'quarter-close', 'half-close', 'three-quarter-close',
             'closed-neutral-guard', 'three-quarter-close', 'half-close', 'quarter-close']
    frames = [cell(a.rig/'renders'/name/'head-front.png', size=480) for name in order]
    frames[0].save(a.run/('motion-'+a.candidate.removeprefix('mouth-')+'.gif'), save_all=True,
                   append_images=frames[1:], duration=140, loop=0)
    z = np.load(a.rig/'closed-neutral-guard-surface.npz')
    source = np.load(a.build/'blockout.npz')
    q, triangles = z['target'], z['triangles']
    labels = source['part_id'][z['ids']]
    tongue = list(source['partKeys']).index('tongue')
    section = Image.new('RGB', (1100, 850), 'white')
    d = ImageDraw.Draw(section)
    cut = triangles[(q[triangles, 0].min(1) <= 0) & (q[triangles, 0].max(1) > 0)]
    for triangle in cut:
        points, crossings = q[triangle], []
        for i, j in [(0, 1), (1, 2), (2, 0)]:
            if points[i, 0]*points[j, 0] < 0:
                v = points[i]+(points[j]-points[i])*(-points[i, 0])/(points[j, 0]-points[i, 0])
                crossings.append((100+(v[1]+.29)*8500, 780-(v[2]-.330)*12000))
        if len(crossings) == 2:
            d.line(crossings, fill=(180, 35, 30) if np.any(labels[triangle] == tongue) else 'black', width=2)
    d.text((20, 15), 'Closed midline section: tongue red, skin black. Front at left.', font=font(21), fill='black')
    section.save(a.run/('section-'+a.candidate.removeprefix('mouth-')+'.png'))


if __name__ == '__main__':
    main()
