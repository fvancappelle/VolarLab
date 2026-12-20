"""VolarLab 7. Dimensionless batch geometry, last axis xy."""
import os
for var in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[var]='1'
from pathlib import Path
import numpy as np,pandas as pd,sys,json,hashlib
from scipy.signal import savgol_filter
from scipy.fft import dct,idct
from scipy.stats import rankdata,spearmanr,false_discovery_control
from scipy.interpolate import CubicSpline
from numpy.linalg import norm
R=Path('private/rl7');E=R/'results';V=Path('private/rl6/results');S=7041
def frame(p):
 d=p[:,-1]-p[:,0];span=norm(d,axis=1);u=d/span[:,None]
 rot=np.stack([u,u[:,::-1]*[-1,1]],1)
 return (p-p[:,:1])@rot.transpose(0,2,1)/span[:,None,None],span,rot
def arc(s,theta,k,p0):
 z=s*np.asarray(k)[...,None]/2;phi=z+np.asarray(theta)[...,None]
 return np.asarray(p0)[...,None,:]+(s*np.sinc(z/np.pi))[...,None]*np.stack([np.cos(phi),np.sin(phi)],-1)
def field(q,b,jac=False):
 k,h,a=b.T[:,:,None];x=q[:,:,0]-.5;y=q[:,:,1]
 u=x*np.cos(a)+y*np.sin(a);z=y*np.cos(a)-x*np.sin(a)-h
 hyp=np.maximum(np.hypot(k*u,k*z-1),1e-10)
 res=(k*(u*u+z*z)-2*z)/(1+hyp)
 if not jac:return res
 return res,np.stack([.5*(u*u+z*z-res*res)/hyp,(1-k*z)/hyp,u*(1+k*h)/hyp],axis=2)
def refine(q,b,robust=False,it=13):
 b=b.copy();step=np.zeros(len(q));runs=np.zeros(len(q),int)
 for j in range(it):
    r,J=field(q,b,True);W=J.transpose(0,2,1)
    if robust:W=W/np.sqrt(1+(r[:,None,:]/.008)**2)
    d=np.linalg.solve(W@J+1e-12*np.eye(3),W@r[:,:,None])[:,:,0]
    step=norm(d,axis=1);runs[step>1e-8]=j+1
    b-=d/np.maximum(step[:,None]/1.2,1)
    if step.max()<1e-9:break
 return b,field(q,b),step,runs
def algebra(q):
 A=np.concatenate([2*q,np.ones_like(q[:,:,:1])],2)
 c=(np.linalg.pinv(A)@(q*q).sum(2)[:,:,None])[:,:2,0]
 d=norm(q-c[:,None],axis=-1)
 return c,d.mean(1),d-d.mean(1)[:,None]
def direct(q,c):
 c=c.copy()
 for _ in range(25):
    v=c[:,None]-q;d=norm(v,axis=-1);r=d-d.mean(1)[:,None]
    J=v/np.maximum(d[...,None],1e-13);J-=J.mean(1,keepdims=True)
    M=J.transpose(0,2,1)
    step=np.linalg.solve(M@J+1e-14*np.eye(2),M@r[:,:,None])[:,:,0]
    c-=step
    if norm(step,axis=1).max()<1e-9:break
 d=norm(q-c[:,None],axis=-1)
 return c,d.mean(1),d-d.mean(1)[:,None],norm(step,axis=1)
def fit(q):
 y=q[:,:,1];seed=np.stack([-12*y.mean(1),y[:,len(y[0])//2],np.zeros(len(q))],1)
 A=refine(q,seed);B=refine(q,np.zeros_like(seed))
 mask=(B[1]**2).sum(1)<(A[1]**2).sum(1)
 b,r,step,runs=[np.where(mask[:,None] if a.ndim==2 else mask,z,a) for a,z in zip(A,B)]
 h,rr,st,_=refine(q,b,True,18)
 # Signed residual is positive towards the left normal to the ordered course.
 return b,-r,h,-rr,step,runs,abs(A[0][:,0]-B[0][:,0]),st
def centre(b):
 k,h,a=b.T
 return [.5,0]+(h+1/np.where(abs(k)>1e-10,k,np.nan))[:,None]*np.stack([-np.sin(a),np.cos(a)],1)
def tls(q):
 mid=q.mean(1);m=q-mid[:,None];u=np.linalg.eigh(m.transpose(0,2,1)@m)[1][:,:,0]
 return mid,u,(m*u[:,None]).sum(2)
def asym(y):
 n=y.shape[1]-1;return y[:,round(n*.125):round(n*.375)+1].mean(1)-y[:,round(n*.625):round(n*.875)+1].mean(1)
def curvature(q,win=9):
 x=savgol_filter(q,win,3,axis=1);d=np.gradient(x,axis=1)
 phi=np.unwrap(np.arctan2(d[:,:,1],d[:,:,0]),axis=1)
 return np.gradient(phi,axis=1)/np.maximum(1e-8,norm(d,axis=2)),phi
def uncertainty(q,b,chord,seed):
 rng=np.random.default_rng(seed);K=[]
 # Smooth point noise on 9 control sites plus independent localisation error.
 for j in range(32):
    e=rng.standard_normal((len(q),9,2));noise=CubicSpline(np.linspace(0,1,9),e,axis=1)(np.linspace(0,1,41))
    inp=q+(noise+.25*rng.normal(size=q.shape))*.003/chord[:,None,None]
    K.append(refine(inp,b,it=4)[0][:,0])
 return np.quantile(K,[.05,.95],axis=0),np.std(K,axis=0)
def measure(q,ch,le,width,seed):
 y=q[:,:,1];bend=np.max(abs(y),1);n=len(y);t=np.linspace(0,1,41)
 b,r,h,hr,step,runs,gap,rs=fit(q);k=b[:,0];ab=abs(k);cen=centre(b)
 C,rad,alg=algebra(q);G,gr,geo,gs=direct(q,C)
 mid,normal,line=tls(q);L=le/ch
 def rms(x):return np.sqrt((x*x).mean(1))
 def cov(c):
    v=q-c[:,None];return np.degrees(np.ptp(np.unwrap(np.arctan2(v[:,:,1],v[:,:,0]),axis=1),axis=1))
 coverage=np.where(ab>1e-9,cov(cen),0)
 (lo,hi),sd=uncertainty(q,b,ch,seed)
 err=rms(r)/L
 stable=(step<1e-5)&(gap<1e-4)&np.isfinite(err)
 ok=(coverage>=30)&(bend>=.025)&(err<=.025)&stable&(lo*hi>0)&((hi-lo)<.5*ab)
 curvature_W=k/ch;radius=1/np.maximum(ab,1e-14);R=np.where(ok,radius,np.nan)
 desc=dict(k_chord=k,k_width=curvature_W,k_abs=abs(curvature_W),coverage=coverage,bend=bend,err=err,r_chord=R,r_width=R*ch,r_px=R*ch*width,r_model_chord=np.where(ab>1e-8,radius,np.nan),k05=lo,k95=hi,k_sd=sd,stable=stable,identifiable=ok,r05=ch/np.maximum(abs(lo),abs(hi)),r95=ch/np.maximum(1e-12,np.minimum(abs(lo),abs(hi))),step=step,iterations=runs,start_difference=gap,geometric_step=gs,robust_step=rs,robust_k=h[:,0],centre_u=np.where(ok,cen[:,0],np.nan),centre_v=np.where(ok,cen[:,1],np.nan),line_rms=rms(line)/L,skew=asym(y),scaled_skew=asym(y)/np.maximum(bend,1e-12),gain=1-rms(r)/np.maximum(rms(line),1e-13))
 for key in ['r05','r95']:desc[key][~ok]=np.nan
 for name,res,c,ra in [('alg',alg,C,rad),('direct',geo,G,gr),('signed',r,cen,radius),('robust',hr,centre(h),1/np.maximum(abs(h[:,0]),1e-13)),('line',line,mid,None)]:
    desc.update({name+'_'+key:val for key,val in dict(rms_chord=rms(res),rms_length=rms(res)/L,rms_px=rms(res)*ch*width,median_abs=np.median(abs(res),1),max_abs=abs(res).max(1),line_ratio=rms(res)/np.maximum(rms(line),1e-12),u=c[:,0],v=c[:,1]).items()})
    if ra is not None:
        for key,val in dict(radius=ra,width=ra*ch,px=ra*ch*width,coverage=cov(c),absolute_k=1/ra).items():desc[name+'_'+key]=val
 for trim in [2,4,6]:
    u=q[:,trim:-trim];f=refine(u,b,it=8)[0];z=frame(u)[0]
    desc['trim_k'+str(trim)]=f[:,0];desc['trim_skew'+str(trim)]=asym(CubicSpline(np.linspace(0,1,len(u[0])),z,axis=1)(t)[:,:,1])
 for m in [101,201]:
    v=CubicSpline(t,q,axis=1)(np.linspace(0,1,m));cum=np.c_[np.zeros(n),np.cumsum(norm(np.diff(v,axis=1),axis=2),axis=1)]
    yy=np.stack([np.interp(np.linspace(0,s[-1],m),s,yy) for s,yy in zip(cum,v[:,:,1])])
    desc['skew'+str(m)]=asym(yy);desc['scaled'+str(m)]=asym(yy)/np.maximum(abs(yy).max(1),1e-12)
 sym=(y+y[:,::-1])/2;anti=y-sym
 local,phi=curvature(q);a=abs(local);peak=a.argmax(1);weight=a/np.maximum(a.sum(1,keepdims=True),1e-12)
 count=np.sum(np.diff(np.sign(local),axis=1)!=0,axis=1)
 desc.update(centroid=weight@t,early_late=(a[:,:20].mean(1)-a[:,21:].mean(1))*L/2,peak=peak/40,peak_k=a.max(1)/ch,reflection=rms(y-y[:,::-1]),residual_asym=asym(r),sym_energy=np.trapezoid(sym**2,t,axis=1),anti_energy=np.trapezoid(anti**2,t,axis=1),terminal=local[:,-5:].mean(1),inflections=count,orientation_tangent=phi[:,0],peak_13=abs(curvature(q,13)[0]).argmax(1)/40)
 coeff=dct(r,axis=1,norm='ortho')
 for name,l,u in [('systematic',0,6),('intermediate',6,13),('fine',13,41)]:desc[name]=norm(coeff[:,l:u],axis=1)/np.sqrt(41)/L
 for j in [5,15,25,35]:desc['resid'+str(j)]=r[:,j]
 straight=(ab<.2)&(rms(line)/L<.012);flip=(np.quantile(local,.25,axis=1)<-.3)&(np.quantile(local,.75,axis=1)>.3)
 desc['shape']=np.select([straight,err>.025,ok,ab<.52],['near straight','systematic departure','identifiable arc','shallow uncertain'],default='uncertain radius')
 desc['inflected_proxy']=flip;desc['irregular_proxy']=desc['fine']>.002;desc['angular_proxy']=np.max(abs(np.diff(phi,axis=1)),1)>.19
 return pd.DataFrame(desc),dict(residual=r,curvature=local,angle=phi,sym=sym,anti=anti)
