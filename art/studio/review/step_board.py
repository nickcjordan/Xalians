"""Before and after crops for a chain of builds, one change per step, cropped to where each step changed.

The owner judges one change at a time (Hypnopet lesson 29). Given clay renders of a chain of builds (each step adds one
change to the one before), this finds the views where each step changed most and writes a before and after image of
each, cropped to the changed region. Optional reference images are placed beside them.

Usage:
  python step_board.py --renders <dir with one folder per build, each holding <view>.png> \
      --chain sculpt-254,sculpt-321,sculpt-322 --views head-front,front,side-left,back --out <dir> [--top 2]
"""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def changed(a, b, threshold=18):
    """Pixels where two renders of the same view differ by more than threshold in any channel."""
    return np.abs(np.asarray(a, float)-np.asarray(b, float)).max(2) > threshold


def crop_box(mask, size, pad=1.4, margin=90, smallest=260):
    """A square box around the changed pixels, clamped inside the image; the whole image when nothing changed."""
    width, height = size
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return (0, 0, width, height)
    cx, cy = (xs.min()+xs.max())/2, (ys.min()+ys.max())/2
    side = min(max(max(xs.max()-xs.min(), ys.max()-ys.min())*pad+margin, smallest), width, height)
    x0 = int(min(max(cx-side/2, 0), width-side))
    y0 = int(min(max(cy-side/2, 0), height-side))
    return (x0, y0, x0+int(side), y0+int(side))


def labelled_row(items, height=560):
    """Images side by side at one height, each with its label above."""
    try:
        font = ImageFont.truetype('arial.ttf', 28)
    except OSError:
        font = ImageFont.load_default()
    images = [im.resize((int(im.width*height/im.height), height), Image.LANCZOS) for im, _ in items]
    out = Image.new('RGB', (sum(i.width for i in images)+14*(len(images)-1), height+44), 'white')
    draw = ImageDraw.Draw(out)
    x = 0
    for (_, label), im in zip(items, images):
        out.paste(im, (x, 44))
        draw.text((x+4, 8), label, fill=(40, 40, 48), font=font)
        x += im.width+14
    return out


def board(renders, chain, views, out, top=2, refs=None):
    renders, out = Path(renders), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for before, after in zip(chain, chain[1:]):
        ranked = []
        for view in views:
            a, b = renders/before/f'{view}.png', renders/after/f'{view}.png'
            if a.exists() and b.exists():
                a, b = Image.open(a).convert('RGB'), Image.open(b).convert('RGB')
                mask = changed(a, b)
                ranked.append((int(mask.sum()), view, a, b, mask))
        ranked.sort(key=lambda r: -r[0])
        summary[after] = [(view, count) for count, view, *_ in ranked]
        for count, view, a, b, mask in ranked[:top]:
            if count == 0:
                continue
            box = crop_box(mask, a.size)
            items = [(a.crop(box), before), (b.crop(box), after)]
            if refs and view in refs:
                items.append((Image.open(refs[view]).convert('RGB'), 'reference'))
            labelled_row(items).save(out/f'{after}-{view}.jpg', quality=86)
    (out/'steps.json').write_text(json.dumps(summary, indent=1))
    return summary


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--renders', required=True)
    ap.add_argument('--chain', required=True)
    ap.add_argument('--views', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--top', type=int, default=2)
    ap.add_argument('--refs', help='JSON object mapping a view to a reference image')
    a = ap.parse_args()
    refs = json.loads(Path(a.refs).read_text()) if a.refs else None
    print(json.dumps(board(a.renders, a.chain.split(','), a.views.split(','), a.out, a.top, refs)))
