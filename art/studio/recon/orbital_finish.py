"""Bounded changes to an existing orbital field, with a held upper face."""
import numpy as np
from recon.grid_warp import smooth01
from recon.orbital_surround import iris_frame


def lateral_delta(base, before, after, origin, voxel, center, gaze):
    """Apply a temple-opening delta while holding the medial and upper face."""
    points=np.stack(np.meshgrid(*[origin[k]+np.arange(base.shape[k])*voxel
                                 for k in range(3)],indexing='ij'),axis=-1)
    points[...,0]=abs(points[...,0])
    rel=points-np.asarray(center);axis,forward,up=iris_frame(gaze)
    h,v=rel@axis,rel@up
    weight=smooth01((h-.004)/.010)
    weight*=1.-smooth01((v-.026)/.008)
    weight*=smooth01((points[...,2]-.397)/.010)*(1.-smooth01((points[...,2]-.474)/.008))
    weight*=smooth01((points[...,0]-.024)/.008)
    result=(base+(after-before)*weight).astype(np.float32)
    result[weight==0]=base[weight==0]
    return result,weight
