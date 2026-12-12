"""Warm nearby ivory and lift the exposed tips using the original fur coverage."""
import numpy as np
from PIL import Image

from depth import unit
from emission import read_emit, read_horn


def distance(mask, limit):
    """Bounded Euclidean distance in pixels to the nearest true sample."""
    y = np.arange(mask.shape[0], dtype=np.int32)[:, None]
    above = y - np.maximum.accumulate(np.where(mask, y, -limit), axis=0)
    below = np.minimum.accumulate(np.where(mask, y, mask.shape[0]+limit)[::-1], axis=0)[::-1] - y
    vertical = np.minimum(limit, np.minimum(above, below))**2
    d2 = vertical.copy()
    for x in range(1,min(limit,mask.shape[1])):
        d2[:, x:] = np.minimum(d2[:, x:], vertical[:, :-x]+x*x)
        d2[:, :-x] = np.minimum(d2[:, :-x], vertical[:, x:]+x*x)
    return np.sqrt(d2.astype(np.float32))


def maps(image, coverage, paths, weights, scale, level, eyes):
    """Keep the halo out of the distance calculation and off the material masks."""
    power = unit((level-1)/1.7)
    left,top,right,bottom = image.getbbox()
    area = np.s_[top:bottom,left:right]
    rgba = np.asarray(image)[area]
    alpha = np.asarray(coverage)[area].astype(np.float32)/255
    rgb = np.zeros(rgba.shape[:2]+(3,),np.float32)
    protected = np.zeros(rgba.shape[:2], bool)
    for path, weight in zip(paths,weights,strict=True):
        rgb += weight * read_emit(path,image.size)[area].astype(np.float32)
        protected |= read_horn(path,image.size)[area] > 0
    yy, xx = np.ogrid[top:bottom,left:right]
    for x,y,radius in eyes:
        protected |= (xx-x)**2 + (yy-y)**2 <= radius*radius
    rgb /= sum(weights)*np.maximum(.05,alpha[:,:,None])
    r,g,b = np.moveaxis(rgb,2,0)
    pulse = 1 - (1-unit((level-1)/2))**1.9
    ratio = b / np.maximum(r,.0001)
    # The ivory shader emits 4.06, 2.555, .935 scaled by .402 and the pulse.
    ivory = unit((ratio-.17)/.045) * unit((.29-ratio)/.04)
    ivory *= unit((r/max(pulse,.025)-.94)/.40) * unit((g/np.maximum(r,.0001)-.52)/.08)
    ivory *= unit((rgba[:,:,2].astype(np.float32)-116)/38)
    gold = unit((.19-ratio)/.035) * unit((r/max(pulse,.025)-1.4)/.52)
    gold *= unit((rgba[:,:,0].astype(np.float32)-100)/60)
    if not power:
        # At rest ivory has no emission. This color key serves only the board
        # statistics. Both effect weights are exactly zero.
        gold = ((r>.08) & (ratio<.12)).astype(np.float32)
        ivory = ((rgba[:,:,2]>158) & (rgba[:,:,0]>190) & (r<.04)).astype(np.float32)
    ivory[protected] = 0
    gold[protected] = 0
    ivory *= unit(alpha*2)
    gold *= unit(alpha*2)
    near = distance((gold>.55)&(alpha>.5), 20*scale) / scale
    edge = distance(alpha<.5, 4*scale) / scale
    t = unit((19-near)/14)
    proximity = t*t*(3-2*t)
    t = unit((2.5-edge)/2.05)
    tips = t*t*(3-2*t)
    return (area, (ivory>.85)&(near<=12)&(alpha>.9), (gold>.55)&(edge<=2)&(alpha>.5),
            ivory*proximity*power, gold*tips*power)


def paint(image, masks, spill, rim):
    if masks is None or not (spill or rim) or not (masks[3].any() or masks[4].any()):
        return image
    area, _, _, warmth, tips = masks
    rgba = np.array(image)
    rgb = rgba[area][:,:,:3]
    for mask, strength, shift in ((warmth,spill,[13,-6,-26]), (tips,rim,[255,230,134])):
        if not strength:
            continue
        active = mask>0
        source = rgb[active].astype(np.float32)
        if mask is warmth:
            target = source + np.array(shift,np.float32)
        else:
            target = np.maximum(source,np.array(shift,np.float32))
        result = source + (target-source) * mask[active,None]*strength
        rgb[active] = np.rint(np.clip(result,0,255))
    return Image.fromarray(rgba)

