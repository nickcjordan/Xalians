"""Standalone overlapped animal-mouth targets on the approved skin topology.

The upper pads retain their soft margin. The lower face is authored beneath
them, faired as one surface and given a compact chin. A raised copy of the
proven closed oral lining supplies internal structure, not the visible face.
All dimensions are meters. These static targets do not install rig controls.
"""
import numpy as np
from recon.mouth_relaxed import curvature_fade as fade
from recon.mouth_surface import fair


OPTIONS = {
    'C1': dict(chin_rise=.002, lower_back=.001, pad_drop=.0007, gap=.0030, jaw_round=.55),
    'C2': dict(chin_rise=.004, lower_back=.002, pad_drop=.0020, gap=.0028, jaw_round=.75),
    'C3': dict(chin_rise=.006, lower_back=.003, pad_drop=.0032, gap=.0026, jaw_round=.90),
}


def construct(rest, labels, keys, config, edges=None):
    """Author the pad, lower-lip and chin relationship from the open skin.

    The narrow interior contracts while unit tangents at its boundaries keep
    the pad fronts round. No lateral expansion is used. Fairing holds the
    draped upper pads while treating the lower face as one connected surface.
    """
    p=np.asarray(rest,float);q=p.copy();x,y,z=p.T
    ids=np.flatnonzero((abs(x)<.068)&(y<-.175)&(z>.285)&(z<.407))
    ax,ay,az=p[ids].T;ux=abs(ax)
    upper=np.interp(ux,[0.,.010,.020,.027,.034,.045,.068],
                    [.379,.374,.376,.382,.384,.385,.385])
    lower=np.interp(ux,[0.,.010,.020,.027,.034,.045,.068],
                    [.348,.349,.352,.360,.373,.378,.378])
    upper+=.006*fade((ay+.260)/.035)
    lower=np.minimum(lower,upper-.003)
    support=fade((.068-ux)/.023)*fade((-.175-ay)/.045)
    drop=config['pad_drop']*np.exp(-((ux-.014)/.022)**2)
    seam=upper-drop
    rise=config['chin_rise']*np.exp(-(ux/.037)**2)
    delta=seam-config['gap']-lower
    below=az+rise*fade((az-.285)/(.323-.285))
    jaw=az+rise+(delta-rise)*fade((az-.323)/(lower-.323))
    above=az-drop*(1.-fade((az-upper)/(.407-upper)))
    length=upper-lower;t=np.clip(az-lower,0.,length);b=.001
    tails=b*(1.-np.exp(-t/b))+b*(np.exp((t-length)/b)-np.exp(-length/b))
    interior=seam-config['gap']+tails+(config['gap']-2*b*(1.-np.exp(-length/b)))*t/length
    mapped=np.where(az<.323,below,np.where(az<lower,jaw,np.where(az<upper,interior,above)))
    q[ids,2]+=(mapped-az)*support
    lower_role=1.-fade((az-lower)/np.maximum(upper-lower,.001))
    depth_support=fade((az-.285)/.030)*fade((.401-az)/.015)
    q[ids,1]+=config['lower_back']*lower_role*support*depth_support
    newz=q[ids,2]
    envelope=-.254+.018*((newz-.347)/.030)**2+.008*(ux/.040)**2
    band=(1.-fade((az-lower)/.008))*fade((az-.300)/.020)
    inward=.002*np.logaddexp(0.,(envelope-q[ids,1])/.002)
    q[ids,1]+=config['jaw_round']*inward*band*support
    if edges is not None:
        role=1.-fade((az-lower)/np.maximum((upper-lower)*.45,.002))
        weight=np.zeros(len(p));weight[ids]=role*support*fade((az-.303)/.018)
        weight[np.asarray(labels)==list(keys).index('tongue')]=0.
        sm=fair(q,edges,weight,900);q[:,1:]=sm[:,1:]
    nose=np.asarray(labels)==list(keys).index('nose')
    q[nose]=p[nose]
    return q


def round_chin(rest, authored):
    """Restore projection broadly after fairing, with a compact exact collar."""
    p=np.asarray(rest,float);q=np.asarray(authored,float).copy();x,y,z=q.T.copy()
    w=(np.exp(-(x/.038)**2-((z-.348)/.027)**2)*fade((-.205-y)/.030)
       *(1.-fade((z-.365)/.010))*fade((.068-abs(x))/.020)
       *fade((z-.305)/.012)*fade((.370-p[:,2])/.009))
    q[:,1]-=.006*w
    q[:,2]+=.004*fade((.344-z)/.018)*w
    return q


def fit_lining(rest, authored, reference):
    """Place a known closed lining 8 mm higher behind the draped pads.

    The broad spatial blend avoids a splice wall. The upper pad roots and
    nose stay held. Remaining internal collisions are reported by the caller.
    """
    p=np.asarray(rest,float);q=np.asarray(authored,float).copy()
    reference=np.asarray(reference,float).copy();reference[:,2]+=.008
    x,y,z=p.T
    w=(fade((.061-abs(x))/.026)*fade((y+.269)/.022)*fade((-.176-y)/.020)
       *fade((q[:,2]-.350)/.016)*fade((.411-q[:,2])/.014)
       *(1.-fade((z-.379)/.010)))
    q+=(reference-q)*w[:,None]
    return q


def generate(rest, labels, keys, edges, reference, option):
    """Reproduce one complete still target without changing the input arrays."""
    authored=construct(rest,labels,keys,OPTIONS[option],edges)
    # Preserve the measured sculpt handoff before subsequent field operations.
    authored=authored.astype(np.float32).astype(float)
    q=fit_lining(rest,round_chin(rest,authored),reference)
    nose=np.asarray(labels)==list(keys).index('nose');q[nose]=np.asarray(rest)[nose]
    return q
