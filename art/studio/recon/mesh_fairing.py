"""One constrained biharmonic fairing solve on connected native skin."""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu


def extend_surface_displacement(source, target, queries, held_points=None,
                                hold_radius=2.5, hold_fade=4.5):
    """Extend a surface motion in millimeters with an exact protected collar.

    Inverse field evaluation queries the target surface. Protected source
    anatomy has a flat zero-motion collar wider than a unit-voxel interpolation
    stencil, then a quintic transition into the measured surface motion.
    """
    from scipy.spatial import cKDTree
    source=np.asarray(source,float);target=np.asarray(target,float)
    queries=np.asarray(queries,float)
    if source.shape!=target.shape or source.ndim!=2 or source.shape[1]!=3 or not len(source):
        raise ValueError('Matching nonempty surface point arrays are required')
    if not 0<=hold_radius<hold_fade:
        raise ValueError('The hold fade must exceed the nonnegative hold radius')
    def smooth(x):
        t=np.clip(x,0.,1.);return t*t*t*(10.-15.*t+6.*t*t)
    distance,indices=cKDTree(target).query(queries,k=min(8,len(target)),workers=-1)
    if distance.ndim==1:distance=distance[:,None];indices=indices[:,None]
    weights=1./np.maximum(distance,.2)**2
    motion=np.sum((target-source)[indices]*weights[...,None],axis=1)/weights.sum(axis=1)[:,None]
    motion*=(1.-smooth((distance[:,0]-6.)/10.))[:,None]
    if held_points is not None and len(held_points):
        held_distance=cKDTree(held_points).query(queries,workers=-1)[0]
        motion*=smooth((held_distance-hold_radius)/(hold_fade-hold_radius))[:,None]
    return motion


def blend_replacement(values, coverage, held_values, held_coverage, hold_weight):
    """Blend effective replacement fields without changing the base contribution.

    Restoring distance values alone is insufficient when held coverage is zero
    or partial. Blend the coverage and its weighted distance numerator together.
    """
    weight=np.asarray(hold_weight)
    mixed=(1-weight)*coverage+weight*held_coverage
    numerator=(1-weight)*coverage*values+weight*held_coverage*held_values
    result=np.divide(numerator,mixed,out=np.asarray(held_values).copy(),where=mixed>0)
    return result,mixed


def replacement_halo(coverage, layers=3):
    """Zero-coverage neighbors that still need valid interpolation samples."""
    from scipy.ndimage import binary_dilation
    active=np.asarray(coverage)>0
    return (~active)&binary_dilation(active,iterations=layers)


def curvature_operator(points, faces):
    """Cotangent stiffness with barycentric area, a physical surface operator."""
    p = np.asarray(points, float); f = np.asarray(faces, int)
    a,b,c = (p[f[:,i]] for i in range(3))
    double_area = np.maximum(np.linalg.norm(np.cross(b-a,c-a),axis=1),1e-12)
    cot = [np.sum((b-a)*(c-a),axis=1)/double_area,
           np.sum((a-b)*(c-b),axis=1)/double_area,
           np.sum((a-c)*(b-c),axis=1)/double_area]
    edges = np.concatenate([f[:,[1,2]],f[:,[0,2]],f[:,[0,1]]])
    weights = np.concatenate(cot)*.5; i,j = edges.T
    adjacency = sparse.coo_matrix((np.r_[weights,weights],(np.r_[i,j],np.r_[j,i])),shape=(len(p),len(p))).tocsr()
    stiffness = sparse.diags(np.asarray(adjacency.sum(axis=1)).ravel())-adjacency
    mass = np.maximum(np.bincount(f.ravel(),weights=np.repeat(double_area/6,3),minlength=len(p)),1e-10)
    normals = np.zeros_like(p);cross=np.cross(b-a,c-a)
    for k in range(3):np.add.at(normals,f[:,k],cross)
    normals /= np.maximum(np.linalg.norm(normals,axis=1),1e-12)[:,None]
    return sparse.diags(1/np.sqrt(mass))@stiffness,mass,normals


def fair_mesh_normal(points_mm, faces, free, length_mm, maximum_fill_mm=3., target_fill_mm=0., tolerance_mm=.001):
    """Fill concave joins along source normals using one bounded surface field.

    This uses physical mean-curvature energy, exact held anatomy, and outward
    motion only. It cannot retract the cheek to deepen the orbital cavity or
    move samples tangentially across a held feature.
    """
    p=np.asarray(points_mm,float);free=np.asarray(free,bool)
    lap,mass,normals=curvature_operator(p,faces)
    indices=np.flatnonzero(free);rows=np.asarray(abs(lap[:,indices]).sum(axis=1)).ravel()>0
    l=lap[rows][:,indices];residual=lap[rows]@p
    data_weight=mass[indices]/length_mm**4
    matrix=sparse.diags(data_weight,format='csc')
    prior=np.broadcast_to(np.asarray(target_fill_mm),len(p))[indices]
    upper=np.broadcast_to(np.asarray(maximum_fill_mm),len(p))[indices]
    rhs=data_weight*prior
    for k in range(3):
        a=l.multiply(normals[indices,k][None,:]);matrix=matrix+a.T@a;rhs-=a.T@residual[:,k]
    scale=float(np.median(matrix.diagonal()));matrix=(matrix/scale).tocsc();rhs/=scale
    rho=.1;solve=splu(matrix+sparse.eye(len(indices),format='csc')*rho).solve
    bounded=np.zeros(len(indices));dual=np.zeros(len(indices))
    for iteration in range(4000):
        delta=solve(rhs+rho*(bounded-dual));previous=bounded
        relaxed=1.6*delta-.6*previous
        bounded=np.clip(relaxed+dual,0.,upper);dual+=relaxed-bounded
        primal=float(abs(delta-bounded).max());dual_residual=float(rho*abs(bounded-previous).max())
        if max(primal,dual_residual)<tolerance_mm:break
        if iteration%50==49:
            change=2. if primal>10*dual_residual else (.5 if dual_residual>10*primal else 1.)
            if change!=1.:
                rho*=change;dual/=change
                solve=splu(matrix+sparse.eye(len(indices),format='csc')*rho).solve
    result=p.copy();result[indices]+=normals[indices]*bounded[:,None]
    return result,dict(lengthMm=length_mm,freeVertices=len(indices),maximumFillMm=float(bounded.max()),
        maxDisplacementMm=float(bounded.max()),solverIterations=iteration+1,primalResidualMm=primal,
        dualResidual=dual_residual,solverToleranceMm=tolerance_mm,solverConverged=max(primal,dual_residual)<tolerance_mm,
        operator='Cotangent mean-curvature energy with barycentric area; outward source-normal displacement only')


def fair_mesh(points_mm, faces, free, length_mm):
    """Fair the surface together while holding all declared anatomy exactly.

    The graph remains connected across former part boundaries. Curvature rows
    adjoining fixed vertices retain the original boundary tangent. No mesh
    patch, profile endpoint, or independently blended eye ring is introduced.
    """
    p = np.asarray(points_mm, float)
    f = np.asarray(faces, int)
    free = np.asarray(free, bool)
    edges = np.concatenate([f[:,[0,1]], f[:,[1,2]], f[:,[2,0]]])
    edges = np.unique(np.sort(edges, axis=1), axis=0)
    a,b = edges.T
    spacing = float(np.median(np.linalg.norm(p[a]-p[b], axis=1)))
    adjacency = sparse.coo_matrix((np.ones(2*len(a)), (np.r_[a,b],np.r_[b,a])),shape=(len(p),len(p))).tocsr()
    degree = np.asarray(adjacency.sum(axis=1)).ravel()
    lap = sparse.diags(degree)-adjacency
    lap = lap/6.
    indices = np.flatnonzero(free)
    rows = np.asarray(abs(lap[:,indices]).sum(axis=1)).ravel() > 0
    active = lap[rows][:,indices]
    alpha = (spacing/length_mm)**4
    matrix = (active.T@active+sparse.eye(len(indices))*alpha).tocsc()
    residual = lap[rows]@p
    delta = splu(matrix).solve(-active.T@residual)
    result = p.copy();result[indices] += delta
    return result,dict(medianEdgeMm=spacing,freeVertices=len(indices),lengthMm=length_mm,
                      maxDisplacementMm=float(np.linalg.norm(delta,axis=1).max()))


def fair_mesh_cotangent(points_mm, faces, free, length_mm, preserve_volume=False):
    """Fair positions with physical surface area instead of graph valence."""
    p=np.asarray(points_mm,float);indices=np.flatnonzero(free)
    lap,mass,normals=curvature_operator(p,faces)
    rows=np.asarray(abs(lap[:,indices]).sum(axis=1)).ravel()>0
    a=lap[rows][:,indices]
    matrix=(a.T@a+sparse.diags(mass[indices]/length_mm**4)).tocsc()
    solve=splu(matrix).solve
    delta=solve(-a.T@(lap[rows]@p))
    pressure=mass[indices,None]*normals[indices]
    before=float(np.sum(delta*pressure))
    if preserve_volume:
        response=solve(pressure)
        delta-=response*(before/np.sum(response*pressure))
    result=p.copy();result[indices]+=delta
    return result,dict(lengthMm=length_mm,freeVertices=len(indices),maxDisplacementMm=float(np.linalg.norm(delta,axis=1).max()),
        preserveFirstOrderVolume=preserve_volume,unconstrainedVolumeChangeCubicMm=before,volumeChangeCubicMm=float(np.sum(delta*pressure)),
        operator='Area-weighted cotangent biharmonic fairing of one connected surface; no added displacement prior')
