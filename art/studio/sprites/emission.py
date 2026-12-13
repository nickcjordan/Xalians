"""Store Cycles' scene-linear, coverage-weighted Emit pass beside each color PNG."""
from io import BytesIO
from struct import unpack
from zipfile import BadZipFile

import numpy as np


def word(stream):
    name = bytearray()
    while (char := stream.read(1)) != b"\0":
        if not char:
            raise ValueError("Short EXR header")
        name += char
    return name.decode("utf-8")


def extract(path, size, horn=False, eyes=False):
    """Read only our uncompressed, single-part, scanline render result."""
    w, h = size
    with path.open("rb") as src:
        magic, version = unpack("<II", src.read(8))
        if magic != 20000630 or (version & ~0x400) != 2:
            raise ValueError(f"Expected single-part scanline EXR, got version {version}")
        fields = {}
        while key := word(src):
            word(src)
            fields[key] = src.read(unpack("<I", src.read(4))[0])
        if fields["compression"] != b"\0" or unpack("<4i", fields["dataWindow"]) != (0, 0, w-1, h-1):
            raise ValueError("Wrong Emit format or resolution")
        names = []
        ch = BytesIO(fields["channels"])
        spans, stride = [], 0
        while name := word(ch):
            kind, sx, sy = unpack("<i4xii", ch.read(16))
            if kind not in (1, 2) or (sx, sy) != (1, 1):
                raise ValueError(f"Unexpected sample format for {name}")
            dtype = np.dtype("<f2" if kind == 1 else "<f4")
            spans.append((stride, dtype))
            stride += dtype.itemsize * w
            names.append(name)
        rgb = [i for c in "RGB" for i, s in enumerate(names) if s.endswith((".Emit."+c, ".Emission."+c))]
        if len(rgb) != 3:
            raise ValueError(f"Expected one RGB Emit pass in {names}")
        if horn:
            mask = [i for i, name in enumerate(names) if ".HornMask." in name]
            if len(mask) != 1:
                raise ValueError(f"Expected one horn mask in {names}")
            rgb.extend(mask)
        if eyes:
            mask = [i for i, name in enumerate(names) if ".EyeMask." in name]
            if not horn or len(mask) != 1:
                raise ValueError(f"Expected visible eyes and horn in {names}")
            rgb.extend(mask)
        offsets = unpack(f"<{h}Q", src.read(h*8))
        result = np.empty((h, w, len(rgb)), dtype=np.float16)
        for y, offset in enumerate(offsets):
            src.seek(offset)
            if unpack("<iI", src.read(8)) != (y, stride):
                raise ValueError("Invalid EXR scanline")
            scan = src.read(stride)
            for c, channel in enumerate(rgb):
                pos, dtype = spans[channel]
                result[y, :, c] = np.frombuffer(scan, dtype=dtype, count=w, offset=pos)
        if not np.isfinite(result).all():
            raise ValueError("Invalid emission")
        return result


def store_emit(target, values):
    path = target.with_suffix(".emit.npz")
    tmp = path.with_suffix(".part.npz")
    other = {"horn": values[:, :, 3]} if values.shape[-1] >= 4 else {}
    if values.shape[-1] == 5:
        eye = values[:, :, 4]
        if not np.isfinite(eye).all() or eye.min() < -.001 or eye.max() > 1.001:
            raise ValueError("Invalid EyeMask coverage")
        other["eye"] = eye > 0
    np.savez_compressed(tmp, rgb=values[:, :, :3], **other)
    tmp.replace(path)


def read_emit(target, size):
    with np.load(target.with_suffix(".emit.npz"), allow_pickle=False) as f:
        a = f["rgb"]
    if a.shape != (size[1], size[0], 3) or a.dtype != np.float16 or not np.isfinite(a).all():
        raise ValueError("Invalid Emit layer")
    return a


def read_horn(target, size):
    with np.load(target.with_suffix(".emit.npz"), allow_pickle=False) as f:
        mask = f["horn"]
    if (mask.shape != (size[1], size[0]) or mask.dtype != np.float16
            or not np.isfinite(mask).all() or mask.min() < -.001 or mask.max() > 1.001):
        raise ValueError("Invalid HornMask layer")
    return mask


def read_eye(target, size):
    with np.load(target.with_suffix(".emit.npz"), allow_pickle=False) as f:
        mask = f["eye"]
    if mask.shape != (size[1], size[0]) or mask.dtype != np.bool_:
        raise ValueError("Invalid EyeMask layer")
    return mask


def valid_emit(target, size, horn=False, eyes=False):
    try:
        read_emit(target, size)
        if horn:
            read_horn(target, size)
        if eyes:
            read_eye(target, size)
        return True
    except (BadZipFile, OSError, EOFError, KeyError, ValueError):
        return False

