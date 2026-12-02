"""Fit retained facial parts before their original cavity and socket operations."""
import copy
import hashlib
import json
from pathlib import Path

def fitted_source(config):
    """Edit fitted face parts while preserving the held reconstruction and eye parts."""
    prepared = json.loads(Path(config['materialSource']).read_text())
    for edit in config.get('partEdits', []):
        original = prepared['parts'][edit['index']]
        if original['part'] not in ('mouth', 'chin', 'nose', 'bridge', 'tongue'):
            raise ValueError('Only fitted facial parts can be edited')
        if edit['part']['part'] != original['part']:
            raise ValueError('A fitted edit cannot change its anatomical group')
        prepared['parts'][edit['index']] = copy.deepcopy(edit['part'])
    for index in sorted(config.get('removeParts', []), reverse=True):
        part = prepared['parts'][index]
        if (part['part'] != 'mouth' or part['kind'] != 'stencil'
                or part.get('op') != 'carve' or part['params'].get('plane') != 'yz'):
            raise ValueError('Only an obsolete side mouth opening can be removed')
        prepared['parts'].pop(index)
    for part in config.get('additionalParts', []):
        if part['part'] not in ('mouth', 'chin', 'nose', 'bridge') or part.get('op', 'add') != 'add':
            raise ValueError('Fitted supports must be regular facial additions')
        prepared['parts'].append(copy.deepcopy(part))
    return prepared


def write_grids(source, config, prefix):
    """Replace the old snout repair pair rather than letting its cut clip new material."""
    from recon.snout_fit import write_grids as write_snout
    prepared = fitted_source(config)
    path = Path(str(prefix)+'-source.json')
    path.write_text(json.dumps(prepared, indent=1))
    snout = copy.deepcopy(source['oralReview'])
    snout['sourceSpec'] = path.as_posix()
    snout.pop('grids', None)
    snout.pop('sourceSha256', None)
    return {**config, 'assemblySource': path.as_posix(),
            'snout': write_snout(prepared, snout, prefix)}


def apply(source, config):
    """Use one fitted source and one final repair pair, preserving its source hash."""
    from recon.snout_fit import apply as apply_snout
    raw = Path(config['assemblySource']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != config['snout']['sourceSha256']:
        raise ValueError('Fitted source changed after the snout field was sampled')
    return apply_snout(json.loads(raw), config['snout'])
