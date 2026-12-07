"""Source-level softening of authored muzzle and chin masses."""
import copy


def apply_source_edits(spec, edits):
    """Apply explicit primitive edits only when each source selector is unique."""
    result=copy.deepcopy(spec)
    for edit in edits:
        def matches(part):
            for key,value in edit['match'].items():
                actual=part.get('params',{}).get(key[7:]) if key.startswith('params.') else part.get(key,'add' if key=='op' else None)
                if actual!=value:
                    return False
            return True
        found=[part for part in result['parts'] if matches(part)]
        if len(found)!=1:
            raise ValueError('A source edit must match exactly one primitive')
        found[0]['params']=copy.deepcopy(edit['params'])
    return result


def soften_face_sources(spec, blend_factor=2.5, reshape=False, pad_blend_factor=None,
                        support_blend_factor=None, cheek_blend_factor=None):
    """Broaden source unions, optionally lowering pad and chin prominence.

    Carves, lip sweeps, tongue, nose and independent eye anatomy are retained.
    Rebuild dependent caches after an edit, then fair the new native surface.
    Unchanged primitive definitions alone do not prove unchanged anatomy.
    """
    if blend_factor<1:
        raise ValueError('The face blend factor must be at least one')
    result=copy.deepcopy(spec)
    for part in result['parts']:
        if part['part'] not in ('mouth','chin') or part['kind']!='mass':
            continue
        if part.get('op','add') not in ('add','add-after'):
            continue
        factor=pad_blend_factor if pad_blend_factor is not None and part['part']=='mouth' and part.get('op')=='add-after' else blend_factor
        if part['part']=='mouth' and part.get('op','add')=='add':
            override=cheek_blend_factor if part.get('mirror') else support_blend_factor
            if override is not None:
                factor=override
        part['blend']=part.get('blend',.03)*factor
        if not reshape:
            continue
        params=part['params']
        if part['part']=='chin':
            params['radii'][0]*=1.25
            params['radii'][1]*=.75
            params['center'][1]+=.002
        elif part.get('op')=='add-after' and abs(params['center'][0])>.005:
            params['radii'][0]*=1.22
            params['radii'][1]*=.78
            params['center'][1]+=.002
    return result
