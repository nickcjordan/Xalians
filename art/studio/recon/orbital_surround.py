"""A single thin spherical rim and a fresh rounded orbital cushion."""
import copy
import numpy as np
from parts.common import smin, smax
from recon.grid_warp import smooth01


def iris_frame(gaze):
    forward = np.asarray(gaze, float); forward /= np.linalg.norm(forward)
    axis = np.cross([0., 0., 1.], forward); axis /= np.linalg.norm(axis)
    up = np.cross(forward, axis)
    return axis, forward, up


def opening_curve(phi,a,b,offset,lower_raise=0.,upper_inset=0.,lateral_extension=0.,medial_inset=0.):
    """One C2 contour, with an optional smoothly raised lower arc."""
    sine=np.sin(phi);cosine=np.cos(phi);lower=np.maximum(0.,-sine)
    upper=np.maximum(0.,sine)
    lateral=np.maximum(0.,cosine)
    medial=np.maximum(0.,-cosine)
    h=a*cosine+lateral_extension*lateral**3+medial_inset*medial**3
    v=offset+b*sine+lower_raise*lower**3-upper_inset*upper**3
    dh=-a*sine-3*lateral_extension*lateral**2*sine+3*medial_inset*medial**2*sine
    dv=b*cosine-3*lower_raise*lower**2*cosine-3*upper_inset*upper**2*cosine
    normals=np.stack([dv,-dh],axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    return h,v,normals


def opening_coordinates(h,v,a,b,offset,lower_raise=0.,lateral_extension=0.,upper_inset=0.,medial_inset=0.):
    """Radial coordinates against the same contour used by the moving rim."""
    if not lower_raise and not lateral_extension and not upper_inset and not medial_inset:
        return np.sqrt((h/a)**2+((v-offset)/b)**2),np.arctan2((v-offset)/b,h/a)
    phis=np.linspace(-np.pi,np.pi,2049)
    ch,cv,_=opening_curve(phis,a,b,offset,lower_raise,upper_inset,lateral_extension,medial_inset)
    theta=np.arctan2(cv-offset,ch)
    phi=np.interp(np.arctan2(v-offset,h),theta,phis)
    rh,rv,_=opening_curve(phi,a,b,offset,lower_raise,upper_inset,lateral_extension,medial_inset)
    return np.hypot(h,v-offset)/np.hypot(rh,rv-offset),phi


def rim_and_caps(center, radius, gaze, config):
    """Build equal-thickness lips from one rounded contour on the ball."""
    center = np.asarray(center); axis, forward, up = iris_frame(gaze)
    a, b = config.get('openingRadii', [.0335, .035])
    offset = config.get('openingUp', .003)
    tube = config.get('rimRadius', .001)
    clearance = config.get('clearance', .0006)
    phi = np.linspace(0., 2*np.pi, 193)[:-1]
    tubes=np.full_like(phi,tube)
    if config.get('poleTaper'):
        taper=config['poleTaper'];q=np.clip((abs(np.cos(phi))-taper['start'])/(1-taper['start']),0.,1.)
        q=q**3*(10-15*q+6*q*q)
        tubes+=(taper['radius']-tube)*q
    rc = radius+clearance+config.get('rimLift',tubes)
    h,v,normals=opening_curve(phi,a,b,offset,config.get('lowerRaise',0.),config.get('upperLidInset',0.),config.get('lateralExtension',0.),config.get('medialInset',0.))
    outset = config.get('rimOutset', tube)
    h = h+outset*normals[:, 0]
    v = v+outset*normals[:, 1]
    depth = np.sqrt(np.maximum(1e-10, rc*rc-h*h-v*v))
    points = center+h[:, None]*axis+depth[:, None]*forward+v[:, None]*up
    parts = []; rigs = []
    for upper in (True, False):
        selected = np.flatnonzero(phi <= np.pi+1e-10) if upper else np.r_[np.flatnonzero(phi >= np.pi-1e-10), 0]
        order = selected[np.argsort(h[selected])]
        hh = h[order]; opened = np.arctan2(v[order], depth[order])
        reach=np.where(hh>=0,a+outset+config.get('lateralExtension',0.),a+outset)
        seam_v = offset-config.get('seamDrop', .004)*(1.-(hh/reach)**2)
        section_radius=np.broadcast_to(rc,phi.shape)[order]
        rr = np.sqrt(np.maximum(.000001, section_radius*section_radius-hh*hh))
        seam = np.arcsin(np.clip(seam_v/rr, -.99, .99))
        gap = config.get('seamGap', .0018)/rr*np.clip(1.-(hh/reach)**2, 0., 1.)
        closed = seam+gap*.5*(1 if upper else -1)
        profile = np.column_stack([hh, opened])
        movement = np.column_stack([hh, opened, closed])
        # Constant hidden end profiles let the cushion own the lateral poles.
        profile = np.vstack([[-.06, opened[0]], profile, [.06, opened[-1]]])
        movement = np.vstack([[-.06, opened[0], closed[0]], movement, [.06, opened[-1], closed[-1]]])
        travel = float(np.max(opened-closed) if upper else np.min(opened-closed))
        name = 'upper' if upper else 'lower'
        params = dict(center=center.tolist(), radius=radius, clearance=clearance,
            thickness=config.get('lidThickness', .0014), upper=upper,
            lengthRadians=3.0 if upper else 2.5, axis=axis.tolist(), forward=forward.tolist(), up=up.tolist(),
            profile=profile.tolist(), rim=[dict(p=points[i].tolist(), r=float(tubes[i])) for i in selected],
            sweepHold=dict(axis=axis.tolist(), closedDegrees=float(np.degrees(travel)), minimumX=.002, side=1.))
        if config.get('sharedClosedRim'):
            params['sharedRim'] = [dict(p=p.tolist(), r=float(r)) for p,r in zip(points,tubes)]
            params['rimSegments'] = [0,len(phi)//2] if upper else [len(phi)//2,len(phi)]
        if upper and config.get('boundLateralRoot'):
            params['sectionMaximum']=float(hh.max())
        parts.append(dict(part='lids', kind='eyelid', separate=True, mirror='x', blend=0.,
            name=f'lid-{name}-left', mirrorName=f'lid-{name}-right', material='clay', pivot=center.tolist(), params=params))
        for side in (1., -1.):
            flip = np.array([side, 1., 1.])
            motion = dict(axis=(axis*flip).tolist(), forward=(forward*flip).tolist(), up=(up*flip).tolist(), profile=movement.tolist())
            rigs.append(dict(object=f'lid-{name}-'+('left' if side > 0 else 'right'), pivot=(center*flip).tolist(),
                axis=(axis*[1., side, side]).tolist(), closedDegrees=float(np.degrees(travel)), profileMotion=motion))
    geometry = dict(eyeCenter=center.tolist(), eyeRadius=radius, clearance=clearance,
        rig=dict(mode='spherical-sections', lids=rigs, construction='one rounded contour, uniform separate lips, shared curved seam'),
        surround=copy.deepcopy(config))
    return parts, geometry, points


def cushion_field(native, eyeless, points, center, radius, gaze, config):
    """Replace the old orbital layers with a smooth parent and spherical cushion."""
    folded = points.copy(); folded[..., 0] = abs(folded[..., 0])
    rel = folded-np.asarray(center); axis, forward, up = iris_frame(gaze)
    h, along, vertical = rel@axis, rel@forward, rel@up
    a,b = config.get('openingRadii', [.0335,.035]); offset = config.get('openingUp', .003)
    qh, qv = h/a, (vertical-offset)/b
    k0 = np.sqrt(qh*qh+qv*qv)
    k1 = np.sqrt((qh/a)**2+(qv/b)**2)
    edge = np.where(k1>1e-10,k0*(k0-1)/np.maximum(k1,1e-10),-min(a,b))
    phi = np.arctan2(qv,qh)
    rim_h, rim_v = a*np.cos(phi), offset+b*np.sin(phi)
    rim_depth = np.sqrt(np.maximum(.000001,radius*radius-rim_h*rim_h-rim_v*rim_v))
    outward = np.maximum(edge,0.)
    width = config.get('cushionWidth', .014)
    swell = config.get('cushionHeight', .003)*np.sin(np.pi*np.clip(outward/width,0,1))**2
    ball = np.linalg.norm(rel,axis=-1)
    cushion = ball-radius-.0001-swell
    parent_cap = rim_depth-.002-.8*outward
    cap_weight = 1.-smooth01((outward-width)/.010)
    capped = smax(eyeless, along-parent_cap, .008)
    parent = eyeless+(capped-eyeless)*cap_weight
    target = smin(parent,cushion,config.get('parentBlend',.008))
    aperture = smax(edge,rim_depth-.006-along,.0005)
    target = smax(target,-aperture,.0004)
    # Hidden overlap makes the contact resolvable on the 1 mm build lattice.
    target = smax(target,radius-config.get('skinOverlap',.0015)-ball,.0003)
    weight = 1.-smooth01((outward-config.get('fullWidth',.012))/.014)
    weight *= smooth01((folded[...,2]-.390)/.012)*smooth01((.491-folded[...,2])/.010)
    weight *= smooth01((folded[...,1]+.292)/.012)*smooth01((-.130-folded[...,1])/.012)
    # Pin the midline ridge and the front of the nose; the cushion joins their flanks.
    bridge = smooth01((.016-folded[...,0])/.010)
    nose = smooth01((.038-folded[...,0])/.010)*smooth01((-.250-folded[...,1])/.012)*smooth01((.432-folded[...,2])/.008)
    mouth = 1.-smooth01((folded[...,2]-.395)/.007)
    weight *= (1.-bridge)*(1.-nose)*(1.-mouth)
    values = native+(target-native)*weight
    return values.astype(np.float32), weight
