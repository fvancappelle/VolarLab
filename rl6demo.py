from rl6models import *
def demo():
 if (R/'v6.sqlite').exists():raise RuntimeError('Run in an empty demo directory only')
 c=conn();migrate(c);ids=[]
 for j in range(60):
    i='demo%03d'%j;ids.append(i);a=np.clip(rng.normal(170,5,(192,192)),0,255).astype('u1')
    s=np.linspace(0,1,55);paths=[]
    for name,x,y in [('Life',44+46*s,42+100*s),('Head',42+105*s,60+36*s),('Heart',57+101*s,39+30*s)]:
        bend=rng.uniform(3,19)*np.sin(np.pi*s)
        q=np.stack([x+bend if name=='Life' else x,y if name=='Life' else y-bend],1)
        cv2.polylines(a,[q.astype('i')],False,72,2);paths.append([name,q.tolist(),'synthetic',True,'simulation'])
    for n in range(rng.integers(10,40)):
        u=rng.integers(35,150,size=2);cv2.line(a,tuple(u),tuple(u+rng.integers(-20,25,size=2)),110,1)
    meta=dict(A=[[1,0,0],[0,1,0]],lm=[],paths=paths,L=1.2,source=i,sha=hashlib.sha256(a).hexdigest())
    b=encode(a);m=pack(meta);c.execute('insert into frames values(?,?,?,?,?,?,?,?,?,?)',(i,'Demo',i,i,'unknown','','',m,b,''))
    c.execute('insert into networks values(?,?,?,?,?)',work((i,'Demo',m,b)))
 c.commit();c.close();(R/'sample.json').write_text(json.dumps(ids));export()
 v,t,p,q,k=data();atlas(v,t,p,q,k);prediction(t,q)
 from rl6experiments import synthetic,association
 synthetic(t,q);association(v,t,k)
 pd.DataFrame([dict(dataset='Demo',n=60,source='synthetic only')]).to_csv(E/'sources.csv',index=False)
 for n in ['bilateral','degradation','external_audit']:(E/(n+'.csv')).write_text('status\nNo data in demo\n')
 (E/'report.md').write_text('Synthetic software test only.')
if __name__=='__main__':demo()
