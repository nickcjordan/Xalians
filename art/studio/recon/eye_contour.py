"""Fit an orbital wrap to an accepted front aperture on an unchanged eyeball."""
import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import binary_fill_holes, gaussian_filter, gaussian_filter1d, label, map_coordinates

from parts.common import BIG, smin, smax
from parts.sweep import sdf as sweep_sdf
from recon.grid_warp import smooth01
from recon.eye_socket import remove_sampled_islands
from recon.grid_patch import soften


def aperture_from_mask(mask, center, radius_pixels, count=48):
    """Trace the connected, star-shaped aperture, smoothing pixel-scale edges."""
    labels, _ = label(mask)
    seed = labels[round(center[1]), round(center[0])]
    if seed == 0:
        raise ValueError('The accepted aperture must contain the projected eye center')
    component = binary_fill_holes(labels == seed)
    smooth = gaussian_filter(component.astype(float), .6)
    phi = np.arange(count)*2*np.pi/count
    rho = np.linspace(0., radius_pixels, 512)
    xx = center[0]+np.cos(phi)[:, None]*rho
    yy = center[1]-np.sin(phi)[:, None]*rho
    visible = map_coordinates(smooth, [yy, xx], order=1, mode='constant') > .5
    edges = []
    reentries = []
    for i, row in enumerate(visible):
        missing = np.flatnonzero(~row)
        k = int(missing[0]) if len(missing) else len(row)-1
        later = np.flatnonzero(row[k:])+k
        if len(later) and rho[later[-1]]-rho[k] > 2.:
            raise ValueError('Accepted aperture is not star-shaped about the eye center')
        if len(later):
            reentries.append(i)
        edges.append(rho[max(k-1, 0)])
    theta = np.arcsin(np.clip(np.asarray(edges)/radius_pixels, 0., .9999))
    theta = gaussian_filter1d(theta, .8, mode='wrap')
    return phi, theta, component, reentries


def from_front_render(path, camera, eye_center, radius, count=48):
    """Use the rendered eye silhouette, including all foreground occlusion."""
    image = np.asarray(Image.open(path).convert('RGB'), float)
    height, width = image.shape[:2]
    scale = width/camera['orthoScale']
    cx = width*.5+(eye_center[0]-camera['target'][0])*scale
    cy = height*.5-(eye_center[2]-camera['target'][2])*scale
    yy, xx = np.indices((height, width))
    red, green, blue = image.transpose(2, 0, 1)
    colored = (red > green*1.13) & (red > blue*1.5) & (red > 70.)
    dark = np.max(image, axis=2) < 115.
    disk = (xx-cx)**2+(yy-cy)**2 <= (radius*scale)**2
    return aperture_from_mask((colored | dark) & disk, [cx, cy], radius*scale, count)


def periodic(phi, values):
    return CubicSpline(np.r_[phi, 2*np.pi], np.r_[values, values[0]], bc_type='periodic')


def rim_geometry(phi, theta, center, radius, config):
    """Offset the tube center so its inner projected edge tracks the aperture."""
    tube = config['lowerRadius']+(config['upperRadius']-config['lowerRadius'])*(.5+.5*np.sin(phi))
    centers_radius = radius+tube-config.get('overlap', .0002)
    wanted = radius*np.sin(theta)+tube+config.get('advance', 0.)
    angle = np.arcsin(np.clip(wanted/centers_radius, 0., .999))
    angle += np.radians(config.get('openingExtraDegrees', 0.))
    direction = np.column_stack([np.sin(angle)*np.cos(phi), -np.cos(angle),
                                 np.sin(angle)*np.sin(phi)])
    points = np.asarray(center)+centers_radius[:, None]*direction
    return points, tube, angle, centers_radius


def add_contact_roll(origin, voxel, field, coverage, phi, theta, config):
    """Hide an existing grazing contact under a round lip without moving parent skin."""
    axes = [origin[k]+np.arange(field.shape[k])*voxel for k in range(3)]
    x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
    center = np.asarray(config['eyeCenter'])
    radius = config['eyeRadius']
    points, tube, center_angle, centers_radius = rim_geometry(phi, theta, center, radius, config['rim'])
    blend = config['rim'].get('blend', .004)
    parent = field
    clip_band = np.zeros((len(axes[0]), 1, len(axes[2])), np.float32)
    if config.get('contactClip'):
        clip = config['contactClip']
        azimuth = np.mod(np.arctan2(z-center[2], abs(x)-center[0]), 2*np.pi)
        screen = np.sqrt((abs(x)-center[0])**2+(z-center[2])**2)
        rim_screen = periodic(phi, centers_radius*np.sin(center_angle))(azimuth)
        if clip.get('outerFade'):
            # The outer transition stays underneath the tube, not in the face.
            clip_band = smooth01((clip['outerFade']-(screen-rim_screen))/clip['outerFade'])
        else:
            inner, outer = clip.get('band', [.0025, .008])
            clip_band = smooth01((outer-abs(screen-rim_screen))/(outer-inner))
        height = periodic(phi, centers_radius*np.cos(center_angle)-clip.get('gap', .0015))(azimuth)
        capped = smax(field, -(y-center[1])-height, clip.get('blend', .002))
        parent = field+(capped-field)*clip_band
    pad = max(tube)+blend+3*voxel
    active = ((abs(x) >= points[:, 0].min()-pad) & (abs(x) <= points[:, 0].max()+pad)
              & (y >= points[:, 1].min()-pad) & (y <= points[:, 1].max()+pad)
              & (z >= points[:, 2].min()-pad) & (z <= points[:, 2].max()+pad))
    indices = np.argwhere(active)
    queries = origin+indices*voxel
    queries[:, 0] = abs(queries[:, 0])
    controls = [{'p': p.tolist(), 'r': float(r)} for p, r in zip(points, tube)]
    roll = np.full(field.shape, BIG, np.float32)
    roll[tuple(indices.T)] = sweep_sdf({'closed': True, 'points': controls, 'samples': 2}, queries)
    target = smin(parent, roll, blend)
    near = ((roll < blend+max(tube)) | (clip_band > 0.)) & (coverage > 0.)
    ball = np.sqrt((abs(x)-center[0])**2+(y-center[1])**2+(z-center[2])**2)
    seated = smax(target, radius+config.get('clearance', -.0002)-ball,
                   config.get('contactBlend', .0008))
    result = np.where(near, seated, field).astype(np.float32)
    result, removed = remove_sampled_islands(result, coverage, step=max(1, round(.0015/voxel)))
    return result, coverage.copy(), {'rimPoints': points.tolist(), 'tubeRadii': tube.tolist(),
                                    'removedSamples': removed}


def fair_region(origin, voxel, field, coverage, config):
    """Round a local skin feature while pinning the mouth, nose, and eye contact."""
    softened = field
    for patch in config['patches']:
        softened = soften(origin, voxel, softened, patch)
    axes = [origin[k]+np.arange(field.shape[k])*voxel for k in range(3)]
    x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
    guard = smooth01((z-config['holdBelow'])/config.get('heightFade', .006))
    guard = guard*smooth01((y-config['noseBehind'])/config.get('noseFade', .008))
    center = np.asarray(config['eyeCenter'])
    distance = np.sqrt((abs(x)-center[0])**2+(y-center[1])**2+(z-center[2])**2)
    guard = guard*smooth01((distance-config['eyeRadius']-config.get('keepContact', .004))
                           /config.get('contactFade', .005))
    if config.get('holdAbove'):
        guard *= smooth01((config['holdAbove']-z)/config.get('upperFade', .006))
    change = softened-field
    if config.get('outwardOnly'):
        change = np.clip(change, -config['maximumFill'], 0.)
    delta = change*guard
    result = (field+delta).astype(np.float32)
    covered = np.maximum(coverage, (abs(delta) > 1e-10).astype(np.float32))
    result, removed = remove_sampled_islands(result, covered, step=max(1, round(.0015/voxel)))
    return result, covered, {'maximumFieldChange': float(np.max(abs(delta))), 'removedSamples': removed}


def form_patch(origin, voxel, native, underlying, phi, theta, config):
    """Keep parent skin behind the same contour that defines shell and roll."""
    axes = [origin[k]+np.arange(native.shape[k])*voxel for k in range(3)]
    x, y, z = axes[0][:, None, None], axes[1][None, :, None], axes[2][None, None, :]
    center = np.asarray(config['eyeCenter'])
    radius = config['eyeRadius']
    points, tube, angles, centers_radius = rim_geometry(phi, theta, center, radius, config['rim'])
    angle_at = periodic(phi, angles)
    height_at = periodic(phi, centers_radius*np.cos(angles)-config.get('parentGap', .006))
    azimuth = np.mod(np.arctan2(z-center[2], abs(x)-center[0]), 2*np.pi)
    local_angle = angle_at(azimuth)
    along = -(y-center[1])
    left_phi = np.mod(np.arctan2(z-center[2], x-center[0]), 2*np.pi)
    right_phi = np.mod(np.arctan2(z-center[2], -x-center[0]), 2*np.pi)
    left = along-height_at(left_phi)
    right = along-height_at(right_phi)
    side = smooth01((x+config.get('midlineFade', .006))/(2*config.get('midlineFade', .006)))
    cap = left*side+right*(1.-side)
    parent = smax(underlying, cap, config.get('parentBlend', .008))
    radial = np.sqrt((abs(x)-center[0])**2+(z-center[2])**2)
    ball = np.sqrt(radial*radial+(y-center[1])**2)
    cone = radial*np.cos(local_angle)-along*np.sin(local_angle)
    shell = smax(ball-radius-config.get('shellThickness', .0015), -cone,
                 config.get('edgeBlend', .0015))
    target = smin(parent, shell, config.get('shellBlend', .012))
    # Evaluate the smooth analytic sweep only near its padded bounds.
    pad = max(tube)+config['rim'].get('blend', .005)+3*voxel
    active = ((abs(x) >= points[:, 0].min()-pad) & (abs(x) <= points[:, 0].max()+pad)
              & (y >= points[:, 1].min()-pad) & (y <= points[:, 1].max()+pad)
              & (z >= points[:, 2].min()-pad) & (z <= points[:, 2].max()+pad))
    indices = np.argwhere(active)
    queries = origin+indices*voxel
    queries[:, 0] = abs(queries[:, 0])
    controls = [{'p': p.tolist(), 'r': float(r)} for p, r in zip(points, tube)]
    roll = np.full(native.shape, BIG, np.float32)
    roll[tuple(indices.T)] = sweep_sdf({'closed': True, 'points': controls, 'samples': 2}, queries)
    target = smin(target, roll, config['rim'].get('blend', .005))
    target = smax(target, radius+config.get('clearance', -.0002)-ball,
                  config.get('contactBlend', .0008))
    # One capsule has uniform symmetry between the two eye centers.
    distance = np.sqrt(np.maximum(abs(x)-center[0], 0.)**2+(y-center[1])**2+(z-center[2])**2)
    inner, outer = config.get('influence', [.043, .063])
    weight = smooth01((outer-distance)/(outer-inner))
    weight *= smooth01((z-config.get('holdBelow', .395))/config.get('lowerFade', .007))
    for protected in config.get('protect', []):
        shield = np.ones(native.shape, np.float32)
        for k, coordinate in enumerate((abs(x), y, z)):
            lo, hi = protected['box'][k]
            ramp = protected['ramp'][k]
            shield *= smooth01((coordinate-lo)/ramp)*smooth01((hi-coordinate)/ramp)
        weight *= 1.-shield
    corrected = (native+(target-native)*weight).astype(np.float32)
    coverage = (weight > 0.).astype(np.float32)
    corrected, removed = remove_sampled_islands(corrected, coverage, step=max(1, round(.0015/voxel)))
    return corrected, coverage, {'rimPoints': points.tolist(), 'tubeRadii': tube.tolist(),
                                  'removedSamples': removed}
