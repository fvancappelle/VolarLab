import numpy as np, cv2
from scipy.interpolate import make_smoothing_spline
from scipy.optimize import least_squares
def models(a):
 # pre-specified regularization parameter fixed across images, no tuning on held-out points
 s=np.linspace(0,1,41);res=[]
 for start in [6,17,28]:
    val=np.arange(start,start+7);train=np.delete(np.arange(41),val);b=a[train];v=a[val]
    err={}
    def score(p):return np.sqrt(np.mean(np.sum((p-v)**2,axis=1)))
    err['chord']=score(a[0]+s[val,None]*(a[-1]-a[0]))
    try:
        cx,cy,c0=np.linalg.lstsq(np.c_[2*b,np.ones(len(b))],(b*b).sum(1),rcond=None)[0]
        def fun(c):
            r=np.linalg.norm(b-c,axis=1);return r-r.mean()
        fit=least_squares(fun,[cx,cy],max_nfev=100)
        if fit.success and np.linalg.norm(fit.x)<50:err['circle']=np.sqrt(np.mean((np.linalg.norm(v-fit.x,axis=1)-np.linalg.norm(b-fit.x,axis=1).mean())**2))
    except Exception:pass
    try:
        (x,y),(w,h),ang=cv2.fitEllipseDirect(b.astype('f'))
        if min(w,h)>.015 and max(w,h)<50:
            z=np.deg2rad(ang);R=np.array([[np.cos(z),np.sin(z)],[-np.sin(z),np.cos(z)]])
            u=(v-[x,y])@R.T
            # nearest distance to dense elliptical curve with sub-grid refinement
            grid=np.linspace(0,2*np.pi,720,endpoint=False);r=np.array([w,h])/2
            g=np.c_[np.cos(grid),np.sin(grid)]*r
            vals=grid[((u[:,None]-g)**2).sum(2).argmin(1)]
            for j in range(5):
                p=np.c_[np.cos(vals),np.sin(vals)]*r;d=np.c_[-np.sin(vals),np.cos(vals)]*r
                vals-=np.clip(((p-u)*d).sum(1)/np.maximum(.0000001,(d*d-(p-u)*p).sum(1)),-.01,.01)
            err['ellipse']=np.sqrt(np.mean(np.sum((u-np.c_[np.cos(vals),np.sin(vals)]*r)**2,axis=1)))
    except Exception:pass
    try:
        curve=make_smoothing_spline(s[train],b,lam=.00001,axis=0)
        # closest point on fitted spline constrained to interval bracketed by training samples
        g=curve(np.linspace(s[start-1],s[start+7],801))
        err['spline']=np.sqrt(np.mean(((v[:,None]-g)**2).sum(2).min(1)))
    except Exception:pass
    # chord scored by orthogonal distance to finite segment
    u=a[-1]-a[0];err['chord']=score(a[0]+np.clip((v-a[0])@u/(u@u),0,1)[:,None]*u)
    res.append(dict(start=start,**err))
 return res
