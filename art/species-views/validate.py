"""Validate source-bound manifests and evidence without inventing missing fields."""
import hashlib
import json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from common import VIEWS, digest, read_json


def schema_errors(value, name):
    schema=read_json(Path(__file__).parent/f'{name}.schema.json')
    return [f'{"/".join(map(str,e.absolute_path))}: {e.message}'
            for e in Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(value)]


def file_path(base, record):
    path=Path(record['path'])
    return path if path.is_absolute() else Path(base)/path


def verify_files(value, base):
    """Check every declared artifact, including nested generation input files."""
    errors=[]
    if isinstance(value,dict):
        if set(value)=={'path','sha256'}:
            path=file_path(base,value)
            try:
                if digest(path)!=value['sha256']: errors.append(f'Hash mismatch: {path}')
            except OSError: errors.append(f'Missing artifact: {path}')
        else:
            for v in value.values(): errors.extend(verify_files(v,base))
    elif isinstance(value,list):
        for v in value: errors.extend(verify_files(v,base))
    return errors


def inventory_digest(manifest):
    """Bind approval to immutable content, excluding report/status/approval fields."""
    value={k:v for k,v in manifest.items() if k not in ('approval','status','checks')}
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def validate(manifest, base):
    errors=schema_errors(manifest,'manifest')
    if errors: return errors,None,None
    errors.extend(verify_files(manifest,base))
    try:
        inv=read_json(file_path(base,manifest['sourceInventory']))
        ann=read_json(file_path(base,manifest['annotations']))
    except (OSError,ValueError) as e:
        return errors+[str(e)],None,None
    ie=schema_errors(inv,'source-inventory'); ae=schema_errors(ann,'annotations')
    errors.extend(ie+ae)
    if ie or ae: return errors,None,None
    errors.extend(verify_files(inv,base)+verify_files(ann,base))
    if inv['species']!=manifest['species']: errors.append('Source species mismatch')
    if ann['sourceInventory']!=manifest['sourceInventory']: errors.append('Annotation source binding mismatch')
    if inv['reading']!=manifest['reading']['file']: errors.append('Source reading mismatch')
    if manifest['reading']['approval']['artifactDigest']!=inv['reading']['sha256']:
        errors.append('Reading approval is stale')
    for key in ('requiredLandmarks','partIds'):
        if len(inv[key])!=len(set(inv[key])): errors.append(f'Duplicate source {key}')
    feature_ids=[f['id'] for f in inv['features']]
    if len(feature_ids)!=len(set(feature_ids)): errors.append('Duplicate source features')
    if sorted(f['id'] for f in ann['frontFeatures'])!=sorted(feature_ids):
        errors.append('Missing or duplicate source feature correspondence')
    exception=inv['eyeException']
    if exception:
        abstract={f['id'] for f in inv['features'] if f['interpretation']=='abstract-eyes'}
        if set(exception['featureIds'])!=abstract or len(abstract)!=2:
            errors.append('Eye exception must bind exactly two authored abstract eyes')
        if exception['approval']['artifactDigest']!=inv['reading']['sha256']:
            errors.append('Eye exception approval is stale')
    w=manifest['canvas']['width'];h=manifest['canvas']['height']
    for f in inv['features']:
        x,y=f['point'];x0,y0,x1,y1=f['box']
        if not(0<=x0<=x<x1<=w and 0<=y0<=y<y1<=h): errors.append('Invalid source feature region')
    generation_ids=[g['id'] for g in manifest['generations']]
    if len(generation_ids)!=len(set(generation_ids)): errors.append('Duplicate generation IDs')
    for v in manifest['views']:
        if v['angle']!=VIEWS[v['name']]: errors.append('Angle does not match view name')
        if v['generationId'] not in generation_ids: errors.append('Unknown generation ID')
        if set(v['landmarks'])!=set(inv['requiredLandmarks']): errors.append('Landmark inventory mismatch')
        if set(v['parts'])!=set(inv['partIds']): errors.append('Part inventory mismatch')
        if not 0<=v['bodyAxisX']<w: errors.append('Body axis outside canvas')
        for item in list(v['parts'].values())+list(v['landmarks'].values()):
            if item['visibility']=='occluded':
                if item['occluder'] not in inv['partIds']: errors.append('Unknown occluder')
                elif v['parts'][item['occluder']]['visibility']!='visible': errors.append('Occluder is not visible')
            elif 'row' in item and not 0<=item['row']<h: errors.append('Landmark row out of bounds')
            elif 'point' in item and not(0<=item['point'][0]<w and 0<=item['point'][1]<h): errors.append('Part point out of bounds')
    for f in ann['frontFeatures']:
        if not(0<=f['point'][0]<w and 0<=f['point'][1]<h): errors.append('Feature point out of bounds')
    if manifest['status']=='approved':
        if manifest['approval'] is None or manifest['approval']['artifactDigest']!=inventory_digest(manifest):
            errors.append('Missing or stale pack approval')
    elif manifest['approval'] is not None: errors.append('Unapproved status must have null pack approval')
    return errors,inv,ann
