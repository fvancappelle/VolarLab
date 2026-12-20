from rl6net import *
import pandas as pd
from scipy.signal import savgol_filter
from scipy.ndimage import gaussian_filter
from collections import defaultdict
E=R/'results';E.mkdir(exist_ok=True)
def trajectory(p):
 p=np.array(p)/124;ds=np.linalg.norm(np.diff(p,axis=0),axis=1);s=np.r_[0,np.cumsum(ds)]
 if s[-1]<.08:return None
 q=np.stack([np.interp(np.linspace(0,s[-1],41),s,x) for x in p.T],1)
 chord=np.linalg.norm(q[-1]-q[0])
 if chord<.06:return None
 v=(q[-1]-q[0])/chord;M=np.array([v,[-v[1],v[0]]]);norm=(q-q[0])@M.T/chord
 f=savgol_filter(q,9,3,axis=0)
 vel=np.gradient(f,axis=0);theta=np.unwrap(np.arctan2(vel[:,1],vel[:,0]));k=np.gradient(theta)*40/s[-1]
 seed=np.linalg.lstsq(np.c_[2*q,np.ones(len(q))],(q*q).sum(1),rcond=None)[0][:2];rad=np.linalg.norm(q-seed,axis=1)
 cov=np.degrees(np.ptp(np.unwrap(np.arctan2(*(q-seed).T[::-1]))))
 sag=np.max(abs(norm[:,1]));ok=sag>=.025 and cov>=30 and np.std(rad)<.05*s[-1]
 row=dict(x0=q[0,0],y0=q[0,1],x1=q[-1,0],y1=q[-1,1],cx=q[:,0].mean(),cy=q[:,1].mean(),orientation=np.arctan2(*v[::-1]),length=s[-1],chord=chord,tortuosity=s[-1]/chord,dx=np.ptp(q[:,0]),dy=np.ptp(q[:,1]),bend=sag,signed=k.mean(),abs_k=abs(k).mean(),kvar=k.var(),max_k=max(abs(k)),peak=abs(k).argmax()/40,turn=theta[-1]-theta[0],integral=np.trapezoid(abs(k),dx=s[-1]/40) if hasattr(np,'trapezoid') else np.trapz(abs(k),dx=s[-1]/40),inflections=int((np.diff(np.sign(k[abs(k)>.12]))!=0).sum()),terminal=k[-5:].mean(),asymmetry=abs(k[:20]).mean()-abs(k[-20:]).mean(),radius=rad.mean() if ok else np.nan,r_chord=rad.mean()/chord if ok else np.nan,rms=rad.std(),coverage=cov,corner_count=(abs(np.diff(theta))>.25).sum())
 return row,q,norm,k
def digest(a):
 f=cv2.dct(cv2.resize(a,(32,32)).astype('f'))[:8,:8];return np.packbits(f>np.median(f)).tobytes().hex()
def export():
 c=conn();images=[];traces=[];paths=[];norms=[];curves=[];maps=defaultdict(dict)
 with gzip.open(E/'graphs.jsonl.gz','wt',compresslevel=2) as stream:
    for i,ds,per,hand,side,g,age,m,b,reason,graph,summary,sk in c.execute('select frames.id,ds,person,hand,side,gender,age,meta,frame,reason,graph,summary,skeleton from frames left join networks using(id)'):
        row=dict(image=i,dataset=ds,person=per,hand=hand,side=side,gender=g,age=age,reason=reason)
        images.append(row)
        if not graph:continue
        a=decode(b);meta=unpack(m);net=unpack(graph);h=json.loads(summary)
        row.update(h,sha=meta['sha'],phash=digest(a),flip_hash=digest(a[:,::-1]),principal=len(meta['paths']))
        stream.write(json.dumps(dict(id=i,**net,A=meta['A'],landmarks=meta['lm'],principal=meta['paths']),separators=(',',':'))+'\n')
        heat=np.zeros((6,24,24),'f');points=[];minor=[]
        for e in net['edges']:
            if e[3]<6 or e[7]:continue
            u,v=np.array(e[2]).T//8
            np.add.at(heat[0],(v,u),1)
            np.add.at(heat[3],(v,u),np.cos(2*e[4]))
            np.add.at(heat[4],(v,u),np.sin(2*e[4]))
            minor.append([e[3],e[8],e[4]])
        for x,y,d in net['nodes'].values():
            if d>=3:heat[1,y//8,x//8]=1;points.append([x,y])
        for gap in net['gaps']:
            x,y,_=net['nodes'][str(gap[0])];heat[2,y//8,x//8]=1
        if minor:
            leng,wid,ang=np.array(minor).T
            row.update(mean_width=wid.mean(),median_length=np.median(leng),parallelism=abs(np.mean(np.exp(2j*ang))),heterogeneity=heat[0].std())
        row.update(gaps_strict=sum(z[-1]>.8 for z in net['gaps']),gaps_loose=sum(z[-1]>.6 for z in net['gaps']))
        row['complex']=row['gaps_loose']>0 or h['junctions']>=3
        for region,z in zip(['thenar','hypothenar','central','distal','proximal'],[heat[0,8:19,3:9],heat[0,8:19,15:21],heat[0,8:16,9:15],heat[0,4:8,5:19],heat[0,16:20,6:18]]):row[region]=z.mean()
        for k,p,method,ok,note in meta['paths']:
            t=trajectory(p)
            if t is None:continue
            desc,q,norm,cur=t
            if len(meta['lm'])==21:
                for idx in [2,5,9,17]:desc['dist'+str(idx)]=np.linalg.norm(q.mean(0)-np.array(meta['lm'][idx])/124)
            locations=[]
            if points:
                d,j=cKDTree(q*124).query(points)
                locations=j[d<4].tolist()
            px,py=np.clip((q*124/8).astype(int),0,23).T
            np.maximum.at(heat[5],(py,px),abs(cur))
            traces.append(dict(index=len(paths),image=i,dataset=ds,person=per,hand=hand,side=side,gender=g,age=age,crease=k,method=method,legacy_pass=ok,note=note,near_junctions=len(locations),junction_indices=' '.join(map(str,locations)),complex=row['complex'] or bool(locations) or 'interrup' in note,minor=h['minor'],**desc))
            paths.append(q);norms.append(norm);curves.append(cur)
        if per not in maps[ds]:maps[ds][per]=[heat,1]
        else:maps[ds][per][0]+=heat;maps[ds][per][1]+=1
        if len(images)%1000==0:print(len(images),flush=True)
 for ds,x in maps.items():
    np.save(E/(ds+'.npy'),np.mean([a/n for a,n in x.values()],axis=0))
 pd.DataFrame(images).to_csv(E/'images.csv',index=False)
 pd.DataFrame(traces).to_csv(E/'creases.csv',index=False)
 np.savez_compressed(E/'paths.npz',p=paths,q=norms,k=curves)
if __name__=='__main__':export()
