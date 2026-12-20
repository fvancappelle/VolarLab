from r7predict import *
import cv2
def unit():
 angles=np.deg2rad(np.arange(1,181));s=np.linspace(0,1,41)
 p=arc(s,-angles/2,angles,np.zeros((len(angles),2)))
 q,ch,_=frame(p);b,r,*_=fit(q)
 assert abs(b[:,0]/ch-angles).max()<1e-8 and abs(r).max()<1e-8
 for sign in [1,-1]:
    A=np.array([[.6,.8],[-.8,.6]])*np.array([sign,1])
    v=frame(p@A*7+[8,-11])[0]
    assert np.max(abs(fit(v)[0][:,0]-b[:,0]*sign))<1e-8
 assert np.max(abs(asym(q[:,:,1])))<1e-12
 assert np.max(abs(arc(s,0.,0.,np.zeros(2))[:,0]-s))<1e-12
 for pct in [10,20,30,40]:
    m=maskof('internal',pct,20);observed=zz(q);observed[:,~m]=np.nan
    pred=model(observed,m,np.tile(zz(q),(5,1,1)))[2]
    assert np.max(abs(pred-zz(q)))<1e-7
    a=[t.copy() for t in p[:3]];before=visible(a,m)
    for t in a:t[~m]=1e6
    assert np.allclose(before,visible(a,m),equal_nan=True)
 print('Analytic circle, sign, scale, mirror, prediction and hidden-coordinate tests passed')
def validate():
 rng=np.random.default_rng(S);rows=[];ex={};m=maskof('internal',20,20)
 for n in [21,41,101]:
    for density in [1,1.6]:
        x=np.linspace(0,1,n)**density
        curves={f'arc_{a}':arc(x,-np.deg2rad(a)/2,np.deg2rad(a),np.zeros(2)) for a in [0,.01,1,5,10,20,30,45,60,90,120,160,180]}
        curves.update(ellipse=np.stack([.5-.5*np.cos(x*np.pi),.19*np.sin(x*np.pi)],1),clothoid=xy(cumulative_trapezoid(np.exp(1j*2*x*x),x,initial=0)))
        for k,y in dict(parabola=.55*x*(1-x),asym=.18*np.sin(np.pi*x)*(1.5-x),S=.06*np.sin(2*np.pi*x),piece=.31*abs(x-.5),local=.12*np.sin(np.pi*x)+.07*np.exp(-((x-.3)/.045)**2)).items():curves[k]=np.stack([x,y],1)
        for k,P in curves.items():
            if n==41 and density==1:ex[k]=P
            true=float(k[4:])*np.pi/180 if k.startswith('arc_') else np.nan
            for noise in [0,.003,.01]:
                a=P+rng.normal(0,noise,(32,n,2))
                a[:,[0,-1]]+=rng.normal(0,noise,(32,2,2))
                c=np.c_[np.zeros(32),np.cumsum(norm(np.diff(a,axis=1),axis=2),axis=1)]
                z=np.stack([np.stack([np.interp(np.linspace(0,s[-1],41),s,y) for y in u.T],1) for u,s in zip(a,c)])
                q,ch,_=frame(z);b,r,*_=fit(q);K=b[:,0]/ch;e=np.sqrt((r*r).mean(1))*ch/c[:,-1];p=zz(q);p[:,~m]=np.nan
                zpred=model(p,m,np.tile(np.linspace(0,1,41)+0j,(5,len(q),1)))[2]
                error=abs(zpred[:,~m]-zz(q)[:,~m]).mean()
                flag=e>.025;iden=abs(b[:,0])>.52
                rows.append(dict(curve=k,points=n,density=density,noise=noise,n=len(q),k_bias=np.median(K)-true,k025=np.quantile(K,.025),k975=np.quantile(K,.975),r_bias=np.median(1/np.maximum(abs(K),1e-12))-1/true if true>0 else np.nan,median_rms=np.median(e),over_025=flag.mean(),over_01=(e>.01).mean(),over_005=(e>.005).mean(),angular_pass=iden.mean(),masked_error=error))
 E.mkdir(exist_ok=True,parents=True);pd.DataFrame(rows).to_csv(E/'synthetic_validation.csv',index=False)
 np.savez(E/'demo.npz',**ex)

if __name__=='__main__':unit()
