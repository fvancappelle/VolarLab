from r7run import *
from scipy.interpolate import CubicSpline
from scipy.integrate import cumulative_trapezoid
def zz(p):return p[...,0]+1j*p[...,1]
def xy(z):return np.stack([z.real,z.imag],-1)
def similar(z,p,mask):
 a=z[:,mask];b=p[:,mask];am=a.mean(1,keepdims=True);bm=b.mean(1,keepdims=True)
 u=a-am;coef=(u.conj()*(b-bm)).sum(1,keepdims=True)/np.maximum(1e-14,(abs(u)**2).sum(1,keepdims=True))
 return bm+coef*(z-am)
def model(p,mask,refs):
 # p is in palm units. Unobserved coordinates are NaN.
 x=np.linspace(0,1,p.shape[1]);t=x[mask];v=p[:,mask];Y={};n=len(p)
 def lin(A):return v@(A@np.linalg.pinv(A[mask])).T
 def poly(j):return lin(np.vander(x,j+1))
 Y[0]=poly(1)
 if mask[0] and mask[-1]:Y[1]=p[:,0,None]+(p[:,-1]-p[:,0])[:,None]*x
 # Profile out translation, tangent and arc length using complex least squares.
 def arc_basis(k):
    z=k[:,None]*x/2
    return (np.sinc(z/np.pi)*x)*np.exp(1j*z)
 def fitcurve(F,k,steps):
    for j in range(steps):
        a=similar(F(k),p,mask)[:,mask]
        J=np.stack([(similar(F(k+e),p,mask)[:,mask]-a)/1e-5 for e in np.eye(k.shape[1])*1e-5],2)
        W=J.conj().transpose(0,2,1)
        d=np.linalg.solve((W@J).real+np.eye(k.shape[1])*1e-10,(W@(v-a)[:,:,None]).real)[:,:,0]
        k+=d.clip(-1.5,1.5);k[:,0]=k[:,0].clip(-5,5)
    return similar(F(k),p,mask)
 k=np.zeros((n,1));Y[2]=fitcurve(lambda b:arc_basis(b[:,0]),k,6)
 # Elliptical harmonic regression. Two nonorthogonal axes plus an angular sweep.
 best=np.full(n,np.inf);Y[3]=np.zeros_like(p)
 for w in np.linspace(.1,4,24):
    pred=lin(np.stack([np.ones_like(x),np.cos(w*x),np.sin(w*x)],1))
    e=np.mean(abs(pred[:,mask]-v)**2,1);u=e<best;best[u]=e[u];Y[3][u]=pred[u]
 Y[4]=poly(2);Y[5]=poly(3)
 def clot(b):
    h=b[:,0,None]+b[:,1,None]*(x-.5)
    # composite midpoint integral of phase with affine curvature
    s=(x[1:]+x[:-1])/2
    return np.c_[np.zeros(n),np.cumsum(np.exp(1j*(b[:,0,None]*s+.5*b[:,1,None]*(s*s-s))),1)/40]
 Y[6]=fitcurve(clot,np.c_[k,np.zeros(n)],4)
 base,uni,*fam=refs
 def adjust(u,second=False):
    a=similar(u,p,mask);param=np.zeros((n,2 if second else 1))
    # Fit bending amplitude and optional antisymmetric mode against visible coordinates.
    def gen(b):
        return x+(u-x)*(1+b[:,0,None])+(1j*b[:,1,None]*x*(1-x)*(x-.5) if second else 0)
    return fitcurve(gen,param,3)
 Y[7]=similar(base,p,mask);Y[8]=adjust(base);Y[9]=similar(uni,p,mask);Y[10]=adjust(uni);Y[11]=adjust(base,True)
 Y[12]=CubicSpline(t,v,axis=1)(x)
 # piecewise path with linear boundary continuation
 j=np.searchsorted(t,x).clip(1,len(t)-1)
 Y[13]=v[:,j-1]+(v[:,j]-v[:,j-1])*(x-t[j-1])/(t[j]-t[j-1])
 a=np.stack([similar(u,p,mask) for u in fam],1)
 Y[14]=a[np.arange(n),np.argmin(np.mean(abs(a[:,:,mask]-v[:,None,:])**2,2),1)]
 return Y
def ref(t,q,split):
 a=np.zeros((5,len(t),41),complex)
 for ds,g in t.groupby('dataset'):
    if split=='external' and ds=='THU':continue
    for fold in ([None] if split=='external' else range(5)):
        train=t[(t.dataset!=ds)&(t.dataset!='THU')] if fold is None else g[g.fold!=fold]
        test=g if fold is None else g[g.fold==fold]
        assert not set(test.person)&set(train.person)
        means=[]
        for cr,u in train.groupby('crease'):
            Z=np.stack([q[b.index].mean(0) for _,b in u.groupby('person')])
            m=Z.mean(0);means.append(m)
            ix=test[test.crease==cr].index;a[0,ix]=m
            for j,ids in enumerate(np.array_split(np.argsort(asym(Z.imag)),3)):a[2+j,ix]=Z[ids].mean(0)
        a[1,test.index]=np.mean(means,0)
 return a
def metrics(Y,p,mask):
 ix=np.where(~mask)[0];allres=np.full((len(p),15,4),np.nan,dtype='f')
 t=p[:,ix];tan=np.gradient(p,axis=1)[:,ix];tan/=np.maximum(abs(tan),1e-12)
 for m,y in Y.items():
    delta=y[:,ix]-t
    # Euclidean projection onto predicted polyline inside missing block plus boundary anchors
    z=y[:,max(0,ix[0]-1):ix[-1]+2];u=z[:,None,:-1];d=np.diff(z,axis=1)[:,None,:]
    diff=t[:,:,None]-u;w=((diff*d.conj()).real/np.maximum(abs(d)**2,1e-14)).clip(0,1)
    r=u+w*d-t[:,:,None];e=np.take_along_axis(r,abs(r).argmin(2)[:,:,None],axis=2)[:,:,0]
    allres[:,m]=np.stack([np.sqrt(np.mean(abs(delta)**2,1)),np.mean((delta*tan.conj()).imag,1),np.sqrt(np.mean(abs(e)**2,1)),np.mean((e*tan.conj()).imag,1)],1)
 return allres
def raw_inputs(t):
 from rl6base import conn,unpack
 c=conn();raw={}
 for i,m in c.execute('select id,meta from frames where frame is not null'):
    for cr,pts,method,*z in unpack(m)['paths']:
        p=np.array(pts)/124
        if cr=='Heart':p=p[::-1]
        raw.setdefault((i,cr,method),p)
 return [raw[r.image,r.crease,r.method] for r in t.itertuples()]
def windows(kind,pct):
 n=int(round(pct*.4))
 if kind=='oracle':return [10,20,30] if pct==20 else [20]
 return {'internal':[12,20,28],'start':[0],'end':[40],'both':[0]}[kind]
def maskof(kind,pct,center):
 n=int(round(pct*.4));m=np.ones(41,bool)
 if kind=='start':m[:n]=False
 elif kind=='end':m[-n:]=False
 elif kind=='both':m[:n//2]=False;m[-n//2:]=False
 else:m[center-n//2:center+n//2]=False
 return m
def ordinal(raw):
 # Linear interpolation of recorded vertex index. No distances used to select samples.
 return np.array([np.interp(np.linspace(0,len(p)-1,41),np.arange(len(p)),zz(p)) for p in raw])
def visible(raw,m):
 # Drop any visible-grid support point whose interpolation touches a vertex in the withheld interval.
 out=ordinal(raw);x=np.arange(41);u=x[~m]
 for n,ids in rawgroups(raw).items():
    s=x*(n-1)/40;w=np.interp(np.arange(n)*40/(n-1),x,m.astype(float))<.5
    ok=np.where(~w)[0];ix=np.searchsorted(ok,s).clip(1,len(ok)-1)
    l,r=ok[ix-1],ok[ix];a=np.stack([zz(raw[i]) for i in ids])
    out[ids]=a[:,l]+(a[:,r]-a[:,l])*(s-l)/(r-l)
 out[:,~m]=np.nan
 return out
def rawgroups(raw):
 d={}
 for j,p in enumerate(raw):d.setdefault(len(p),[]).append(j)
 return d
