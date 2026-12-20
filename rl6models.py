from rl6export import *
from scipy.stats import spearmanr,pearsonr,false_discovery_control
from scipy.interpolate import CubicSpline
from sklearn.mixture import GaussianMixture
from sklearn.covariance import LedoitWolf
from scipy.spatial.distance import cdist
rng=np.random.default_rng(6041)
def fold(p):return int(hashlib.sha256(str(p).encode()).hexdigest()[:8],16)%5
def individual(g,a):
 return np.stack([a[s.index].mean(0) for _,s in g.groupby('person')])
def profiles(g,vals,cols):
 out=[]
 for j in range(5):
    train=g[g.fold!=j].groupby('person')[cols].mean().dropna()
    ix=g[g.fold==j].dropna(subset=cols)
    if len(train)<10 or ix.empty:continue
    a=train.to_numpy();b=ix[cols].to_numpy();mid=np.median(a,0);mad=np.median(abs(a-mid),0)*1.4826
    sd=a.std(0);scale=np.where(mad>1e-8,mad,np.maximum(sd,1e-6));model=LedoitWolf().fit((a-mid)/scale)
    z=pd.DataFrame(dict(image=ix.image,person=ix.person,dataset=ix.dataset,distance=np.sqrt(model.mahalanobis((b-mid)/scale)),training_people=len(train)))
    for k,name in enumerate(cols):
        z[name+'_mean_delta']=b[:,k]-a[:,k].mean();z[name+'_median_delta']=b[:,k]-mid[k]
        z[name+'_z']=(b[:,k]-mid[k])/scale[k]
        s=np.sort(a[:,k]);z[name+'_pct']=50*(np.searchsorted(s,b[:,k])+np.searchsorted(s,b[:,k],'right'))/len(s)
    out.append(z)
 return out
def atlas(v,t,p,q,k):
 refs=[];fp=[];deviations=[];columns=['minor','junction_density','gaps_loose','entropy','largest','endpoints']
 for ds,g in v.groupby('dataset'):
    for by in ['all','gender','quality']:
        for name,f in ([(ds,g)] if by=='all' else g.groupby(by)):
            if f.person.nunique()<25:continue
            for z in profiles(f,None,columns):deviations.append(z.assign(stratum=by,reference=name))
 if deviations:pd.concat(deviations).to_csv(E/'deviations.csv',index=False)
 dev=[];bands={}
 for (ds,cr),g in t.groupby(['dataset','crease']):
    mat=individual(g,q);y=mat[:,:,1];n=len(mat)
    if n<6:continue
    mean=y.mean(0);u,s,vt=np.linalg.svd(y-mean,full_matrices=False)
    share=np.cumsum(s*s)/sum(s*s);f=u[:,:min(3,n-1)]*s[:3]
    boot=np.array([rng.choice(y,len(y),replace=True).mean(0) for _ in range(250)])
    bic=[];model=None
    if n>=40:
        for j in [1,2,3]:
            mo=GaussianMixture(j,random_state=6041,n_init=3).fit(f);bic.append(mo.bic(f))
    fp.append(dict(dataset=ds,crease=cr,n=n,**{'pc'+str(z):1+np.searchsorted(share,z/100) for z in (80,90,95,99)},bend_corr=spearmanr(u[:,0],np.max(abs(y),1)).statistic,bic=str(bic),best=1+int(np.argmin(bic)) if bic else None))
    bands[ds+'_'+cr]=dict(mean=mean.tolist(),ci=np.quantile(boot,[.025,.975],axis=0).tolist(),pc=(vt[:3]*s[:3,None]/np.sqrt(n-1)).tolist())
    for by in ['all','gender','side','complex','quality','age_bin']:
        for name,h in ([(ds,g)] if by=='all' else g.groupby(by)):
            if h.person.nunique()<6:continue
            A=individual(h,p);idx=h.index;mu=A.mean(0);medoid=h.loc[idx[np.argmin(np.linalg.norm(p[idx]-mu,axis=(1,2)))],'image']
            refs.append(dict(dataset=ds,crease=cr,by=by,group=str(name),n=len(A),mean=mu.tolist(),median=np.median(A,0).tolist(),medoid=medoid,sd=A.std(0).tolist(),shape=individual(h,q).mean(0).tolist()))
    for j in range(5):
        h=g[g.fold!=j];test=g[g.fold==j];ix=test.index
        if test.empty or h.person.nunique()<5:continue
        X=individual(h,p);M=X.mean(0);Q=individual(h,q).mean(0);diff=np.linalg.norm(p[ix]-M,axis=2);err=np.linalg.norm(q[ix]-Q,axis=2)
        for ii,l in enumerate(ix):
            dev.append(dict(index=l,image=t.loc[l,'image'],crease=cr,dataset=ds,shape_rmse=np.sqrt((err[ii]**2).mean()),spatial_max=diff[ii].max(),spatial_mean=diff[ii].mean(),position=np.linalg.norm(p[l].mean(0)-M.mean(0)),local=json.dumps(diff[ii].round(5).tolist()),template=json.dumps(M.round(5).tolist())))
 (E/'atlas.json').write_text(json.dumps(refs));(E/'components.json').write_text(json.dumps(bands))
 pd.DataFrame(fp).to_csv(E/'fpca.csv',index=False);pd.DataFrame(dev).to_csv(E/'shape_deviations.csv',index=False)
def score(y,fixed,universal,families):
 x=np.linspace(0,1,y.shape[1]);out=defaultdict(list)
 for center in (10,20,30):
    mask=abs(np.arange(len(x))-center)<4;a=x[~mask];b=x[mask]
    vis=y[:,~mask];target=y[:,mask]
    def err(name,pred):out[name].append(np.sqrt(np.mean((target-pred)**2,axis=1)))
    err('M0',0);err('M4',fixed[mask]);err('M6',universal[mask])
    for name,m in [('M5',fixed),('M7',universal)]:
        amp=(vis@m[~mask])/max(1e-12,m[~mask]@m[~mask]);err(name,amp[:,None]*m[mask])
    for n,name in [(2,'M3q'),(3,'M3c')]:
        err(name,vis@np.linalg.pinv(np.vander(a,n+1)).T@np.vander(b,n+1).T)
    cen=((vis*(a*a-a+vis**2)).sum(1))/(2*(vis**2).sum(1)+1e-12)
    pred=np.sign(cen[:,None])*(abs(cen[:,None])-np.sqrt(cen[:,None]**2+b-b*b))
    err('M1',pred)
    err('M9',CubicSpline(a,vis,axis=1)(b))
    err('M10',np.stack([np.interp(b,a,row) for row in vis]))
    pick=np.argmin(cdist(vis,families[:,~mask]),axis=1);err('M8',families[pick][:,mask])
    # Axis-aligned ellipse with endpoints at x=0,1 and centre x=.5. Choose aspect using visible points only.
    scale=np.linspace(.5,4,22)[:,None];basis=np.sqrt(scale**2-(x-.5)**2)-np.sqrt(scale**2-.25)
    amp=vis@basis[:,~mask].T/np.sum(basis[:,~mask]**2,axis=1)
    pick=np.argmax(amp**2*np.sum(basis[:,~mask]**2,axis=1),axis=1);err('M2',basis[pick][:,mask]*amp[np.arange(len(y)),pick,None])
 return {name:np.mean(v,0) for name,v in out.items()}
def prediction(t,q):
 out=[]
 for (ds,cr),g in t.groupby(['dataset','crease']):
    for j in range(6):
        if j==5 and ds=='THU':continue
        test=g if j==5 else g[g.fold==j]
        train=t[(t.dataset!=ds)&(t.dataset!='THU')] if j==5 else t[(t.dataset==ds)&(t.fold!=j)]
        if test.empty or train[train.crease==cr].person.nunique()<5:continue
        assert set(test.person).isdisjoint(train.person)
        mean={};families=None
        for k,b in train.groupby('crease'):
            Y=individual(b,q)[:,:,1];mean[k]=Y.mean(0)
            if k==cr:
                pc=np.linalg.svd(Y-mean[k],full_matrices=False)[2][0]
                groups=np.array_split(np.argsort(Y@pc),3)
                families=np.stack([Y[ix].mean(0) for ix in groups])
        errors=score(q[test.index,:,1],mean[cr],np.mean(list(mean.values()),0),families)
        out.append(test[['image','person','dataset','crease','complex','legacy_pass','method','quality','minor','near_junctions','note']].assign(index_rms=test.rms/test.length,test='external' if j==5 else 'heldout',**errors))
 d=pd.concat(out);d.to_csv(E/'prediction.csv',index_label='index')
 sums=[]
 for (ds,cr,split),g in d.groupby(['dataset','crease','test']):
    for label,b in [('all',g),('strict_proxy',g[g.legacy_pass&~g.complex&(g.near_junctions==0)]),('complex',g[g.complex]),('noncircle',g[g['index_rms']>.025]),('near_junction',g[g.near_junctions>0]),('faint_proxy',g[g.note.fillna('').str.contains('uncertain|faint')]),('high_quality',g[g.quality=='high'])]:
        if b.empty:continue
        x=b.groupby('person')[[n for n in b.columns if n.startswith('M')]].mean()
        dif=x.M4-x.M0;bs=np.mean(rng.choice(dif.to_numpy(),(1000,len(x))),1)
        sums.append(dict(dataset=ds,crease=cr,test=split,subset=label,n=len(x),delta=dif.mean(),lo=np.quantile(bs,.025),hi=np.quantile(bs,.975),**x.mean().to_dict()))
 pd.DataFrame(sums).to_csv(E/'prediction_summary.csv',index=False)
def data():
 v=pd.read_csv(E/'images.csv',low_memory=False);v=v[v.reason.isna()].copy();v=v.drop_duplicates('sha').copy();v['complex']=v.junctions>=v.groupby('dataset').junctions.transform(lambda x:x.quantile(.75));v['fold']=v.person.map(fold)
 v['quality']=np.where(v.sharpness>=v.groupby('dataset').sharpness.transform('median'),'high','low')
 t=pd.read_csv(E/'creases.csv',low_memory=False);t=t[t.image.isin(v.image)].copy();t['complex']=(t.near_junctions>=2)|t.note.fillna('').str.contains('interrup|broken|fork|branch');t['fold']=t.person.map(fold)
 t['age_bin']=pd.cut(t.age,[0,19,23,29,39,100]);t['quality']=t.image.map(v.set_index('image').quality)
 a=np.load(E/'paths.npz');return v,t,a['p'],a['q'],a['k']
if __name__=='__main__':
 v,t,p,q,k=data()
 if 'predict' not in sys.argv:
    atlas(v,t,p,q,k)
    assert (E/'deviations.csv').exists() and np.isfinite(q).all()
 if 'atlas' not in sys.argv:prediction(t,q)
