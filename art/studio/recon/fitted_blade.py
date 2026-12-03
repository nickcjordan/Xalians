"""Fit a smooth sheet to a detached blade and thicken it with a rounded edge.

The source solid supplies the path, cup and outline. Low-order fits remove local
waves. A separate coverage mask holds the original attachment and neighboring
solids. This module has no creature-specific coordinates or file paths.
"""
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree


def smoothstep(t):
    t = np.clip(t, 0., 1.)
    return t*t*t*(t*(t*6.-15.)+10.)


def connected_blade(values, origin, voxel, seed, cut_height):
    """Detach below a height and select only the component containing seed."""
    z = origin[2]+voxel*np.arange(values.shape[2])
    solid = (values < 0.) & (z[None, None, :] <= cut_height)
    labels, _ = ndimage.label(solid)
    index = np.rint((np.asarray(seed)-origin)/voxel).astype(int)
    label = labels[tuple(index)]
    if not label:
        raise ValueError('Blade seed must be inside the detached solid')
    return labels == label


def measure_sections(values, mask, origin, voxel, heights):
    """Sample radial midpoints through each cupped section, including its ends."""
    rows = []
    x = origin[0]+voxel*np.arange(values.shape[0])
    y = origin[1]+voxel*np.arange(values.shape[1])
    angles = np.linspace(-1.65, 1.65, 331)
    radii = np.arange(0., .25, voxel/3.)
    for height in heights:
        k = int(round((height-origin[2])/voxel))
        ii, jj = np.where(mask[:, :, k])
        if not len(ii):
            continue
        center = np.array([x[ii].min()-.005, (y[jj].min()+y[jj].max())/2.])
        points = center+np.stack([np.cos(angles), np.sin(angles)], axis=1)[:, None, :]*radii[None, :, None]
        coords = (points-origin[:2])/voxel
        field = ndimage.map_coordinates(values[:, :, k], coords.reshape(-1, 2).T, order=1, mode='constant', cval=1.).reshape(len(angles), -1)
        solid = ndimage.map_coordinates(mask[:, :, k].astype(float), coords.reshape(-1, 2).T, order=0, mode='constant').reshape(len(angles), -1) > .5
        field = np.where(solid, field, 1.)
        inside = field < 0
        first = inside.argmax(axis=1)
        last = len(radii)-1-inside[:, ::-1].argmax(axis=1)
        thickness = (last-first)*voxel/3.
        typical = np.median(thickness[inside.any(axis=1) & (abs(angles) < .8)])
        valid = inside.any(axis=1) & (thickness > typical*.65)
        if valid.sum() < 20:
            continue
        # Tangent rays near the rounded ends are discarded. The remaining
        # centerline ends are extended by half the lost angular band.
        lo, hi = angles[valid].min(), angles[valid].max()
        u = (angles[valid]-(lo+hi)/2.)/((hi-lo)/2.)
        r = (radii[first[valid]]+radii[last[valid]])/2.
        mid = center+np.stack([np.cos(angles[valid]), np.sin(angles[valid])], axis=1)*r[:, None]
        rows.append({'z': float(origin[2]+k*voxel), 'u': u, 'points': mid,
                     'thickness': thickness[valid], 'angleEnds': [lo, hi]})
    return rows


def fit_sheet(sections, tip_height, top_height, degree=(4, 5)):
    """Fit a tensor polynomial after separating the rounded tip's width taper.

    Width vanishes with a square-root taper at the sheet tip. A uniform offset
    rounds the remaining boundary without a pointed end or a second rim.
    """
    us, ts, targets = [], [], []
    for row in sections:
        t = (row['z']-tip_height)/(top_height-tip_height)
        if not 0. < t <= 1.:
            continue
        us.extend(row['u'])
        ts.extend([t]*len(row['u']))
        targets.extend(row['points'])
    u, t, target = np.array(us), np.array(ts), np.array(targets)
    # Separate the center path and a smoothly tapered transverse shape. Every
    # nonconstant transverse term vanishes at the tip.
    terms = [(i, j) for i in range(degree[0]+1) for j in range(degree[1]+1)]
    basis = np.stack([t**i*u**j*(np.sqrt(t) if j else 1.) for i, j in terms], axis=1)
    coefficients = np.linalg.lstsq(basis, target, rcond=1e-9)[0]
    predicted = basis@coefficients
    return {'tip': float(tip_height), 'top': float(top_height),
            'terms': terms, 'coefficients': coefficients.tolist(),
            'rms': float(np.sqrt(np.mean((predicted-target)**2)))}


def sheet_points(fit, u, t):
    u, t = np.broadcast_arrays(u, t)
    out = np.zeros(u.shape+(3,))
    for (i, j), c in zip(fit['terms'], fit['coefficients']):
        basis = t**i*u**j*(np.sqrt(np.maximum(t, 0.)) if j else 1.)
        out[..., :2] += basis[..., None]*np.asarray(c)
    if 'outline' in fit:
        outline = fit['outline']
        center = np.polynomial.polynomial.polyval(t, outline['center'])
        half_width = np.sqrt(np.maximum(t, 0.))*np.polynomial.polynomial.polyval(t, outline['halfWidth'])
        ends = []
        for end in (-1., 1.):
            value = np.zeros(t.shape)
            for (i, j), c in zip(fit['terms'], fit['coefficients']):
                value += t**i*end**j*(np.sqrt(np.maximum(t, 0.)) if j else 1.)*c[1]
            ends.append(value)
        current_center = (ends[0]+ends[1])/2.
        current_half = (ends[1]-ends[0])/2.
        scaled = (out[..., 1]-current_center)/np.maximum(current_half, 1e-8)
        out[..., 1] = center+scaled*np.maximum(half_width, 0.)
    out[..., 2] = fit['tip']+t*(fit['top']-fit['tip'])
    return out


def fit_outline(mask, origin, voxel, fit, half_thickness, heights, degree=4):
    """Fit the measured side outline, allowing for the rounded sheet offset."""
    ts, centers, widths = [], [], []
    for height in heights:
        k = int(round((height-origin[2])/voxel))
        _, jj = np.where(mask[:, :, k])
        t = (origin[2]+k*voxel-fit['tip'])/(fit['top']-fit['tip'])
        if not len(jj) or not 0. < t <= 1.:
            continue
        lo, hi = origin[1]+voxel*jj.min(), origin[1]+voxel*jj.max()
        width = (hi-lo)/2.-half_thickness
        if width <= 0.:
            continue
        ts.append(t)
        centers.append((hi+lo)/2.)
        widths.append(width/np.sqrt(t))
    return {'center': np.polynomial.polynomial.polyfit(ts, centers, degree).tolist(),
            'halfWidth': np.polynomial.polynomial.polyfit(ts, widths, degree).tolist()}


def sheet_samples(fit, spacing=.00065):
    """Dense smooth sheet samples for a subvoxel distance approximation."""
    ts = np.linspace(0., 1., int(np.ceil((fit['top']-fit['tip'])/spacing))+1)
    # A conservative transverse count resolves both a broad cup and its ends.
    us = np.linspace(-1., 1., int(np.ceil(.26/spacing))+1)
    u, t = np.meshgrid(us, ts, indexing='ij')
    return sheet_points(fit, u, t).reshape(-1, 3)


def replace_blade(values, mask, origin, voxel, fit, half_thickness,
                  root_start, root_end, padding=.025, spacing=.00065):
    """Blend only the detached blade's neighborhood into the original field.

    The blend is exactly zero above root_end and outside the blade's distance
    neighborhood. A nearest-solid guard protects a nearby torso or limb.
    """
    if not root_start < root_end:
        raise ValueError('Root fade must have positive length')
    distance = ndimage.distance_transform_edt(~mask, sampling=voxel).astype(np.float32)
    other = (values < 0.) & ~mask
    other_distance = ndimage.distance_transform_edt(~other, sampling=voxel).astype(np.float32)
    z = origin[2]+voxel*np.arange(values.shape[2])
    weight = smoothstep((root_end-z[None, None, :])/(root_end-root_start))
    weight = weight*smoothstep((padding-distance)/(.4*padding))
    weight *= smoothstep((other_distance-distance-.003)/.008)
    active = np.argwhere(weight > 0.)
    tree = cKDTree(sheet_samples(fit, spacing))
    out = values.copy()
    for start in range(0, len(active), 200000):
        indices = active[start:start+200000]
        distance, _ = tree.query(origin+indices*voxel, workers=-1)
        new = distance-half_thickness
        ix = tuple(indices.T)
        out[ix] = values[ix]*(1.-weight[ix])+new*weight[ix]
    return out, weight
