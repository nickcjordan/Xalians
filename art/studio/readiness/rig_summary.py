"""Build sprite and close-up review boards from rig_test and rig_details renders."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw

from rig_sheet import cell, font, on_white


def board(paths, labels, out, size=420, columns=3):
    rows = (len(paths)+columns-1)//columns
    gap = 26 if size == 192 else 30
    image = Image.new('RGB', (size*columns, (size+gap)*rows), 'white')
    draw = ImageDraw.Draw(image)
    for index, (path, label) in enumerate(zip(paths, labels)):
        x, y = (index % columns)*size, (index//columns)*(size+gap)
        image.paste(on_white(path).convert('RGB').resize((size, size), Image.Resampling.LANCZOS), (x, y))
        draw.text((x+5, y+size+5), label, fill='black', font=font(12 if size == 192 else 14))
    image.save(out, quality=95)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--audit', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    metrics = json.loads((a.audit/'metrics.json').read_text())
    rows = list(metrics['poses'])
    views = ['side', 'threequarter', 'front']
    # Keep rig2's three columns and 192 pixel sprites, adding the new probe rows.
    board([a.audit/'renders'/f'{row}-{view}.png' for row in rows for view in views],
          [row+' '+view for row in rows for view in views], a.out/'sprites.jpg', size=192)
    board([a.audit/'renders'/f'extreme-{view}.png' for view in metrics.get('auditViews',
              ['side', 'side-right', 'front', 'back', 'threequarter', 'threequarter-right', 'rear-threequarter', 'top'])],
          ['side', 'side-right', 'front', 'back', 'threequarter', 'threequarter-right', 'rear-threequarter', 'top'],
          a.out/'extreme-eight-sprites.jpg', size=192, columns=4)
    if (a.audit/'details').is_dir():
        face = ['look', 'mouth-open', 'mouth-closed', 'look-blink', 'look-half-blink', 'head-turn-left', 'head-turn-right',
                'head-turn-left-blink', 'head-turn-right-blink']
        board([a.audit/'details'/f'face-{row}-{view}.png' for row in face for view in views],
              [row+' '+view for row in face for view in views], a.out/'face-poses.jpg')
        paths = [a.audit/'details'/f'hip-tail-{v}-clay.png' for v in ['back', 'rear-threequarter', 'side']]
        labels = ['extreme hip / tail '+v for v in ['back', 'rear-threequarter', 'side']]
        paths += [a.audit/'details'/f'ear-extreme-{v}-clay.png' for v in ['front', 'back', 'threequarter']]
        labels += ['extreme ear root '+v for v in ['front', 'back', 'threequarter']]
        board(paths, labels, a.out/'extreme-close.jpg')
        board([a.audit/'details'/f'ear-{row}-{view}.png' for row in ['rest', 'look', 'extreme']
               for view in ['front', 'back', 'threequarter']],
              [row+' ear root '+view+' / curvature' for row in ['rest', 'look', 'extreme']
               for view in ['front', 'back', 'threequarter']], a.out/'ear-root-comparison.jpg')
        board([a.audit/'details'/f'hip-tail-{v}.png' for v in ['back', 'rear-threequarter', 'side']]
              +[a.audit/'details'/f'ear-extreme-{v}.png' for v in ['front', 'back', 'threequarter']],
              [label+' / curvature' for label in labels], a.out/'extreme-curvature-close.jpg')
    for kind in ['clay', 'distort', 'bleed', 'bones']:
        selected = ['rest'] if kind == 'bones' else rows
        size = 360
        sheet = Image.new('RGB', (3*size, len(selected)*(size+30)), 'white')
        draw = ImageDraw.Draw(sheet)
        for ri, row in enumerate(selected):
            for ci, view in enumerate(views):
                x, y = ci*size, ri*(size+30)
                sheet.paste(cell(a.audit, row, view, kind).resize((size, size), Image.Resampling.LANCZOS), (x, y))
                draw.text((x+5, y+size+5), row+' '+view, fill='black', font=font(14))
        sheet.save(a.out/(kind+'.jpg'), quality=94)


if __name__ == '__main__':
    main()
