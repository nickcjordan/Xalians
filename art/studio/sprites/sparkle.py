"""Test a positive outlier limit on opaque, low-gradient regions at master resolution."""
import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter, median_filter, minimum_filter, uniform_filter

from plan import project


def eye_regions(frame, facing, scale, settings):
    radius = settings.get("eyeRadiusMm", 0) * .4 * scale
    return [(*project(frame["sockets"][name], facing, scale), radius) for name in ("eye_l", "eye_r")]


def eye_pixels(eyes, area, padding=0):
    """Crop a visible matte. Only historical socket disks have radius padding."""
    if isinstance(eyes, np.ndarray):
        return eyes[area]
    yy, xx = np.ogrid[area]
    mask = np.zeros((yy.size, xx.size), dtype=bool)
    for x, y, radius in eyes:
        mask |= (xx-x)**2 + (yy-y)**2 <= (radius+padding)**2
    return mask


def neighborhoods(image, linear, gradient, protected=()):
    data = np.asarray(image)
    a = data[:, :, 3]
    values = linear[data[:, :, :3]] * (a.astype(np.float32) / 255)[:, :, None]
    med = median_filter(values, (5, 5, 1))
    smooth = uniform_filter(med, (5, 5, 1))
    spread = maximum_filter(smooth, (5, 5, 1)) - minimum_filter(smooth, (5, 5, 1))
    # Preserve silhouettes, the dark eyes and the bright glints on their rims.
    eligible = (minimum_filter(a, 9) == 255) & (spread.max(2) <= gradient) & (smooth.max(2) > .18)
    eligible &= ~eye_pixels(protected, np.s_[0:image.height, 0:image.width])
    return med, eligible


def limit(image, linear, settings, regions=None, protected=()):
    if not settings["enabled"]:
        return image
    threshold = settings["threshold"]
    if not 0 < threshold <= 1 or not 0 < settings["gradient"] <= 1:
        raise ValueError("Invalid sparkle clamp settings")
    if regions is None:
        x, y, right, bottom = image.getbbox()
        # No eligible pixel can be within four pixels of transparency. Pad
        # by the full filter radius to retain the exact boundary conditions.
        box = max(0, x-8), max(0, y-8), min(image.width, right+8), min(image.height, bottom+8)
        tile = image.crop(box)
        eyes = eye_pixels(protected, np.s_[box[1]:box[3], box[0]:box[2]])
        regions = neighborhoods(tile, linear, settings["gradient"], eyes)
        output = image.copy()
        output.paste(limit(tile, linear, settings, regions), box[:2])
        return output
    med, eligible = regions
    data = np.array(image)
    # Eligible neighborhoods have unit alpha, so the premultiplied cap is
    # also the straight RGB cap. Leave all other bytes unchanged.
    cap = np.minimum(1, med[eligible] + threshold)
    srgb = np.where(cap <= .0031308, 12.92 * cap, 1.055 * cap ** (1/2.4) - .055)
    data[eligible, :3] = np.minimum(data[eligible, :3], np.rint(255*srgb))
    return Image.fromarray(data)

