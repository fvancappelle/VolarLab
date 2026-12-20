import argparse
from scipy.ndimage import median_filter,gaussian_filter1d
import numpy as np, cv2, json,base64,csv
from pathlib import Path
from itertools import combinations
W=124
def views(a):
 # Estimate the broad illumination field at 5.6% palm width, with soft shadow masking.
 f=a.astype('f')
 mask=(f>12).astype('f')
 def smooth(v):return cv2.GaussianBlur(v,(0,0),28)
 bg=smooth(f*mask)/np.maximum(.001,smooth(mask))
 flat=np.where(mask,np.clip(135+2*(f-bg),0,255),0).astype('uint8')
 return dict(gray=a,contrast=enh(a),flat=flat)
def distance(x,y):
 # Symmetric nearest-path 95th percentile, including non-monotone hand edits.
 d=np.linalg.norm(x[:,None]-y,axis=-1)
 return np.array([max(np.percentile(d.min(i),95) for i in [0,1]),np.linalg.norm(x[0]-y[0]),np.linalg.norm(x[-1]-y[-1])])*100/W
def score(paths):
 if any(v is None or np.ptp(v[:,0])<.43*W for v in paths):return dict(status='Insufficient coverage')
 d=np.max([distance(x,y) for x,y in combinations(paths,2)],axis=0)
 return dict(status='Check divergence' if np.any(d>[4,6,6]) else 'Consistent',p95=d[0],start=d[1],end=d[2])
def enh(a):return cv2.createCLAHE(clipLimit=3,tileGridSize=(16,16)).apply(a)
def margin(a):
 # find first sustained transition inward from exterior on aligned ulnar side
 r=cv2.resize(a,(220,232),interpolation=cv2.INTER_AREA).astype(float)
 skin=np.median(r[:,134:154],1)
 z=r[:,166:210]
 change=((z>=np.maximum(239,skin[:,None]+16)) | (z<skin[:,None]*.61))
 hits=change[:,:-2]&change[:,1:-1]&change[:,2:]
 edge=np.where(hits.any(1),166+hits.argmax(1)-.5,0.)
 edge=median_filter(edge,7)
 return np.where(edge[:165]>0,edge[:165],218),(edge[:165]>0)*30

slopes=np.arange(-1,6)
def fields(a):
 # evaluate oriented centre depression against bilateral flanks 
 y,x=np.mgrid[0:165,0:220:2].astype('f')
 result=[]
 for k in slopes:
    slope=float(k)/2;z=(1+slope**2)**.5
    def sample(u,v):
        return cv2.remap(im,4*(x+(u-v*slope)/z),4*(y+(v+u*slope)/z),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    levels=[]
    for blur,w in [(2.1,2.4),(4.1,4.6)]:
        im=cv2.GaussianBlur(a.astype('f'),(0,0),blur)
        def band(v):return (sample(-2.2,v)+sample(0,v)*2+sample(2.2,v))/4
        l,r,c=band(-w),band(w),band(0)
        levels.append((l+r)*.5-c-.24*abs(l-r))
    result.append(.45*levels[0]+.55*levels[1])
 raw=np.stack(result,-1)
 strength=np.percentile(raw[40:130,35:82].max(2),96)
 return raw/max(4,strength)
def follow(a,l,b,field=None,price=.41,turn=.75,anchors=()):
 edge,contrast=margin(a)
 if field is None:field=fields(a)
 y=np.arange(165);k=slopes;last=y[:,None]+k
 init=np.full((165,len(k)),-1e6)
 penalty=turn*(k[:,None]-k[None,:])**2
 scores=init;prev={};opts=[]
 for x in range(210,41 if anchors else 53,-2):
    dist=edge-x
    enter=(dist>=0)&(dist<2)&(contrast>=16)&(abs(y-l[17,1]-26)<26)
    vals=scores[last.clip(0,164),:]-penalty
    back=vals.argmax(-1);best=vals.max(-1)
    start=-.002*(y-l[17,1]-26)**2
    new=enter[:,None]&(start[:,None]>best)
    prev[x]=np.where(new,-1,back)
    evidence=field[:,x//2,:].clip(-.6,2.1)
    local=np.where((dist[:,None]<6),0,evidence-price)
    # weak distal limit based on finger bases, no circularity term
    base=np.interp(x,l[[5,9,13,17],0],l[[5,9,13,17],1])
    scores=np.where(new,start[:,None],best)+local-.038*(k-1)**2-.32*(k<0)-.16*np.maximum(base+np.clip((x-100)*.53,-14,10)-y[:,None],0)-.12*np.maximum(y[:,None]-base-48,0)
    if np.ptp(b[:,0])>65 and b[0,0]>154 and max(104,b[-1,0]+6)<x<min(165,b[0,0]-6):
        prior=np.interp(x,b[::-1,0],b[::-1,1])
        scores+=.49*np.exp(-.5*((y[:,None]-prior)/6)**2)
    for ax,ay in anchors:
        if x==ax:scores-=.75*(y[:,None]-ay)**2
    scores[(dist<0)|(y<10)|(y>151)]=-1e6
    if x<=min([106]+[ax for ax,ay in anchors]):
        z=scores-.003*(x-75)**2
        j=np.unravel_index(z.argmax(),z.shape);opts.append((z[j],x,*j))
 score,x,t,d=max(opts);pts=[]
 if score<0:return None
 while x<=210:
    pts.append([x,t]);nd=prev[x][t,d]
    if nd<0:break
    t+=k[d];x+=2;d=nd
 pts=np.array(pts[::-1],float)
 if len(pts)<8 or score<0:return None
 pts[:,1]=gaussian_filter1d(pts[:,1],1.2,mode='nearest')
 pts[0,0]=edge[int(pts[0,1])] if edge[int(pts[0,1])]<211 else pts[0,0]
 return pts

def review(files):
 rows=[]
 for slot,file in enumerate(files,1):
    with np.load(file,allow_pickle=False) as z:
        a=z['a'];l=z['l']+[0,40]
    if a.shape!=(928,880) or a.dtype!=np.uint8 or l.shape!=(21,2):
        raise ValueError('Expected aligned grayscale a[928,880] and unshifted l[21,2]')
    images=views(a)
    paths={k:follow(a,l,np.zeros((2,2)),field=fields(v)) for k,v in images.items()}
    row=score(list(paths.values()))
    row.update(slot=slot,kept=False,kind='Automatic · local contrast',images={k:base64.b64encode(cv2.imencode('.png',v)[1]).decode() for k,v in images.items()},paths={k:None if v is None else v.tolist() for k,v in paths.items()})
    row['target']=row['paths']['contrast']
    rows.append(row)
 dest=Path('private/review75.html')
 dest.parent.mkdir(exist_ok=True)
 import hashlib
 key=hashlib.sha256(json.dumps(rows).encode()).hexdigest()[:20]
 template=Path('review75.html').read_text(encoding='utf8').replace('ridge75-',key+'-')
 dest.write_text(template.replace('/*DATA*/',json.dumps(rows)),encoding='utf8')

if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('aligned',nargs='+',help='Local aligned NPZ files')
 review(parser.parse_args().aligned)
