"""Use the CPU Open Image Denoise library shipped with the studio Blender."""
import ctypes as ct
import json
import os
from pathlib import Path
from threading import local

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, minimum_filter


def library():
    config = json.loads((Path(__file__).resolve().parents[1]/"runner.json").read_text())
    blender = Path(os.environ.get(config["blenderEnv"]) or config["blenderDefault"])
    folder = blender.parent/"blender.shared"
    for backend in ("CUDA", "HIP", "SYCL"):
        os.environ["OIDN_DEVICE_"+backend] = "0"
    directory = os.add_dll_directory(str(folder))
    api = ct.CDLL(str(folder/"OpenImageDenoise.dll"))
    api.directory = directory
    api.cpu = ct.CDLL(str(folder/"OpenImageDenoise_device_cpu.dll"))
    ptr, string, integer, size = ct.c_void_p, ct.c_char_p, ct.c_int, ct.c_size_t
    def bind(name, result, *args):
        fn = getattr(api, "oidn"+name)
        fn.restype, fn.argtypes = result, list(args)
    bind("NewDevice", ptr, integer)
    bind("SetDeviceInt", None, ptr, string, integer)
    bind("SetDeviceBool", None, ptr, string, ct.c_bool)
    bind("CommitDevice", None, ptr)
    bind("GetDeviceError", integer, ptr, ct.POINTER(string))
    bind("NewFilter", ptr, ptr, string)
    bind("SetSharedFilterImage", None, ptr, string, ptr, integer, size, size, size, size, size)
    bind("SetFilterBool", None, ptr, string, ct.c_bool)
    bind("CommitFilter", None, ptr)
    bind("ExecuteFilter", None, ptr)
    bind("ReleaseFilter", None, ptr)
    bind("ReleaseDevice", None, ptr)
    return api


class CPU:
    def __init__(self, threads):
        self.api = api = library()
        self.device = dev = api.oidnNewDevice(1)
        self.check()
        if not dev:
            raise RuntimeError("No OIDN CPU device")
        api.oidnSetDeviceInt(dev, b"numThreads", threads)
        api.oidnSetDeviceBool(dev, b"setAffinity", False)
        api.oidnCommitDevice(dev)
        self.check()

    def check(self):
        msg = ct.c_char_p()
        if self.api.oidnGetDeviceError(self.device, ct.byref(msg)):
            raise RuntimeError(msg.value)

    def __del__(self):
        if getattr(self, "device", None):
            self.api.oidnReleaseDevice(self.device)

    def apply(self, data):
        api = self.api
        result = np.empty_like(data)
        handle = api.oidnNewFilter(self.device, b"RT")
        self.check()
        try:
            h, w, channels = data.shape
            if data.dtype != np.float32 or not data.flags.c_contiguous or channels != 3:
                raise ValueError("Expected contiguous float RGB")
            for name, values in ((b"color", data), (b"output", result)):
                api.oidnSetSharedFilterImage(handle, name, values.ctypes.data, 3, w, h, 0, 0, 0)
            api.oidnSetFilterBool(handle, b"srgb", True)
            api.oidnCommitFilter(handle)
            self.check()
            api.oidnExecuteFilter(handle)
            self.check()
            if not np.isfinite(result).all():
                raise ValueError("Non-finite denoised color")
            return result
        finally:
            api.oidnReleaseFilter(handle)


_state = local()


def stable(image, cleaned):
    """Keep broad tones from the original. Use OIDN for the finest structure."""
    x, y, r, b = image.getbbox()
    raw = np.asarray(image.crop((x,y,r,b)))
    src = raw[:,:,:3].astype(np.float32)
    filtered = np.asarray(cleaned.crop((x,y,r,b)))[:,:,:3].astype(np.float32)
    # The original low frequencies avoid changing denoiser bias as poses move.
    def low(rgb, sigma):
        return gaussian_filter(rgb, (sigma,sigma,0))
    base = low(src, 1.5)
    soften = low(src, 2.5) - base
    weight = np.clip((10-np.abs(soften).max(2)) / 6, 0, 1)
    weight *= minimum_filter(raw[:,:,3], 13) == 255
    result = filtered - low(filtered, 1.5) + base + soften * weight[:,:,None]
    # Keep dark linework and glints in its immediate neighborhood.
    dark = minimum_filter(base.max(2), 11)
    amount = np.clip((dark-80)/55, 0, 1)
    amount *= minimum_filter(raw[:,:,3], 5)==255
    rgba = raw.copy()
    rgba[:,:,:3] = np.clip(np.rint(src + amount[:,:,None]*(result-src)),0,255)
    target = image.copy()
    target.paste(Image.fromarray(rgba), (x,y))
    return target


def denoise(image, threads=1):
    if getattr(_state, "threads", None) != threads:
        _state.cpu = CPU(threads)
        _state.threads = threads
    x, y, r, b = image.getbbox()
    box = (max(0, x-24), max(0, y-24), min(image.width, r+24), min(image.height, b+24))
    data = np.array(image.crop(box))
    alpha = data[:, :, 3:4].astype(np.float32) / 255
    neutral = 0.5
    rgb = np.ascontiguousarray(data[:, :, :3].astype(np.float32) / 255)
    mixed = rgb*alpha + neutral*(1-alpha)
    clean = _state.cpu.apply(mixed)
    # Only replace opaque interiors. Partial strands keep their true color
    # and coverage. Avoid reconstructing RGB by division at low alpha.
    opaque = alpha[:, :, 0] == 1
    data[opaque, :3] = np.rint(np.clip(clean[opaque], 0, 1)*255)
    output = image.copy()
    output.paste(Image.fromarray(data), box[:2])
    return output

