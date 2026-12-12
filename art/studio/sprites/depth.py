"""Optional interior depth from the coat shader's scene-linear heat ramp."""
import numpy as np
from PIL import Image

from emission import read_emit, read_horn


def smooth(x, width):
    # Two box passes give a compact triangular filter at a fixed physical scale.
    for axis in (0, 1, 0, 1):
        pad = [(0, 0)]*2
        pad[axis] = (width//2+1, width//2)
        prefix = np.cumsum(np.pad(x, pad), axis=axis)
        if axis:
            x = (prefix[:, width:] - prefix[:, :-width])/width
        else:
            x = (prefix[width:] - prefix[:-width])/width
    return x


def unit(x):
    return np.clip(x, 0, 1)


def depth_mask(image, paths, weights, scale, level, protected):
    """Use emission itself as a form signal. The cache lacks linear Combined."""
    if level <= 1:
        return None
    left, top, right, bottom = image.getbbox()
    area = np.s_[top:bottom, left:right]
    rgba = np.asarray(image)[area]
    rgb = np.zeros(rgba.shape[:2] + (3,), np.float32)
    horn = np.zeros(rgba.shape[:2], bool)
    for path, weight in zip(paths, weights, strict=True):
        rgb += read_emit(path, image.size)[area].astype(np.float32) * weight
        horn |= read_horn(path, image.size)[area] > 0
    rgb /= sum(weights)
    r, g, b = np.moveaxis(rgb, 2, 0)
    # The gold shader mixes a 0.947 peak contribution with an exponent of 1.9.
    # Its green channel encodes rotated normal, limb side, tip and grazing light.
    pulse = .947 * (1 - (1-unit((level-1)/2))**1.9)
    # The hot ivory mix has B/R = .230 and gold shadows have B/R below .10.
    # Reject eye glints, non-emitting skin, visible horn and transparent edges.
    selected = unit((.165 - b/np.maximum(.0001, r))/.065)
    selected *= unit((r-1.62*pulse)/max(.06, .37*pulse))
    selected *= unit((rgba[:, :, 3].astype(np.float32)-230)/25)
    selected[horn] = 0
    yy, xx = np.ogrid[top:bottom, left:right]
    for x, y, radius in protected:
        selected[(xx-x)**2 + (yy-y)**2 <= radius*radius] = 0
    signal = g / max(.05, pulse)
    width = 2*round(4.375*scale*.4) + 1
    local = smooth(signal*selected, width) / np.maximum(.0001, smooth(selected, width))
    form = .76*local + .24*signal
    shade = unit((2.08-form)/1.45) * selected * unit((level-1)/1.7)
    return area, shade, selected * unit((level-1)/1.7)


def apply_depth(image, mask, strength, linear, amber=0):
    if mask is None or not strength:
        return image
    if not 0 < strength <= 1:
        raise ValueError("Invalid glow depth strength")
    area, shade, gold = mask
    output = np.array(image)
    rgb = output[area][:, :, :3]
    active = shade > 0
    retention = 1-strength*shade[active, None]
    # Shape the existing direct and scattered coat light together. Reduce blue
    # faster to keep recesses amber and leave the surrounding halo untouched.
    color = linear[rgb[active]] * retention**np.array([1, .80, 2.42], np.float32)
    srgb = np.where(color < .0031308, 12.92*color, 1.055*color**(1/2.4)-.055)
    rgb[active] = np.rint(255*srgb)
    if amber:
        # Keep deep shadows and white-hot tips. Shape only display green.
        green = rgb[:, :, 1].astype(np.float32)
        t = unit((green-113)/44) * unit((230-green)/20)
        green -= amber * gold * (t*t*(3-2*t)) * (1+.20*unit((green-168)/32))
        rgb[:, :, 1] = np.rint(green)
    return Image.fromarray(output)
