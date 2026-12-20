import numpy as np
import cv2
from scipy.optimize import least_squares
from scipy.interpolate import CubicSpline
from scipy.signal import savgol_filter

def circle(p):
    o=p.mean(0)
    q=p-o
    c,_,rank,_=np.linalg.lstsq(np.c_[2*q,np.ones(len(p))],(q*q).sum(1),rcond=None)
    if rank<3: raise ValueError('Straight trace')
    d=lambda a: np.linalg.norm(q-a[:2],axis=1)
    result=least_squares(lambda a:d(a)-a[2], [*c[:2],np.median(d(c))],loss='soft_l1',f_scale=2,max_nfev=150)
    x,y,r=result.x
    if not result.success or r<=0 or r>1e6: raise ValueError('Unbounded radius')
    return np.array([x+o[0],y+o[1],r])

def measure(a,noise=2):
    p=np.asarray(a['p'],float)
    k=a['k']
    t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    p,t=p[np.r_[True,np.diff(t)>0]],np.unique(t)
    m={'length':float(t[-1])}
    if len(p)<2:return dict(x=p[0,0],y=p[0,1])
    if k=='Angle' and len(p)==3:
        u,v=p[[0,2]]-p[1]
        m['angle']=np.degrees(np.arccos(np.clip(u@v/np.linalg.norm(u)/np.linalg.norm(v),-1,1)))
    if k=='Ellipse':
        if len(p)==2:
            x,y=p.mean(0)
            w,h=abs(p[1]-p[0])
            ang=0
        elif len(p)>=5:
            (x,y),(w,h),ang=cv2.fitEllipse(p.astype('float32'))
        else:return m
        return dict(ellipse=[x,y,w/2,h/2,ang],area=np.pi*w*h/4,major=max(w,h),minor=min(w,h))
    if len(p)>=3:
        z=np.linspace(0,t[-1],33)
        s=CubicSpline(t,p)(z)
        v,b=[savgol_filter(s,9,3,deriv=i,axis=0) for i in [1,2]]
        cur=abs(v[:,0]*b[:,1]-v[:,1]*b[:,0])/np.maximum(np.linalg.norm(v,axis=1),1e-6)**3
        m.update(profile=cur.tolist(),localMean=cur.mean(),localSD=cur.std())
        if k in ['Spline','Parabola','Sine']:
            if k=='Spline': fit=CubicSpline(t,p)(np.linspace(0,t[-1],150))
            else:
                U=np.linalg.svd(p-p.mean(0),full_matrices=False)[2]
                x,y=((p-p.mean(0))@U.T).T
                xx=np.linspace(min(x),max(x),150)
                if k=='Parabola': yy=np.polyval(np.polyfit(x,y,2),xx)
                else:
                    def basis(x,f):return np.c_[np.sin(x*f),np.cos(x*f),np.ones(len(x))]
                    def solve(f):return np.linalg.lstsq(basis(x,f),y,rcond=None)[0]
                    f=min(np.linspace(.5,5,120)*2*np.pi/np.ptp(x),key=lambda f: np.linalg.norm(basis(x,f)@solve(f)-y))
                    yy=basis(xx,f)@solve(f)
                fit=np.c_[xx,yy]@U+p.mean(0)
            m.update(path=fit.tolist(),fitLength=np.linalg.norm(np.diff(fit,axis=0),axis=1).sum())
    if k not in ['Circle','Arc','Life','Heart','Head','Candidate']:return m
    if k=='Circle':
        x,y=p[0]
        r=t[-1]
    elif len(p)>=3:
        try:x,y,r=circle(p)
        except ValueError:return dict(m,unstable=True)
        theta=np.unwrap(np.arctan2(p[:,1]-y,p[:,0]-x))
        span=np.ptp(theta)
        rng=np.random.default_rng(42)
        rr=[]
        for _ in range(32):
            try:rr.append(circle(p+rng.normal(0,noise,p.shape))[2])
            except ValueError:pass
        sd=np.std(rr) if rr else r
        m.update(coverage=np.degrees(span),arc=r*span,rmse=np.sqrt(np.mean((np.hypot(p[:,0]-x,p[:,1]-y)-r)**2)),radiusSD=sd,sensitivity=100*sd/r,unstable=bool(span<.7 or sd>.2*r or len(rr)<30 or len(p)<5))
    else:return m
    return dict(m,cx=x,cy=y,radius=r,area=np.pi*r*r,curvature=1/r)
