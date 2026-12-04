"""Rigid spherical lid motion and complete-triangle clearance geometry."""
import numpy as np


def triangle_radii(triangles, center):
    """Distance from an eye center to each complete triangle, including chords."""
    triangles = np.asarray(triangles, float)-np.asarray(center)
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    ab, ac = b-a, c-a
    normal = np.cross(ab, ac)
    norm2 = np.einsum('ij,ij->i', normal, normal)
    edge_scale2 = np.maximum.reduce([np.einsum('ij,ij->i', ab, ab),
                                     np.einsum('ij,ij->i', ac, ac),
                                     np.einsum('ij,ij->i', c-b, c-b)])
    valid = norm2 > np.maximum(edge_scale2*edge_scale2*1e-12, 1e-50)
    projection = normal*(np.einsum('ij,ij->i', a, normal)/np.maximum(norm2, 1e-300))[:, None]
    inside = np.ones(len(a), bool)
    for p, q in ((a, b), (b, c), (c, a)):
        winding = np.einsum('ij,ij->i', np.cross(q-p, projection-p), normal)
        inside &= winding/np.maximum(norm2, 1e-300) >= -1e-10
    distance2 = np.where(inside & valid,
                         np.einsum('ij,ij->i', projection, projection), np.inf)
    for p, q in ((a, b), (b, c), (c, a)):
        edge = q-p
        t = np.clip(-np.einsum('ij,ij->i', p, edge)
                    /np.maximum(np.einsum('ij,ij->i', edge, edge), 1e-30), 0., 1.)
        closest = p+t[:, None]*edge
        distance2 = np.minimum(distance2, np.einsum('ij,ij->i', closest, closest))
    return np.sqrt(distance2)


def rotate_lid(points, pivot, axis, degrees, amount=1.):
    """Rigid spherical lid motion with a reusable rig pivot, axis, and angle."""
    if not 0. <= amount <= 1.:
        raise ValueError('Blink amount must be in [0, 1]')
    axis = np.asarray(axis, float)
    length = np.linalg.norm(axis)
    if length < 1e-12:
        raise ValueError('A lid rotation needs a nonzero axis')
    axis /= length
    angle = np.radians(degrees)*amount
    relative = np.asarray(points, float)-np.asarray(pivot)
    moved = (relative*np.cos(angle)+np.cross(axis, relative)*np.sin(angle)
             +np.outer(relative@axis, axis)*(1.-np.cos(angle)))
    return moved+np.asarray(pivot)


def section_lid_motion(points, pivot, motion, amount=1.):
    """Slide independent spherical sections to a shared curved closing seam.

    Horizontal coordinate and radius stay fixed. Only latitude changes, so the
    curved open rim can close without deforming the face or shrinking the ball.
    """
    if not 0. <= amount <= 1.:
        raise ValueError('Blink amount must be in [0, 1]')
    basis = np.asarray([motion['axis'], motion['forward'], motion['up']], float)
    if not np.allclose(basis@basis.T, np.eye(3), atol=1e-6):
        raise ValueError('Section blink requires an orthonormal iris frame')
    relative = np.asarray(points, float)-np.asarray(pivot)
    h, forward, vertical = (relative@basis.T).T
    profile = np.asarray(motion['profile'], float)
    delta = (np.interp(h, profile[:, 0], profile[:, 2])
             -np.interp(h, profile[:, 0], profile[:, 1]))*amount
    f = forward*np.cos(delta)-vertical*np.sin(delta)
    v = forward*np.sin(delta)+vertical*np.cos(delta)
    return np.asarray(pivot)+np.column_stack([h, f, v])@basis
