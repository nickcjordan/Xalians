"""Frozen full-set profile helpers shared by sprite metadata tools."""
import json
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text()) if path else None


def clips(profile):
    result = {}
    for name, config in profile['clips'].items():
        contract = dict(config)
        if 'travelM' in config:
            contract['travel'] = dict(distanceM=config['travelM'])
        result[name] = dict(src=config['source'], frames=config['frameCount'], contract=contract)
    return result


def cell_point(uv, image_size, cell):
    """Normalize by actual width/height, reduce, and pad square sources once on the left."""
    w, h = image_size
    cw, ch = cell
    rendered_w = w*ch/h
    pad = cw-rendered_w
    if pad < -1e-6:
        raise ValueError('Source is wider than the species cell')
    return [round(uv[0]*rendered_w+pad, 3), round(uv[1]*ch, 3)]
