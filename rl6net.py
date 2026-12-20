import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from rl6base import *
from scipy.spatial import cKDTree
from collections import Counter
import math
def detect(a,W=124):
 b=cv2.createCLAHE(2,(6,6)).apply(a).astype('f')
 layers=[]
 for s in (.008,.015,.025):
    g=cv2.GaussianBlur(b,(0,0),s*W)
    x,y,z=[cv2.Sobel(g,cv2.CV_32F,i,j,scale=(s*W)**2/4) for i,j in [(2,0),(0,2),(1,1)]]
    q=np.sqrt((x-y)**2+4*z*z)
    layers.append(np.maximum(0,(x+y+q-abs(x+y-q)*.65)*.5))
 return np.stack(layers,axis=2)
def vector(s,r,a,principal):
 y,x=np.nonzero(s);h,w=s.shape;Z=set((y*w+x).tolist())
 adj={}
 for i in Z:
    adj[i]=[i+j for j in (1,-1,w,-w) if i+j in Z]+[i+j+k for j in (1,-1) for k in (w,-w) if i+j+k in Z and i+j not in Z and i+k not in Z]
 starts={i for i in adj if len(adj[i])!=2}
 visited=set();edges=[];nodes={};ends=[]
 def node(i):
    if i not in nodes:nodes[i]=[i%w,i//w,len(adj[i])]
    return i
 for i in sorted(starts)+sorted(Z-starts):
    for j in adj[i]:
        if (i,j) in visited:continue
        path=[i];u=i
        while True:
            visited.update([(u,j),(j,u)]);path.append(j)
            if j in starts or j==i:break
            u,j=j,next(k for k in adj[j] if k!=u)
        p=np.array([[k%w,k//w] for k in path]);x,y=p.T;v=np.diff(p,axis=0);length=np.hypot(*v.T).sum()
        if length<3:continue
        t=np.unwrap(np.arctan2(v[:,1],v[:,0]));ang=math.atan2(*(p[-1]-p[0])[::-1])
        strength=r[y,x];lab=[]
        for k,m in principal.items():
            overlap=np.mean(m[y,x]<3.5)
            if overlap>.15:lab.append([k,round(float(overlap),3)])
        edge=[node(i),node(j),p.tolist(),round(length,3),round(ang,3),round(float(strength.mean()),2),round(float(np.abs(np.diff(t)).sum()/length),3),lab]
        for ix,pts in [(i,p),(j,p[::-1])]:
            if len(adj[ix])==1:
                d=pts[0]-pts[min(6,len(pts)-1)];ends.append((ix,pts[0],d/max(1,np.linalg.norm(d)),len(edges)))
        edges.append(edge)
 gaps=[]
 if len(ends)>1:
    for l,m in sorted(cKDTree([t[1] for t in ends]).query_pairs(12)):
        i,p,u,e=ends[l];j,q,v,f=ends[m]
        if e==f:continue
        d=q-p;length=np.linalg.norm(d);d=d/length
        align=min(u@d,-v@d)
        if align<.45:continue
        x,y=np.linspace(p,q,9).round().astype(int).T
        evidence=float(np.mean(r[y,x]>3));score=.5*align+.25*evidence+.25*(1-length/12)
        gaps.append([i,j,round(length,3),round(float(align),3),round(evidence,3),round(score,3)])
 return nodes,edges,gaps
def analyze(a,t,ds):
 raw=detect(a);r=raw.max(2)
 mask=np.zeros(a.shape,'uint8')
 cv2.ellipse(mask,(96,96),(76,min(88,int(t['L']*62+6))),0,0,360,1,-1)
 mask&=cv2.erode((a>6).astype('uint8'),np.ones((7,7),'u1'))
 threshold=max(4.5,float(np.median(r[mask>0]))*2.7) if mask.any() else 5
 binary=((r>=threshold)&(mask>0)).astype('uint8')
 sk=cv2.ximgproc.thinning(binary*255)
 prim={}
 for k,p,*_ in t['paths']:
    m=prim.setdefault(k,np.ones_like(a));cv2.polylines(m,[np.int32(p)],False,0,1)
 prim={k:cv2.distanceTransform(m,2,3) for k,m in prim.items()}
 nodes,edges,gaps=vector(sk,r,a,prim)
 widths=cv2.distanceTransform(binary,2,3)*2
 area=max(1,int(mask.sum()))
 deg=Counter();ang=[];lengths=[];other=0;tot=0
 for edge in edges:
    i,j,p,l,o,resp,curv,lab=edge;x,y=np.array(p).T
    edge.extend([round(float(widths[y,x].mean()),2),round(float(np.mean(a[y,x])),2),round(min(1,resp/(2*threshold))*min(1,l/9),3)])
    if l<6:continue
    deg.update([i,j]);tot+=l
    if not lab:other+=l;ang.append(o%np.pi);lengths.append(l)
 hist=np.histogram(ang,bins=12,range=(0,np.pi),weights=lengths)[0];h=hist[hist>0]/max(1,hist.sum())
 n,labels,st,_=cv2.connectedComponentsWithStats(sk)
 sizes=st[1:,4];loops=cv2.findContours(sk,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)[1]
 summary=dict(area=area,threshold=threshold,length=tot/124,minor=other*124/area,minor_count=len(ang),junctions=sum(x>=3 for x in deg.values()),crossings=sum(x>=4 for x in deg.values()),endpoints=sum(x==1 for x in deg.values()),components=int((sizes>=6).sum()),largest=int(max(sizes,default=0)),cycles=0 if loops is None else int((loops[0,:,3]>=0).sum()),gaps=len(gaps),entropy=float(-np.sum(h*np.log(h))/np.log(12)),brightness=float(a[mask>0].mean()) if mask.any() else 0,sharpness=float(cv2.Laplacian(a,cv2.CV_32F).var()),contrast=float(a.std()),sato_proxy=float(r[mask>0].mean()) if mask.any() else 0)
 summary['junction_density']=summary['junctions']*124**2/area
 return raw,sk,dict(nodes=nodes,edges=edges,gaps=gaps),summary
def work(z):
 i,ds,m,b=z
 try:
    a=decode(b);raw,s,g,h=analyze(a,unpack(m),ds)
    return i,zlib.compress(raw.astype('<f2').tobytes(),1),encode(s),pack(g),json.dumps(h)
 except Exception as e:print(i,repr(e),flush=True);return None
def main():
 c=conn();migrate(c)
 ids=[r[0] for r in c.execute("select id from frames where reason='' and id not in(select id from networks) order by rowid")]
 if 'pilot' in sys.argv:ids=ids[:12]
 if '--only' in sys.argv:ids=sys.argv[sys.argv.index('--only')+1:]
 from concurrent.futures import ProcessPoolExecutor
 with ProcessPoolExecutor(3) as pool:
    for j in range(0,len(ids),80):
        if halt():break
        v=[c.execute('select id,ds,meta,frame from frames where id=? and frame is not null',(i,)).fetchone() for i in ids[j:j+80]]
        out=[r for r in pool.map(work,filter(None,v),chunksize=4) if r]
        with c:c.executemany('insert or replace into networks values(?,?,?,?,?)',out)
        if j%400==0:print(j,len(ids),len(out),flush=True)
if __name__=='__main__':main()
