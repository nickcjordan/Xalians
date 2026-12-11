"""Compare closed-mouth chin projection with retained rig poses and references."""
import argparse
import json
from pathlib import Path

import numpy as np


def section(points, triangles, labels, tongue):
    """Cut actual triangles at x=0, retaining provenance at each crossing."""
    q, t = np.asarray(points), np.asarray(triangles)
    t = t[(q[t, 0].min(1) <= 0) & (q[t, 0].max(1) > 0)]
    segments, parts, crossings = [], [], []
    for tri in t:
        p, hits, labs = q[tri], [], []
        for i, j in [(0, 1), (1, 2), (2, 0)]:
            if (p[i, 0] <= 0 < p[j, 0]) or (p[j, 0] <= 0 < p[i, 0]):
                hits.append(p[i]+(p[j]-p[i])*(-p[i, 0])/(p[j, 0]-p[i, 0]))
                labs.append(labels[tri[i]])
        if len(hits) == 2:
            segments.append(hits)
            parts.append(tongue if np.any(labels[tri] == tongue) else labels[tri[0]])
            crossings.extend(labs)
    return np.asarray(segments), np.asarray(parts), np.asarray(crossings)


def landmarks(segments, crossing_labels, mouth, tongue):
    """Use the research run's disclosed lip-pad and chin search windows."""
    q = segments.reshape(-1, 3)
    lab = crossing_labels
    upper = q[(lab == mouth) & (q[:, 2] > .365) & (q[:, 2] < .395) & (q[:, 1] < -.24)]
    chin = q[(lab != tongue) & (q[:, 2] >= .322) & (q[:, 2] <= .358) & (q[:, 1] < -.21)]
    pad, tip = upper[np.argmin(upper[:, 1])], chin[np.argmin(chin[:, 1])]
    return {'upperLipPad': pad.tolist(), 'chin': tip.tolist(),
            'chinSetbackMm': float(1000*(tip[1]-pad[1]))}


def compose(run, candidate, preview, baseline, build, reference, rig=None):
    from PIL import Image, ImageDraw
    from readiness.mouth_sheet import font
    source = np.load(build/'blockout.npz')
    keys = list(source['partKeys'])
    cols = [('Standby', baseline, 'standby-planning'),
            ('Tense 11', baseline, 'tense-closed-brace'),
            ('Rejected relaxed 11', baseline, 'closed-neutral-guard'),
            (f'New relaxed {candidate}', rig or preview, 'closed-neutral-guard')]
    sheet = Image.new('RGB', (2240, 1540), '#f5f5f5')
    draw = ImageDraw.Draw(sheet)
    draw.text((15, 10), f'Hypnopet relaxed-{candidate}: keep the chin, soften only the lips', fill='black', font=font(28))
    results = {}
    for col, (label, folder, pose) in enumerate(cols):
        x = col*400
        draw.text((x+10, 55), label, fill='black', font=font(22))
        for row, view in enumerate(['head-front', 'head-threequarter-left', 'head-side-left']):
            path = folder/'renders'/pose/(view+'.png') if col < 3 or rig else folder/'renders'/(view+'.png')
            im = Image.open(path).convert('RGBA').crop((100, 220, 670, 600))
            im.thumbnail((395, 280), Image.Resampling.LANCZOS)
            back = Image.new('RGBA', im.size, (245, 245, 245, 255))
            back.alpha_composite(im)
            sheet.paste(back.convert('RGB'), (x+(400-im.width)//2, 90+row*290))
        patch = np.load(folder/(pose+'-surface.npz') if col < 3 or rig else folder/'preview-surface.npz')
        labels = source['part_id'][patch['ids']]
        seg, parts, crossings = section(patch['target'], patch['triangles'], labels, keys.index('tongue'))
        result = landmarks(seg, crossings, keys.index('mouth'), keys.index('tongue'))
        results[label] = result
        def pixel(p):
            return (x+25+(p[1]+.29)*3500, 1390-(p[2]-.310)*4000)
        for line, part in zip(seg, parts):
            if np.all((line[:, 2] > .310) & (line[:, 2] < .412) & (line[:, 1] < -.190)):
                draw.line([pixel(p) for p in line], fill='red' if part == keys.index('tongue') else 'black', width=1)
        for name, color in [('upperLipPad', 'blue'), ('chin', 'green')]:
            a, b = pixel(result[name])
            draw.ellipse((a-4, b-4, a+4, b+4), fill=color)
        draw.text((x+10, 965), f"Chin setback: {result['chinSetbackMm']:.1f} mm", fill='black', font=font(20))
    ref = Image.open(reference).convert('RGB')
    ref.thumbnail((625, 1050), Image.Resampling.LANCZOS)
    sheet.paste(ref, (1605, 90))
    draw.multiline_text((1615, 1000), 'Resting-mouth photo reference\n\nChin retained under lip pads.\nSoft local seam, no forward puff.\n\nSections: front at left.\nBlue: upper lip pad (mouth label).\nGreen: leading chin, z .322 to .358.\nRed: tongue. Nose excluded from pad.\n\nThe inherited hairline slit persists.\nSampled collision proof is in rig metrics.\nNick judges the final look.', fill='black', font=font(19), spacing=8)
    draw.multiline_text((20, 1430), 'mouth: -1 wide, 0 unchanged smile, 1 closed.   mouthTension: 0 relaxed, 1 retained tense11.\nSection measurements use the same windows as eyeface1. A recipe parameter is not a final chin coordinate.', fill='black', font=font(21), spacing=8)
    draw.text((20, 1500), 'Baselines use saved pose scenes. The old handoff jaw-axis reset explains the research numbers; see report.', fill='black', font=font(18))
    sheet.save(run/f'poses-{candidate}.jpg', quality=95)
    (run/f'chin-{candidate}.json').write_text(json.dumps(results, indent=2)+'\n')
    return results


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for name in ['run', 'preview', 'baseline', 'build', 'reference', 'rig']:
        ap.add_argument('--'+name, type=Path, required=name != 'rig')
    ap.add_argument('--candidate', required=True)
    print(json.dumps(compose(**vars(ap.parse_args())), indent=2))
