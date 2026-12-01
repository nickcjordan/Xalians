"""Build the full-set offline review page from packed v2 sheets and the actual reader."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
READER = ROOT/'art/creature-motion-pilot/runtime/atlas-player-v2.mjs'
RULES = READER.parent/'atlas-clip-rules.mjs'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(sprites, proof):
    sprites, proof = Path(sprites), Path(proof)
    atlas = sprites/'atlas'
    manifest = json.loads((atlas/'manifest.json').read_text())
    assert manifest['format'] == 'xalians-frame-atlas-v2'
    assert len(manifest['clips']) == 17 and sum(c['frameCount'] for c in manifest['clips'].values()) == 437
    out = sprites/'player'
    if out.exists() and any(out.iterdir()):
        raise ValueError('Archive the superseded player before rebuilding')
    (out/'sheets').mkdir(parents=True, exist_ok=True)
    sheets = sorted({side['sheet'] for clip in manifest['clips'].values() for side in clip['facings'].values()})
    for name in sheets:
        assert Path(name).name == name
        assert sha(atlas/name) == manifest['files'][name]
        shutil.copyfile(atlas/name, out/'sheets'/name)
    reader = READER.read_text(encoding='utf-8')
    reader = reader.replace("import { playbackIssue, frameVisibilityIssue } from './atlas-clip-rules.mjs';", RULES.read_text(encoding='utf-8'))
    # The offline page loads relative images only. Exclude the unused network loader.
    reader, removed = re.subn(r'export async function loadAtlas\(manifestUrl\) \{.*?^\}', '', reader, flags=re.S | re.M)
    assert removed == 1
    reader = re.sub(r'\bexport\s+', '', reader)
    template = (HERE/'atlas2_player.html').read_text(encoding='utf-8')
    page = template.replace('__READER__', reader).replace('__MANIFEST__', json.dumps(manifest).replace('</', '<\\/'))
    assert '__READER__' not in page and '__MANIFEST__' not in page
    assert not re.search(r'\b(?:fetch|import)\s*\(', page)
    assert not re.search(r'^\s*import\s', page, re.M)
    (out/'index.html').write_text(page, encoding='utf-8')
    result = dict(page=str(out/'index.html'), pageSha256=sha(out/'index.html'),
                  manifestSha256=sha(atlas/'manifest.json'), readerSha256=sha(READER), rulesSha256=sha(RULES),
                  templateSha256=sha(HERE/'atlas2_player.html'), excludedReaderFunction='loadAtlas (unused network loader)',
                  sheets={name: sha(out/'sheets'/name) for name in sheets}, networkDependencies=0)
    proof.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'sheets'}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sprites', type=Path)
    parser.add_argument('--proof', type=Path, required=True)
    args = parser.parse_args()
    build(args.sprites, args.proof)
