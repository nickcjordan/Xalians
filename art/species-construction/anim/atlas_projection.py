"""Orthographic projection using the actual Blender camera frame and pixel aspect."""
import numpy as np


def project(scene, camera, points):
    if camera.data.type != 'ORTHO':
        raise ValueError('Atlas projection requires an orthographic camera')
    frame = camera.data.view_frame(scene=scene)
    x0, x1 = min(v.x for v in frame), max(v.x for v in frame)
    y0, y1 = min(v.y for v in frame), max(v.y for v in frame)
    matrix = np.array(camera.matrix_world.inverted())
    local = np.atleast_2d(points)@matrix[:3, :3].T+matrix[:3, 3]
    return np.stack([(local[:, 0]-x0)/(x1-x0), (y1-local[:, 1])/(y1-y0)], 1)
