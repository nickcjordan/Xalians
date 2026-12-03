"""Local surface fairing for a procedurally generated dense mouth corrective."""
import numpy as np

from recon.mouth_corrective import closed_target, smoothstep, monotone_map
from recon.mouth_tongue import retract


def fair(target, edges, mask, iterations):
    result = np.asarray(target, float).copy()
    edge = np.asarray(edges)
    edge = edge[(mask[edge] > 0).any(axis=1)]
    if not len(edge) or not iterations:
        return result
    ids = np.unique(edge)
    remap = np.full(len(result), -1, int)
    remap[ids] = np.arange(len(ids))
    edge = remap[edge]
    degree = np.maximum(np.bincount(edge.ravel(), minlength=len(ids)), 1)
    q, weight = result[ids].copy(), mask[ids, None]
    for _ in range(iterations):
        neighbor = np.stack([np.bincount(edge[:, 0], weights=q[edge[:, 1], k], minlength=len(ids))
                             +np.bincount(edge[:, 1], weights=q[edge[:, 0], k], minlength=len(ids))
                             for k in range(3)], axis=1)/degree[:, None]
        q += (neighbor-q)*weight*.5
    result[ids] = q
    return result


def generate(rest, edges, part_id, part_keys, config):
    """Regenerate on the input topology; no saved vertex positions or indices."""
    p = np.asarray(rest, float)
    target = closed_target(p, config)
    # The selected working chain was judged after the float32 mesh handoff.
    target = target.astype(np.float32).astype(float)
    x, y, z = p.T
    mask = (smoothstep((.060-abs(x))/.015)*smoothstep((-.195-y)/.025)
            *smoothstep((z-.323)/.012)*smoothstep((.395-z)/.008))
    nose = np.asarray(part_id) == list(part_keys).index('nose')
    mask[nose] = 0.
    target = fair(target, edges, mask, config.get('surfaceFairing', 120))
    if config.get('cornerFairing'):
        center = np.array(config.get('cornerCenter', [.0245, -.254, .375]))
        radii = np.array(config.get('cornerRadii', [.0065, .020, .0055]))
        folded = target.copy()
        folded[:, 0] = abs(folded[:, 0])
        radius = np.linalg.norm((folded-center)/radii, axis=1)
        corner_mask = 1.-smoothstep(radius)
        corner_mask[np.asarray(part_id) == list(part_keys).index('tongue')] = 0.
        corner_mask[nose] = 0.
        target = fair(target, edges, corner_mask, config['cornerFairing'])
    if config.get('cornerSeal'):
        cx, cz = config.get('cornerSealCenter', [.0245, .3745])
        weight = ((1.-smoothstep(abs(abs(target[:, 0])-cx)/.008))
                  *smoothstep((-.210-target[:, 1])/.020)
                  *(1.-smoothstep(abs(target[:, 2]-cz)/.012)))
        target[:, 2] += (cz-target[:, 2])*weight*config['cornerSeal']
        target[:, 1] -= .001*weight
    target[nose] = p[nose]
    target = retract(p, target, edges, part_id, part_keys, config)
    if config.get('lipDrape'):
        # The front upper roll laps over the lower lip. The tongue and the
        # cavity behind that roll retain the clean working shape and volume.
        upper = smoothstep((p[:, 2]-.369)/.004)
        upper[np.asarray(part_id) == list(part_keys).index('tongue')] = 0.
        front = smoothstep((config.get('lipDrapeBack', -.260)-target[:, 1])
                           /config.get('lipDrapeFade', .007))
        band = smoothstep((target[:, 2]-.369)/.004)*smoothstep((.384-target[:, 2])/.006)
        lateral = smoothstep((.034-abs(target[:, 0]))/.008)
        drape = upper*front*band*lateral
        target[:, 2] -= config['lipDrape']*drape
        advance = config.get('lipDrapeAdvance', .002)*drape
        if config.get('lipDrapeRadial'):
            normal = target[:, :2]-[0., -.218]
            normal /= np.maximum(np.linalg.norm(normal, axis=1)[:, None], 1e-6)
            target[:, :2] += normal*advance[:, None]
        else:
            target[:, 1] -= advance
    if config.get('residualSeal'):
        # Close the measured residual aperture, keeping rear cavity volume.
        x, y, z = target.T
        back = config.get('sealBack', -.231)
        fade = config.get('sealDepthFade', .012)
        chosen = (abs(x) < .038) & (y < back) & (z > .363) & (z < .3875)
        values = target[chosen]
        n = len(values)
        source = np.tile([.363, .370, .3785, .3875], (n, 1))
        seam, gap = config.get('sealHeight', .3753), config.get('sealGap', .00004)
        dest = np.tile([.363, seam-gap/2, seam+gap/2, .3875], (n, 1))
        mapped = monotone_map(values[:, 2], source, dest)
        weight = smoothstep((.038-abs(values[:, 0]))/.008)*smoothstep((back-values[:, 1])/fade)
        values[:, 2] += (mapped-values[:, 2])*weight
        target[chosen] = values
        if config.get('lipContact'):
            from readiness.weight_rules import attachment_fade
            tongue = np.asarray(part_id) == list(part_keys).index('tongue')
            attached = attachment_fade(p, edges, tongue, width=config.get('tongueFade', .006))
            contact = (smoothstep((.034-abs(target[:, 0]))/.006)
                       *smoothstep((back-target[:, 1])/fade)
                       *(1.-smoothstep(abs(target[:, 2]-seam)/.0007)))
            lower = smoothstep((.365-p[:, 2])/.010)
            role = 2*lower-1.
            role[tongue] *= 1.-attached[tongue]
            target[:, 2] += role*contact*config['lipContact']
    if config.get('relaxation'):
        from recon.mouth_relaxed import relax
        target = relax(target, config['relaxation'])
        target[nose] = p[nose]
    if config.get('chinFairing'):
        # Smooth only the chin's front depth. Lip contact, chin height and
        # jaw width stay authored; the convex pad merges into the jaw line.
        from recon.mouth_relaxed import curvature_fade
        chart = target if config.get('chinFairingPosed') else p
        mask = (curvature_fade((.072-abs(chart[:, 0]))/.035)
                *curvature_fade((-.180-chart[:, 1])/.045)
                *curvature_fade((chart[:, 2]-.295)/.025)
                *curvature_fade((config.get('chinFairingCeiling', .348)-chart[:, 2])/.012))
        mask[np.asarray(part_id) == list(part_keys).index('tongue')] = 0.
        mask[nose] = 0.
        smoothed = fair(target, edges, mask, config['chinFairing'])
        target[:, 1] = smoothed[:, 1]
    return target
