"""A smooth annular face surface connecting one rim to the held native face."""
import numpy as np
from scipy.ndimage import map_coordinates
from recon.grid_warp import trilinear,smooth01
from recon.orbital_surround import iris_frame,opening_curve,opening_coordinates
from parts.common import smax


def annular_surface(native, origin, voxel, points, center, radius, gaze, config):
    center=np.asarray(center);axis,forward,up=iris_frame(gaze)
    step=.001;haxis=np.arange(-.080,.0801,step);vaxis=np.arange(-.070,.0701,step)
    hh,vv=np.meshgrid(haxis,vaxis,indexing='ij')
    base=center+hh[...,None]*axis+vv[...,None]*up
    depth=np.arange(.085,-.0651,-.001)
    previous=np.full(hh.shape,1.);front=np.full(hh.shape,-.065);found=np.zeros(hh.shape,bool)
    for i,f in enumerate(depth):
        value=trilinear(origin,voxel,native,(base+f*forward).reshape(-1,3),1.).reshape(hh.shape)
        if i:
            crossed=(~found)&(previous>=0)&(value<0)
            front[crossed]=depth[i-1]+(f-depth[i-1])*previous[crossed]/(previous[crossed]-value[crossed])
            found|=crossed
        previous=value
    def sample(table,h,v):return map_coordinates(table,[(h-haxis[0])/step,(v-vaxis[0])/step],order=1,mode='nearest')
    a,b=config.get('openingRadii',[.0335,.035]);offset=config.get('openingUp',.003)
    lower_raise=config.get('lowerRaise',0.)
    lateral=config.get('lateralExtension',0.)
    inset=config.get('staticUpperInset',0.)
    e,phi=opening_coordinates(hh,vv,a,b,offset,lower_raise,lateral,inset)
    rh,rv,_=opening_curve(phi,a,b,offset,lower_raise,inset,lateral)
    contact_radius=radius
    if 'rootOverlap' in config:
        contact_radius+=config.get('clearance',.0006)+config.get('lidThickness',.0014)+config['rootOverlap']
    f0=np.sqrt(np.maximum(.000001,contact_radius*contact_radius-rh*rh-rv*rv))+.0001
    outer=config.get('outerScale',1.5)-config.get('lowerNarrowing',.25)*np.maximum(0.,-np.sin(phi))**2
    if 'footprintRadii' in config:
        fa,fb=config['footprintRadii'];fo=config.get('footprintUp',offset)
        lo=np.ones_like(phi);hi=np.full_like(phi,3.)
        for _ in range(24):
            mid=(lo+hi)*.5;mh=mid*rh;mv=offset+mid*(rv-offset)
            pe=np.sqrt((mh/fa)**2+((mv-fo)/fb)**2)
            pa=np.arctan2((mv-fo)/fb,mh/fa)
            limit=config.get('outerScale',1.5)-config.get('lowerNarrowing',.25)*np.maximum(0.,-np.sin(pa))**2
            lo=np.where(pe<limit,mid,lo);hi=np.where(pe>=limit,mid,hi)
        outer=(lo+hi)*.5
    oh,ov=outer*rh,offset+outer*(rv-offset)
    eps=.025
    # A missing ray is not a surface depth. Reject unsupported interpolation
    # stencils before their sentinel can produce ridges or holes in the face.
    anchor_support=np.minimum.reduce([
        sample(found.astype(float),(outer+d)*rh,
               offset+(outer+d)*(rv-offset)) for d in (-eps,0.,eps)])
    if np.any(anchor_support<.999):
        raise ValueError('Orbital boundary extends beyond the sampled native face; expand the native source before meshing')
    f1=sample(front,oh,ov)
    deriv=(sample(front,(outer+eps)*rh,offset+(outer+eps)*(rv-offset))
           -sample(front,(outer-eps)*rh,offset+(outer-eps)*(rv-offset)))/(2*eps)
    span=outer-1.;dy=f1-f0
    m1=deriv*span
    m1=np.where(dy>=0,np.clip(m1,0,3*np.maximum(dy,0)),np.clip(m1,3*np.minimum(dy,0),0))
    t=np.clip((e-1.)/span,0,1)
    curvature=(sample(front,(outer+eps)*rh,offset+(outer+eps)*(rv-offset))
               -2*f1+sample(front,(outer-eps)*rh,offset+(outer-eps)*(rv-offset)))/(eps*eps)
    k1=np.clip(curvature*span*span,-.03,.03)
    # Match the native face through second derivative at the outer ellipse.
    surface=f0+(10*dy-4*m1+.5*k1)*t**3+(-15*dy+7*m1-k1)*t**4+(6*dy-3*m1+.5*k1)*t**5
    surface+=config.get('cushionRaise',.0015)*64*t**3*(1-t)**3
    surface=np.where(e>=outer,front,surface)
    dh,dv=np.gradient(surface,step)
    folded=points.copy();folded[...,0]=abs(folded[...,0]);rel=folded-center
    h,along,v=rel@axis,rel@forward,rel@up
    f=sample(surface,h,v);normalizer=np.sqrt(1+sample(dh,h,v)**2+sample(dv,h,v)**2)
    target=(along-f)/normalizer
    e3,phi3=opening_coordinates(h,v,a,b,offset,lower_raise,lateral,inset)
    r3h,r3v,n3=opening_curve(phi3,a,b,offset,lower_raise,inset,lateral)
    edge=(e3-1.)*(r3h*n3[...,0]+(r3v-offset)*n3[...,1])
    fback=sample(f0,h,v)-.006
    aperture=smax(edge,fback-along,.0004);target=smax(target,-aperture,.0004)
    target=smax(target,radius-config.get('skinOverlap',.0015)-np.linalg.norm(rel,axis=-1),.0004)
    outer3=config.get('outerScale',1.5)-config.get('lowerNarrowing',.25)*np.maximum(0.,-np.sin(np.arctan2((v-offset)/b,h/a)))**2
    if 'footprintRadii' in config:
        outer3=sample(outer,h,v)
    fade=np.clip((outer3-e3)/config.get('fadeWidth',.2),0.,1.)
    weight=fade**3*(10-15*fade+6*fade**2)
    if 'tailStart' in config:
        tail=np.clip((sample(t,h,v)-config['tailStart'])/(1-config['tailStart']),0.,1.)
        tail=tail**3*(10-15*tail+6*tail**2)
        sector=np.maximum(smooth01((h-.006)/.012),smooth01((-.006-v)/.012))
        sector*=1.-smooth01((v-.010)/.008)
        weight*=1.-sector*tail
    weight*=smooth01((folded[...,2]-.390)/.012)*smooth01((.495-folded[...,2])/.009)
    weight*=smooth01((folded[...,1]+.292)/.012)*smooth01((-.130-folded[...,1])/.012)
    bridge=smooth01((.016-folded[...,0])/.010)
    nose=smooth01((.038-folded[...,0])/.010)*smooth01((-.250-folded[...,1])/.012)*smooth01((.432-folded[...,2])/.008)
    mouth=1.-smooth01((folded[...,2]-.395)/.007)
    weight*=(1.-bridge)*(1.-nose)*(1.-mouth)
    result=(native+(target-native)*weight).astype(np.float32)
    return result,weight,dict(nativeRayHitFraction=float(found.mean()),method='annular quintic surface, native outer slope and curvature, C2 radial fade')
