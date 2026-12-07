"""Regenerate one ordered face from current support, mouth and orbital sources."""
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates

import parts
from parts.common import smin, smax
from recon.face_blend import soften_face_sources
from recon.grid_warp import smooth01, trilinear
from recon.radial_surround import sections, section_field
from recon.snout_fit import inverse


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def split_source(spec, config):
    """Remove former facial results and keep the ear root as upstream support.

    The ear-root field is an explicit immutable input, evaluated before the
    changed facial primitives. Old mouth and eye result grids never enter the
    current face. Independent balls and caps are installed by the last repair.
    """
    result = soften_face_sources(spec, config.get('blendFactor', 2.5),
                                 config.get('reshape', True), config.get('padBlendFactor'),
                                 config.get('supportBlendFactor'), config.get('cheekBlendFactor'))
    base, face = [], []
    for p in result['parts']:
        key, kind, op = p['part'], p['kind'], p.get('op', 'add')
        if p.get('separate') or key in ('eyes', 'lids'):
            continue
        if key == 'head' and op == 'carve':
            continue
        if key == 'mouth' and kind == 'grid':
            continue
        if key == 'nose':
            continue
        if key in ('mouth', 'chin', 'tongue', 'bridge', 'head'):
            if config.get('supportBeforeAperture', True):
                if key == 'mouth' and kind == 'mass' and op == 'add-after':
                    p['op'] = 'add'
                    p['role'] = 'aperture-roof-support'
                if key == 'chin' and kind == 'sweep' and not p.get('mirror'):
                    p['op'] = 'add'
                    p['blend'] *= config.get('lipSupportBlendFactor', 2.5)
                    for point in p['params']['points']:
                        point[4] *= config.get('lipSupportDepthFactor', .75)
            face.append(p)
        else:
            if (config.get('cleanBodyFace') and key == 'body' and kind == 'grid'
                    and op == 'add'):
                p['params'].setdefault('cuts', []).append(dict(
                    center=[0., -.240, .420], radii=[.150, .095, .130], blend=.012))
            base.append(p)
    if config.get('skullSupport', True):
        face.insert(0, dict(part='head', kind='mass', blend=.018,
            params=dict(center=[0., -.150, .436],
                        radii=config.get('skullRadii', [.114, .081, .081]))))
    if config.get('cleanBodyFace'):
        face.insert(1, dict(part='head', kind='mass', blend=.025,
                           params=copy.deepcopy(config.get('jaw', dict(
                               center=[0., -.149, .385], radii=[.098, .078, .074])))))
    # Extra edits are authored source parameters, never saved surface samples.
    for edit in config.get('edits', []):
        matches = [p for p in face if p['part'] == edit['part']
                   and p['kind'] == edit['kind']
                   and p.get('op', 'add') == edit.get('op', 'add')
                   and bool(p.get('mirror')) == edit.get('mirrored', False)
                   and ('plane' not in edit or p['params'].get('plane') == edit['plane'])
                   and ('centerZ' not in edit or p['params'].get('center', [0, 0, None])[2] == edit['centerZ'])]
        if len(matches) != 1:
            raise ValueError('Face edit must identify exactly one source')
        p = matches[0]
        p['params'].update(copy.deepcopy(edit.get('params', {})))
        if 'blend' in edit:
            p['blend'] = edit['blend']
    if config.get('singleAperture'):
        face = [p for p in face if not (p['part'] == 'mouth' and p['kind'] == 'stencil'
                and p.get('op') == 'carve' and p['params'].get('plane') == 'yz')]
    return dict(spec, parts=base), dict(spec, parts=face)


def staged_field(base_instances, face_instances, points):
    """Apply current facial adds/cuts after the complete skull and ear support."""
    value = parts.union_at(base_instances, points)
    return face_operations(value, face_instances, points)


def face_operations(value, face_instances, points, skip_support=False):
    """Finish a shared support with its current aperture and separate details."""
    from parts.field import _ordered
    roofs = [i for i in face_instances if i.spec.get('role') == 'aperture-roof-support']
    roof = parts.union_at(roofs, points) if roofs else None
    groups = _ordered(face_instances)
    for group in groups[1:] if skip_support else groups:
        for inst in group:
            if inst.op == 'replace-after':
                raise ValueError('A facial source cannot inherit a replacement')
            lo, hi = inst.bounds()
            pad = inst.blend+.02
            near = np.all((points >= lo-pad)&(points <= hi+pad), axis=1)
            if not near.any():
                continue
            d = inst.sdf(points[near])
            if roof is not None and inst.key == 'mouth' and inst.op == 'carve':
                # The current pad volume defines the scalloped aperture roof.
                # It is grown into the support before this one aperture carve.
                d = smax(d, -roof[near], .003)
            value[near] = (smax(value[near], -d, inst.blend) if inst.op in ('carve', 'carve-after')
                           else smin(value[near], d, inst.blend))
    return value


def periodic(values, phi):
    values = np.asarray(values)
    t = phi % (2*np.pi)*len(values)/(2*np.pi)
    i = np.floor(t).astype(int) % len(values)
    u = t-np.floor(t)
    u = u.reshape(u.shape+(1,)*(values.ndim-1))
    return values[i]*(1-u)+values[(i+1) % len(values)]*u


def orbital_profiles(reference, mouth_query, config):
    """Author root and crest in the accepted frame, then join this source.

    The frame is a design coordinate system, not an old face value grid.
    The sampled continuation obtains its endpoint from the current support.
    The field continuation blends the authored shoulder into the current field
    without loading an older facial result grid.
    """
    ref = reference
    phi = np.arange(len(ref['contactRadius']))*2*np.pi/len(ref['contactRadius'])
    cosine, sine = np.cos(phi), np.sin(phi)
    c, axis, forward, up = [np.asarray(ref[k]) for k in ('center', 'axis', 'forward', 'up')]
    r0, f0 = np.asarray(ref['contactRadius']), np.asarray(ref['contactDepth'])
    r1 = np.asarray(ref['outerRadius'])+config.get('outerExtension', .012)

    def depth_at(r):
        points = c+(r*cosine)[:, None]*axis+(ref['offset']+r*sine)[:, None]*up
        high, low = np.full(len(r), .105), np.full(len(r), -.085)
        if np.any(mouth_query(points+high[:, None]*forward) < 0):
            raise ValueError('Orbital endpoint front bracket is inside support')
        if np.any(mouth_query(points+low[:, None]*forward) >= 0):
            raise ValueError('Orbital endpoint is unsupported')
        for _ in range(25):
            mid = (high+low)*.5
            d = mouth_query(points+mid[:, None]*forward)
            high = np.where(d >= 0, mid, high)
            low = np.where(d < 0, mid, low)
        return (high+low)*.5

    field_blend = config.get('continuation') == 'field-blend'
    f1 = np.asarray(ref['outerDepth']) if field_blend else depth_at(r1)
    cfg = copy.deepcopy(ref['config'])
    cfg.update(fallHalfWidth=.003, angularSmooth=True)
    sector = smooth01((-sine-.2)/.6)*smooth01((-cosine+.2)/.8)
    cfg['fallHalfWidths'] = (.003+.0008*sector).tolist()
    cfg['shoulderFractions'] = (.15+.25*sector).tolist()
    radius = config.get('eyeRadius', .0425)
    root_r = r0-.002
    root_f = np.sqrt(np.maximum(.000001, (radius-.0008)**2
                                -(root_r*cosine)**2-(ref['offset']+root_r*sine)**2))
    tangent = np.stack([np.ones(len(phi)), -(root_r+ref['offset']*sine)/root_f], -1)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    cfg.update(innerRootRadius=root_r.tolist(), innerRootDepth=root_f.tolist(),
               innerRootTangent=tangent.tolist())
    # Recreate the analytic near-eye profile in the frozen design frame. Then
    # fit one C2 continuation to this source, beyond the measured crest width.
    profiles, frame = sections(r0, f0, np.asarray(ref['outerRadius']),
                               np.asarray(ref['outerDepth']), cfg)
    output = []
    for i, profile in enumerate(profiles):
        s = (profile-[r0[i], f0[i]])@frame['tangent'][i]
        start = np.searchsorted(s, config.get('tailStart', .009)-1e-10)
        start = min(start, len(s)-3)
        inner = profile[:start+1]
        r, f = inner[-1]
        fit = np.polynomial.polynomial.polyfit(profile[start-2:start+3, 0]-r,
                                               profile[start-2:start+3, 1], 2)
        slope, curvature = fit[1], 2*fit[2]
        # A source slope is measured for the complete periodic endpoint ring.
        output.append((inner, r, f, slope, curvature))
    if not field_blend:
        outer_plus, outer_minus = depth_at(r1+.001), depth_at(r1-.001)
        outer_slope = (outer_plus-outer_minus)/.002
        outer_curvature = (outer_plus-2*f1+outer_minus)/.001**2
    final = []
    for i, (inner, r, f, slope, curvature) in enumerate(output):
        if field_blend:
            tail_radius = np.linspace(r, .12, 97)[1:]
            final.append(np.vstack([inner, np.column_stack([tail_radius, f+slope*(tail_radius-r)])]))
            continue
        span = r1[i]-r
        if span <= .002:
            raise ValueError('Current-source orbital continuation is too short')
        t = np.linspace(0, 1, 97)[1:]
        dy, m0, m1 = f1[i]-f, slope*span, outer_slope[i]*span
        k0, k1 = curvature*span**2, outer_curvature[i]*span**2
        d, m, k = dy-m0-.5*k0, m1-m0-k0, k1-k0
        tail = (f+m0*t+.5*k0*t*t+(10*d-4*m+.5*k)*t**3
                +(-15*d+7*m-k)*t**4+(6*d-3*m+.5*k)*t**5)
        final.append(np.vstack([inner, np.column_stack([r+span*t, tail])]))
    # Common radial table gives a fast smooth graph query in every build.
    radial = np.arange(0., .09001, .0001)
    if len(set(len(p) for p in final)) != 1:
        raise ValueError('Orbital profiles require corresponding section samples')
    # The rounded root has an intentional underturn. Preserve it as a polygon;
    # only the outer monotone portion is allowed to become a depth graph.
    table = []
    graph_starts = []
    for p, (inner, *_rest) in zip(final, output):
        graph = p[len(inner)-1:]
        if np.any(np.diff(graph[:, 0]) <= 0):
            raise ValueError('Outer orbital continuation is not a radial graph')
        table.append(np.interp(radial, graph[:, 0], graph[:, 1]))
        graph_starts.append(graph[0, 0])
    table = np.array(table)
    return dict(radial=radial, depth=table, rootRadius=root_r, outerRadius=r1,
                reference=ref, config=cfg, outerDepth=f1, polygons=np.array(final),
                graphStarts=np.array(graph_starts), fieldBlend=field_blend,
                nose=config.get('nose'))


def apply_orbit(native, points, profile):
    """Join the complete periodic orbital graph to the current face only."""
    ref = profile['reference']
    p = np.asarray(points).copy()
    p[:, 0] = abs(p[:, 0])
    rel = p-np.asarray(ref['center'])
    h, v, f = [rel@np.asarray(ref[k]) for k in ('axis', 'up', 'forward')]
    rho = np.hypot(h, v-ref['offset'])
    phi = np.arctan2(v-ref['offset'], h)
    at = phi % (2*np.pi)*len(profile['depth'])/(2*np.pi)
    rr = rho/.0001
    target_depth = map_coordinates(profile['depth'], [at, rr], order=1, mode='grid-wrap')
    target = np.maximum(f-target_depth, periodic(profile['rootRadius'], phi)-rho)
    root_weight = 1-smooth01((rho-periodic(profile['graphStarts'], phi)-.004)/.002)
    active = (root_weight > 0)&(rho > .020)&(f > -.025)&(f < .080)&(abs(f-target_depth) < .025)
    if active.any():
        polygon = section_field(rho[active], f[active], phi[active],
                                profile['polygons'], angular_smooth=True)
        target[active] += (polygon-target[active])*root_weight[active]
    if profile.get('fieldBlend'):
        boundary = periodic(profile['graphStarts'], phi)
        w = 1-smooth01((rho-(boundary-.001))/.018)
    else:
        boundary = periodic(profile['outerRadius'], phi)
        w = 1-smooth01((rho-(boundary-.003))/.003)
    w *= smooth01((f+.045)/.020)
    w *= smooth01((abs(p[:, 0])-.002)/.006)
    # The nose and mouth are naturally below the new annulus. A broad fade
    # avoids the old rectangular nose exclusion and convex-support cutoff.
    w *= smooth01((p[:, 2]-.372)/.020)
    if profile.get('nose'):
        from recon.muzzle_profile import nose_field
        w *= smooth01((nose_field(p, profile['nose'])-.001)/.005)
    return native+(target-native)*w


def write_field(path, origin, voxel, values, coverage):
    path = Path(path)
    np.savez_compressed(path, origin=origin, voxel=voxel,
                        values=np.asarray(values, np.float32),
                        coverage=np.asarray(coverage, np.float32))
    return dict(file=path.as_posix(), sha256=digest(path),
                clip=dict(center=[0., -.20, .44], radii=[.4, .4, .4], blend=0.))


def sample_field(query, origin, voxel, shape):
    result = np.empty(shape, np.float32)
    yz = np.stack(np.meshgrid(origin[1]+np.arange(shape[1])*voxel,
                             origin[2]+np.arange(shape[2])*voxel, indexing='ij'), -1).reshape(-1, 2)
    for i in range(shape[0]):
        q = np.column_stack([np.full(len(yz), origin[0]+i*voxel), yz])
        result[i] = query(q).reshape(shape[1:])
        if i % 25 == 0:
            print('CURRENT FACE SLICE', i, '/', shape[0], flush=True)
    return result


def sample_current_field(origin, voxel, values, points):
    """Keep floating-point lattice endpoints inside their sampled field.

    A meter-valued fallback on the last mouth slice becomes a visible cut in
    the horn when this intermediate field is blended back into the source.
    Only roundoff outside the lattice is clamped; real outside queries stay air.
    """
    end = origin+voxel*(np.asarray(values.shape)-1)
    q = np.asarray(points, dtype=float).copy()
    near = np.all((q >= origin-1e-12)&(q <= end+1e-12), axis=1)
    q[near] = np.clip(q[near], origin, end)
    # Move endpoint samples inward by a tiny fraction of a voxel so conversion
    # to grid coordinates cannot round back above the final index.
    q[near] = np.minimum(q[near], end-voxel*1e-10)
    return trilinear(origin, voxel, values, q, 1.)


def regenerate(spec, config, folder):
    """Always rebuild support, mouth, orbit and fairing in dependency order."""
    if config.get('sharedChart'):
        raise ValueError('The orbital shoulder folds in frontal projection; use connected 3D support fairing')
    dependencies = [Path(__file__), Path(parts.stencil.__file__),
                    Path(__file__).with_name('radial_surround.py'),
                    Path(__file__).with_name('mesh_fairing.py'),
                    Path(__file__).with_name('face_blend.py'),
                    Path(__file__).with_name('snout_fit.py'),
                    Path(__file__).with_name('muzzle_profile.py')]
    native_dependencies = [Path(__file__), Path(__file__).with_name('face_mesh_fairing.py'),
                           Path(__file__).with_name('mesh_fairing.py'),
                           Path(__file__).with_name('mouth_aperture.py'),
                           Path(__file__).with_name('oral_material.py'),
                           Path(__file__).with_name('grid_warp.py'),
                           Path(__file__).with_name('snout_fit.py')]
    native_dependencies += sorted((Path(__file__).parents[1]/'parts').glob('*.py'))
    native_hashes = {p.resolve().as_posix(): digest(p) for p in native_dependencies}
    implementation = {p.name: digest(p) for p in dependencies}
    identity = hashlib.sha256(json.dumps([spec, config, implementation, native_hashes], sort_keys=True).encode()).hexdigest()
    folder = Path(folder)/identity[:16]
    folder.mkdir(parents=True, exist_ok=True)
    base, facial = split_source(spec, config)
    # The button is regenerated analytically with the original nostril recipe.
    from recon.muzzle_profile import write_nose
    nose_hash = hashlib.sha256(json.dumps(config['nose'], sort_keys=True).encode()).hexdigest()[:16]
    facial['parts'] += write_nose(config['nose'], folder/f'nose-{nose_hash}.npz')
    support_path = folder/'support-source.json'
    support_path.write_text(json.dumps(dict(spec, parts=base['parts']+facial['parts'],
        supportEvaluation='Classification source only; exact ordered evaluation is in support-stages.json'), indent=1))
    (folder/'support-stages.json').write_text(json.dumps(dict(
        base=base, facial=facial, evaluation='staged_field(base, facial, points)',
        classificationSourceOnly=support_path.as_posix()), indent=1))
    base_inst, face_inst = parts.instances(base), parts.instances(facial)
    def current(q):
        return staged_field(base_inst, face_inst, q)
    mouth_config = copy.deepcopy(config['mouth'])
    mouth_config.update(sourceSpec=support_path.as_posix(), sourceSha256=digest(support_path))
    # One cache of the complete current mouth includes a valid collar. It is
    # regenerated each time, never loaded as a facial construction input.
    origin, voxel, shape = np.array([-.14, -.325, .300]), .001, (281, 236, 251)
    reference = json.loads(Path(config['reference']).read_text())
    support_info = None
    def mouth(q):
        value = current(inverse(q, mouth_config))
        if mouth_config.get('oralBacking'):
            from recon.snout_fit import backing_field
            value = smin(value, backing_field(q, facial), .002)
        return value
    values = sample_field(mouth, origin, voxel, shape)
    write_field(folder/'mouth.npz', origin, voxel, values, np.ones(shape))
    def cached_mouth(q):
        return sample_current_field(origin, voxel, values, q)
    profile = orbital_profiles(reference, cached_mouth, config)
    np.savez_compressed(folder/'profiles.npz', **{k:v for k,v in profile.items() if isinstance(v, np.ndarray)})
    new_values = sample_field(lambda q: apply_orbit(cached_mouth(q), q, profile), origin, voxel, shape)
    write_field(folder/'orbit.npz', origin, voxel, new_values, np.ones(shape))
    if config.get('fairMode') == 'native-mesh':
        fairing = dict(deferredToNativeMesh=True)
    elif config.get('fair', True):
        new_values, fairing = fair_current(new_values, origin, voxel, reference,
                                          facial, mouth_config, config, folder, base)
    else:
        fairing = dict(skipped=True)
    axes = [origin[k]+np.arange(shape[k])*voxel for k in range(3)]
    x, y, z = np.meshgrid(*axes, indexing='ij', sparse=True)
    coverage = (smooth01((.14-abs(x))/.012)*smooth01((-.089-y)/.018)
                *smooth01((z-.300)/.015)*smooth01((.550-z)/.015))
    params = write_field(folder/'face.npz', origin, voxel, new_values, coverage)
    record = dict(sourceSha256=hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest(),
                  configSha256=hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
                  referenceSha256=digest(config['reference']), supportSha256=digest(support_path),
                  mouthSha256=digest(folder/'mouth.npz'), orbitSha256=digest(folder/'orbit.npz'),
                  finalSha256=params['sha256'], fairing=fairing,
                  supportRepresentation='Current ordered primitives and connected native surface',
                  dependencyOrder=['skull and explicit ear root', 'edited facial primitives and aperture',
                                   'current mouth depth transform', 'regenerated root and single crest',
                                   'current-surface eye fairing', 'current-surface forehead fairing'],
                  inheritedFaceResultGrids=[], regeneration='every invocation',
                  earRootInputs=[p['params'] for p in base['parts'] if p.get('op') == 'replace-after'],
                  implementationHashes=implementation)
    (folder/'construction.json').write_text(json.dumps(record, indent=2))
    result = copy.deepcopy(base)
    result['parts'].append(dict(part='head', kind='grid', op='replace-after', blend=0., params=params))
    result['oralReview'] = mouth_config
    result['faceConstruction'] = dict(folder=folder.as_posix(), record=(folder/'construction.json').as_posix())
    if config.get('fairMode') == 'native-mesh':
        import sys
        context = folder/'surface-context.json'
        context.write_text(json.dumps(dict(base=base, facial=facial, mouth=mouth_config,
                                           config=config, reference=reference,
                                           implementationHashes=native_hashes), indent=1))
        result['faceConstruction']['surfaceFairing'] = dict(
            context=context.as_posix(), sha256=digest(context), python=sys.executable,
            implementationHashes=native_hashes)
    result['fieldBounds'] = copy.deepcopy(config['fieldBounds'])
    return result


def fair_current(values, origin, voxel, reference, facial, mouth_config, config, folder, base):
    """Run the accepted eye and forehead solves on this invocation's surface."""
    from skimage.measure import marching_cubes
    from scipy.spatial import cKDTree
    from recon.mesh_fairing import fair_mesh
    p, faces, _, _ = marching_cubes(values, 0., spacing=(voxel,)*3)
    p += origin
    target_m, fairing, state = fair_surface(p, faces, reference, facial, mouth_config, config, base)
    target = target_m*1000
    pins, free = state['pins'], state['free']
    np.savez_compressed(folder/'fairing-mesh.npz', points=p, target=target/1000, faces=faces, free=free)
    tree = cKDTree(target)
    pin_tree = cKDTree(p[pins]*1000)
    def query(points):
        distance, indices = tree.query(points*1000, k=8, workers=-1)
        weights = 1./np.maximum(distance, .2)**2
        move = np.sum((target-p*1000)[indices]*weights[..., None], axis=1)/weights.sum(axis=1)[:, None]
        def quintic(x):
            t = np.clip(x, 0., 1.)
            return t**3*(10-15*t+6*t*t)
        move *= (1-quintic((distance[:, 0]-6)/10))[:, None]
        move *= quintic((pin_tree.query(points*1000, workers=-1)[0]-2.5)/2.)[:, None]
        move /= 1000
        return trilinear(origin, voxel, values, points-move, 1.)
    return sample_field(query, origin, voxel, values.shape), fairing


def fair_surface(p, faces, reference, facial, mouth_config, config, base, visible_aperture=None):
    """Fair only this current surface; no prior vertices or field are restored."""
    from scipy.spatial import cKDTree
    from recon.mesh_fairing import fair_mesh
    fairing_scale = float(config.get('fairingScale', 1.))
    if not np.isfinite(fairing_scale) or fairing_scale <= 0:
        raise ValueError('Native fairing scale must be finite and positive')
    q = p.copy()
    q[:, 0] = abs(q[:, 0])
    rel = q-np.asarray(reference['center'])
    h, v, f = [rel@np.asarray(reference[k]) for k in ('axis', 'up', 'forward')]
    rho = np.hypot(h, v-reference['offset'])
    phi = np.arctan2(v-reference['offset'], h)
    tangent = periodic(reference['tangent'], phi)
    s = ((rho-periodic(reference['contactRadius'], phi))*tangent[:, 0]
         +(f-periodic(reference['contactDepth'], phi))*tangent[:, 1])
    # Current-source nose, tongue and aperture walls anchor the solves.
    queried = inverse(p, mouth_config)
    nose = parts.instances(dict(parts=[a for a in facial['parts'] if a['part'] == 'nose']))
    tongue = parts.instances(dict(parts=[a for a in facial['parts'] if a['part'] == 'tongue']))
    nose_mask = parts.union_at(nose, queried) < .0015
    tongue_mask = parts.union_at(tongue, queried) < .0015
    pads = parts.instances(dict(parts=[a for a in facial['parts']
                                      if a.get('role') == 'aperture-roof-support']))
    pad_mask = parts.union_at(pads, queried) < .0015
    cavity = parts.instances(dict(parts=[dict(a, op='add') for a in facial['parts']
                                        if a['part'] == 'mouth' and a.get('op') == 'carve']))
    cavity_mask = (parts.union_at(cavity, queried) < .004)&(p[:, 2] < .395)
    base_value = parts.union_at(parts.instances(base), p)
    ear_mask = ((abs(p[:, 0]) > .080)&(p[:, 2] > .470)&(p[:, 1] > -.170)
                &(abs(base_value) < .002))
    horn_inst = parts.instances(dict(parts=[a for a in base['parts'] if a['part'] == 'horn']))
    horn_mask = (parts.union_at(horn_inst, p) < .002)&(p[:, 2] > .490)
    # The native stem includes blended skull material outside the primitive's
    # two-millimeter surface band. Keep that entire current stem and collar.
    horn_mask |= (abs(p[:, 0]) < .040)&(p[:, 2] > .505)
    mouth_info = None
    if config.get('mouthHoldMode') == 'aperture':
        from recon.mouth_aperture import aperture_vertices
        mouth_pins, mouth_info = aperture_vertices(p, faces, facial, mouth_config,
            config.get('apertureDirections', [[0, 1, 0], [1, 1, 0], [-1, 1, 0], [1, 0, 0]]),
            visible_vertices=visible_aperture)
        anatomy_pins = nose_mask|tongue_mask|pad_mask|ear_mask|horn_mask
        mouth_distance = (cKDTree(p[mouth_pins]).query(p, workers=-1)[0]
                          if mouth_pins.any() else np.full(len(p), np.inf))
        mouth_free = mouth_distance > config.get('mouthCollarMm', 1.)/1000
    else:
        mouth_pins = cavity_mask
        anatomy_pins = nose_mask|tongue_mask|pad_mask|cavity_mask|ear_mask|horn_mask
        mouth_free = np.ones(len(p), bool)
    distance = cKDTree(p[anatomy_pins]).query(p, workers=-1)[0]
    pins = anatomy_pins|mouth_pins|(s <= config.get('crestHold', .008))
    free = ((p[:, 1] < -.095)&(p[:, 2] > .315)&(p[:, 2] < .540)
            &(abs(p[:, 0]) < .132)&(s > config.get('crestHold', .008))&(distance > .0025))
    free &= mouth_free
    target, eye_info = (fair_mesh(p*1000, faces, free, config.get('eyeFairingMm', 6.)*fairing_scale) if free.any()
                        else (p*1000, dict(freeVertices=0, maxDisplacementMm=0.)))
    fore = ((p[:, 2] > .449)&(p[:, 2] < .529)&(p[:, 1] < -.145)
            &(abs(p[:, 0]) < .105)&(s > .010)&(distance > .003))
    fore &= ~ear_mask&~horn_mask
    fore &= mouth_free
    if fore.any():
        target, forehead_info = fair_mesh(target, faces, fore, 14.*fairing_scale)
    else:
        forehead_info = dict(freeVertices=0, maxDisplacementMm=0.)
    active = free|fore
    result = p.copy()
    result[active] = target[active]/1000
    return result, dict(eye=eye_info, forehead=forehead_info, mouthHold=mouth_info), dict(pins=pins, free=active)
