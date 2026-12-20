from rl6models import *
from scipy.stats import wilcoxon
def save(name,rows):
 a=pd.DataFrame(rows)
 if 'p' in a:
    idx=a.p.notna()
    if idx.any():a.loc[idx,'bh']=false_discovery_control(a.p[idx])
 a.to_csv(E/(name+'.csv'),index=False)
def pairs(v,t):
 cols=['length','minor','minor_count','junction_density','endpoints','components','largest','cycles','gaps_loose','entropy','parallelism','contrast','sharpness','thenar','hypothenar','central','distal','proximal']
 v=v.copy()
 for cr,g in t.groupby('crease'):
    for name in ['radius','bend','chord','length','dx','dy','cx','cy','orientation','abs_k','near_junctions','tortuosity']:
        col=cr+'_'+name;cols.append(col);v[col]=v.image.map(g.groupby('image')[name].median())
 ids=['dataset','person','hand','side'];h=v.groupby(ids)[cols].mean().reset_index()
 for name,key in [('hands',ids),('participants',ids[:2])]:
    b=v.groupby(key)[cols].agg(['mean','median','std','count']);b.columns=['_'.join(u) for u in b.columns];b.to_csv(E/(name+'.csv'))
 out=[];direction=[]
 for ds,w in v.groupby('dataset'):
    if ds=='HaGRID':continue
    hands=h[h.dataset==ds];keys=hands[ids].set_index('hand')
    left=hands[hands.side=='left'].set_index('person');right=hands[hands.side=='right'].set_index('person')
    assert left.index.is_unique and right.index.is_unique
    for col in cols:
        data=w.dropna(subset=[col]).sort_values('image')
        a=data.groupby('hand')[col].agg(['first','last','size','var','mean']).join(keys)
        a=a[a['size']>=2].groupby('person').first()
        b=pd.concat([left[col],right[col]],axis=1,keys=['x','y']).dropna()
        d=data.groupby('person').agg(value=(col,'mean'),gender=('gender','first'),age=('age','first')).sort_values(['gender','age'])
        x=[];y=[]
        for _,s in d.groupby('gender',dropna=False):
            u=s.value.to_numpy();x.extend(u[:len(u)//2*2:2]);y.extend(u[1::2])
        for kind,X,Y in [('same',a['first'],a['last']),('bilateral',b.x,b.y),('unrelated',x,y)]:
            if len(X)<6 or not np.std(X)*np.std(Y)>0:continue
            u=np.array(X);z=np.array(Y);delta=u-z;n=len(u);se=delta.std(ddof=1)
            B=2*np.var((u+z)/2,ddof=1);A=n*delta.mean()**2/2;W=se**2/2
            icc=(B-W)/(B+W+2*(A-W)/n)
            r,p=pearsonr(u,z);rho=spearmanr(u,z).statistic
            draws=rng.integers(0,n,(500,n));U=u[draws];Z=z[draws];U-=U.mean(1,keepdims=True);Z-=Z.mean(1,keepdims=True)
            lo,hi=np.nanquantile((U*Z).sum(1)/np.maximum(1e-14,np.sqrt((U*U).sum(1)*(Z*Z).sum(1))),[.025,.975])
            out.append(dict(dataset=ds,feature=col,comparison=kind,n=n,icc=icc,r=r,r_lo=lo,r_hi=hi,rho=rho,p=p,mae=abs(delta).mean(),bias=delta.mean(),lower=delta.mean()-1.96*se,upper=delta.mean()+1.96*se,error_sd=se/np.sqrt(2),person_var=B/2,within_var=a['var'].mean()))
            if kind=='bilateral':
                for i,j in zip(b.index,delta):direction.append(dict(dataset=ds,person=i,feature=col,left_minus_right=j))
 save('bilateral',out);save('asymmetry',direction)
def synthetic(t,q):
 out=[];n=10000;x=np.linspace(0,1,41);harmonics=np.arange(1,9)[:,None]
 for cr,g in t[t.dataset!='THU'].groupby('crease'):
    train=g[g.fold!=0];test=g[g.fold==0]
    Y=individual(train,q)[:,:,1];ref=Y.mean(0);Z=individual(test,q)[:,:,1]
    obs=score(Z,ref,ref,ref[None,:]);d=obs['M0']-obs['M5']
    mat=Y[rng.integers(len(Y),size=n)]
    smooth=rng.normal(size=(n,8))@(np.sin(np.pi*x*harmonics)/harmonics**2)
    height=np.max(abs(mat),1)[:,None];A=rng.uniform(.01,.35,(n,1));c=(.25-A*A)/(2*A)
    for name,a in [('smooth',.1*smooth),('arcs',np.sqrt(c*c+x-x*x)-c),('bezier',rng.normal(0,.17,(n,2))@np.stack([3*x*(1-x)**2,3*x*x*(1-x)])),('bend',smooth*height/np.max(abs(smooth),1)[:,None]),('roughness',smooth*np.std(np.diff(mat,2),1)[:,None]/np.std(np.diff(smooth,2),1)[:,None]),('perturb',mat+.025*smooth)]:
        res=score(a,ref,ref,ref[None,:]);null=res['M0']-res['M5']
        out.append(dict(crease=cr,null=name,people=len(d),n=n,observed=d.mean(),expected=null.mean(),effect=d.mean()-null.mean(),null_fraction_above=np.mean(null.reshape(100,100).mean(1)>d.mean()),observed_M5=obs['M5'].mean(),null_M5=res['M5'].mean(),observed_M1=obs['M1'].mean(),null_M1=res['M1'].mean()))
 save('nulls',out)
def association(v,t,k):
 out=[];branch=[]
 dev=pd.read_csv(E/'shape_deviations.csv').set_index('index')
 t=t.join(dev[['shape_rmse']]);t['local']=np.nan
 for i,j in t.junction_indices.dropna().items():
    loc=np.fromstring(str(j),sep=' ',dtype=int)
    if len(loc):t.at[i,'local']=np.mean(abs(k[i,loc]))-np.mean(abs(k[i]))
 for (ds,cr),g in t.groupby(['dataset','crease']):
    b=g.groupby('person').local.mean().dropna()
    if len(b)>=8 and b.abs().sum()>0:
        signs=rng.choice([-1,1],(10000,len(b))).astype('f')
        branch.append(dict(dataset=ds,crease=cr,n=len(b),junction_minus_path=b.mean(),p=(1+sum(abs(signs@b.values)>=abs(b.mean()*len(b))))/10001))
    for label,z in [('all',g),('high',g[g.quality=='high']),('complex',g[g.complex]),('central98',g[g.shape_rmse.between(*g.shape_rmse.quantile([.01,.99]))])]:
        a=z.groupby('person')[['shape_rmse','minor']].mean().dropna()
        if len(a)<10:continue
        r,p=spearmanr(a.shape_rmse,a.minor)
        out.append(dict(dataset=ds,crease=cr,subset=label,n=len(a),rho=r,p=p))
 save('branch_test',branch);save('association',out)
if __name__=='__main__':
 v,t,p,q,k=data();pairs(v,t);synthetic(t,q);association(v,t,k)
