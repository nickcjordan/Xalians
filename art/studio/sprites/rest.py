"""Shade the lower coat tones from a mask-normalized, smooth brightness field."""
import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter, uniform_filter

from emission import read_emit, read_horn
from depth import unit


def local_mean(values, scale):
    width = 8*scale+1
    return uniform_filter(uniform_filter(values, width), width)


def shade_map(image, path, scale, level, eyes):
    fade = 1 - unit((level-1)/1.69)
    if not fade:
        return None
    x, y, r, b = image.getbbox()
    area = np.s_[y:b,x:r]
    rgba = np.asarray(image)[area]
    a = rgba[:,:,3].astype("f")/255
    red, green, blue = np.moveaxis(rgba[:,:,:3].astype("f"),2,0)
    emission = read_emit(path, image.size)[area].astype("f")
    horn = read_horn(path, image.size)[area] > 0
    shield = maximum_filter(horn, 5)
    yy, xx = np.ogrid[y:b,x:r]
    for u,v,radius in eyes:
        shield |= (xx-u)**2+(yy-v)**2 <= (radius+2)**2
    shield |= a < .95
    er, eg, eb = np.moveaxis(emission,2,0)
    # Gold emits at rest. Reject reflected whites, red facial features and pads.
    key = eb/np.maximum(er, .001)
    gold = unit((er-.01)/.09) * unit((.17-key)/.065)
    gold *= unit((green-blue-10)/24)
    ivory = unit((blue-123)/38) * unit((.31 - (red-blue)/np.maximum(red,1))/.08)
    ivory *= 1-gold
    ivory *= unit((green-blue+19)/13)
    gold[shield] = 0
    ivory[shield] = 0
    light = .299*red + .587*green + .114*blue
    def field(mask):
        den = local_mean(mask,scale)
        shade = local_mean(light*mask,scale)/np.maximum(den,.001)
        return shade, mask*unit((den-.04)/.13)*fade
    return area, field(gold), field(ivory)


def apply_rest(image, fields, gold, ivory):
    if fields is None or (not gold and not ivory):
        return image
    area, (tone, gold_mask), (cream, ivory_mask) = fields
    rgba = np.array(image)
    rgb = rgba[area][:,:,:3]
    # Fixed knots in 8-bit luma hold the same shade across all poses.
    for channel, (mid, low, tip, lift) in enumerate(((18,32,2,28),(32,52,8,10),(38,51,8,4))):
        shift = np.interp(tone,[90,141,165,182,196],[0,tip,low,mid,0])
        warm = unit((239-cream)/25)*lift
        value = rgb[:,:,channel] + warm*ivory_mask*ivory - shift*gold_mask*gold
        rgb[:,:,channel] = np.clip(np.rint(value), 0, 255)
    return Image.fromarray(rgba)

