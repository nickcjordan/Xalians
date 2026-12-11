"""Package measured native-rig frames into the requested review artifacts."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw
from readiness.hypnopet_actions import DEFINITIONS
from readiness.mouth_sheet import font


def opaque(path):
    im = Image.open(path).convert('RGBA')
    back = Image.new('RGBA', im.size, '#f5f5f5')
    back.alpha_composite(im)
    return back.convert('RGB')


def gif(frames, path, durations):
    palette = frames[0].quantize(colors=256)
    sequence = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    sequence[0].save(path, save_all=True, append_images=sequence[1:], duration=durations,
                     loop=0, disposal=2, optimize=False)


def compose(run, renders):
    manifest = json.loads((renders/'render-manifest.json').read_text())
    breath = []
    for index, row in enumerate(manifest['breathing']):
        frame = Image.new('RGB', (1344, 530), '#f5f5f5')
        draw = ImageDraw.Draw(frame)
        x = 0
        for view in ['front', 'threequarter']:
            im = opaque(renders/row[view])
            for size in [192, 480]:
                draw.text((x+8, 8), f'{view}, {size} px', fill='black', font=font(16))
                frame.paste(im.resize((size, size), Image.Resampling.LANCZOS), (x, 40))
                x += size
        breath.append(frame)
    gif(breath*3, run/'breathing.gif', ([80, 80, 90]*10)*3)
    sheet = Image.new('RGB', (1920, 85+len(DEFINITIONS)*410), '#f5f5f5')
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 10), 'Hypnopet: mouth before motion, breathing after settling', fill='black', font=font(30))
    draw.text((16, 48), 'Existing body pose examples. Closed candidate 10; residual jaw line and dark corners disclosed in report.', fill='black', font=font(20))
    for row, (action, frames) in enumerate(manifest['sheet'].items()):
        y = 85+row*410
        draw.text((12, y), f'{DEFINITIONS[action][0]} | {DEFINITIONS[action][2]:.1f} s', fill='black', font=font(25))
        for col, item in enumerate(frames):
            x = col*320
            im = opaque(renders/item['image']).resize((320, 320), Image.Resampling.LANCZOS)
            sheet.paste(im, (x, y+38))
            c = item['controls']
            draw.text((x+6, y+360), f"m {c['mouth']:+.2f}  tension {c['mouthTension']:.2f}  blink {c['blink']:.2f}", fill='black', font=font(16))
            draw.text((x+6, y+383), f"time {item['normalized']:.2f}  breath phase {c['breath']:.2f}", fill='black', font=font(15))
    sheet.save(run/'actions.jpg', quality=94)
    for action, paths in manifest['gifs'].items():
        frames = []
        for path in paths:
            frame = opaque(renders/path)
            draw = ImageDraw.Draw(frame)
            draw.rectangle((0, 0, 480, 27), fill='#f5f5f5')
            draw.text((8, 4), DEFINITIONS[action][0], fill='black', font=font(18))
            frames.append(frame)
        durations = [80, 80, 90]*(len(frames)//3)+[80]*(len(frames)%3)
        gif(frames, run/f'actions-{action}.gif', durations)
    options = Image.new('RGB', (960, 550), '#f5f5f5')
    draw = ImageDraw.Draw(options)
    for col, (key, label) in enumerate([('closed-primary', "Nick's rule: closed"),
                                       ('open-alternative', 'Open-mouth alternative, undecided')]):
        x = col*480
        options.paste(opaque(renders/manifest['runOptions'][key]), (x, 45))
        draw.text((x+10, 10), label, fill='black', font=font(22))
    draw.text((14, 526), 'Same stride body pose and camera. The open option is shown for a later owner decision.', fill='black', font=font(18))
    options.save(run/'run-mouth-options.jpg', quality=95)
    # Direct inspection board for the complete breathing cycle.
    contact = Image.new('RGB', (1344, 4*530), '#f5f5f5')
    for row, index in enumerate([0, 7, 15, 22]):
        contact.paste(breath[index], (0, row*530))
    contact.save(run/'breathing-contact.jpg', quality=94)
    print('PACKAGED breathing.gif, actions.jpg, six action GIFs, run options, breathing contact sheet')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--renders', type=Path, required=True)
    compose(**vars(ap.parse_args()))
