from pathlib import Path
import cv2,numpy as np,sqlite3,csv,gzip,zlib,json,sys,hashlib,os,zipfile,subprocess,threading,time
from concurrent.futures import ThreadPoolExecutor
P=Path('private/v5_001');H=Path('private/clinical_v1/next');R=Path('private/rl6');R.mkdir(parents=True,exist_ok=True)
os.environ['MPLCONFIGDIR']=str(Path('private/mpl').resolve())
cv2.setNumThreads(1)
def conn():
 c=sqlite3.connect(R/'v6.sqlite',timeout=40);c.execute('pragma journal_mode=WAL')
 return c
def migrate(c):
 c.executescript("""create table if not exists frames(id text primary key,ds text,person text,hand text,side text,gender text,age text,meta blob,frame blob,reason text);
 create table if not exists networks(id text primary key,raw blob,skeleton blob,graph blob,summary text);
 create table if not exists reviews(id text,observer text,body text,stamp text default current_timestamp,primary key(id,observer));
 pragma user_version=6;""")
def pack(t):return zlib.compress(json.dumps(t,separators=(',',':'),allow_nan=False).encode(),2)
def unpack(t):return json.loads(zlib.decompress(t))
def rows(p):
 with open(p,encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f)
def encode(a):return cv2.imencode('.png',a)[1].tobytes()
def decode(b):return cv2.imdecode(np.frombuffer(b,'u1'),0)
def halt():
 while (R/'pause').exists() and not (R/'cancel').exists():time.sleep(1)
 return (R/'cancel').exists()
local=threading.local()
def get(ds,n):
 if ds=='THU':b=subprocess.check_output([r'C:\Program Files\7-Zip\7z.exe','x','-so','Tsinghua/THUPALMLAB.rar','image\\'+n])
 elif ds=='Birjand':
    if not hasattr(local,'z'):
        local.z=zipfile.ZipFile(Path.home()/'Downloads'/'archive (1).zip');local.names={Path(n).name:n for n in local.z.namelist()}
    b=local.z.read(local.names[n])
 elif ds=='HaGRID':b=(H/f'p{n}.png').read_bytes()
 else:b=((Path('Hands') if ds=='11K' else Path('Telkom/Compressed Data'))/n).read_bytes()
 return cv2.imdecode(np.frombuffer(b,'u1'),cv2.IMREAD_GRAYSCALE|cv2.IMREAD_IGNORE_ORIENTATION),hashlib.sha256(b).hexdigest()
def inputs():
 meta={x['image']:x for x in rows(P/'local/images.csv')};link={x['image']:x['image_id'] for x in rows(P/'linkage.csv')}
 tr={x['trace']:x for x in rows(P/'local/traces.csv') if x['candidate']=='main'}
 for l in gzip.open(P/'local/coordinates.ndjson.gz'):
    x=json.loads(l);i=x['image'];v=meta[i];paths=[]
    for k,y in x['paths'].items():
        if k not in tr or 'raw' not in y:continue
        r=tr[k];paths.append([r['crease'],y['raw'],r['method'],r['eligible']=='True',r['source_reason']])
    yield (i,v['dataset'],v['person'],v['hand'],v['side'],v['gender'],v['age']),link[i],x.get('matrix'),x.get('aligned',[]),paths,None
 a={int(r['blind']):r for r in rows(H/'extension/gender/HaGRID_labeled.csv')}
 for l in gzip.open(H/'extension/release/coordinates.jsonl.gz'):
    x=json.loads(l);j=x['blind'];i=f'H{j:05d}';v=a[j];p=np.array(x['landmarks']);axis=p[9]-p[0];axis/=np.linalg.norm(axis);u=np.array([axis[1],-axis[0]])
    if (p[17]-p[5])@u<0:u*=-1
    m=np.array([u,axis])/x['width'];M=np.c_[m,-m@p[0]]
    yield (i,'HaGRID',i,i,'unknown',v['gender'],''),j,M,(p@m.T+M[:,2]).tolist(),[[k,b,'automatic',v[k+'_eligible']=='True',v[k+'_reason']] for k,b in x['traces'].items()],x['M']
def make(item):
 key,n,M,lm,paths,crop=item;ds=key[1]
 try:
    if M is None or len(M)<2 or (ds!='THU' and len(lm)!=21):raise ValueError('missing alignment')
    mat=np.array(M)[:2];L=lm[9][1] if lm else 1.25
    if not .48<L<2.6:raise ValueError('implausible aspect')
    A=mat*np.array([[124],[-124]]);A[:,2]+=[96,96+62*L]
    a,sha=get(ds,n)
    T=A if crop is None else A@np.vstack([cv2.invertAffineTransform(np.array(crop)),[0,0,1]])
    frame=cv2.warpAffine(a,T,(192,192),flags=cv2.INTER_LINEAR)
    obs=[]
    for k,p,m,e,r in paths:
        if not p or len(p)<4:continue
        q=np.array(p)@A[:,:2].T+A[:,2]
        if q[0,int(k=='Life')]>q[-1,int(k=='Life')]:q=q[::-1]
        obs.append([k,q.round(3).tolist(),m,e,r])
    marks=(np.array(lm)*[124,-124]+[96,96+62*L]).round(2).tolist() if lm else []
    return (*key,pack(dict(A=A.tolist(),lm=marks,paths=obs,sha=sha,source=n,L=L,crop=crop)),encode(frame),'')
 except Exception as e:return (*key,None,None,str(e)[:90])
def main():
 c=conn();migrate(c)
 if 'rollback' in sys.argv:
    if c.execute('select count(*) from reviews').fetchone()[0]:raise ValueError('Preserve reviews before rollback')
    c.executescript('drop table networks;drop table frames;drop table reviews;pragma user_version=0;');return
 done={r[0] for r in c.execute("select id from frames where reason=''")}
 import collections
 counts=collections.Counter()
 def stream():
    for t in inputs():
        key=t[0];counts[key[1]]+=1
        if key[0] in done or ('pilot' in sys.argv and counts[key[1]]>5):continue
        yield t
 import itertools
 it=stream()
 with ThreadPoolExecutor(5) as pool:
    while not halt():
        block=list(itertools.islice(it,80))
        if not block:break
        out=list(pool.map(make,block))
        with c:c.executemany('insert or replace into frames values(?,?,?,?,?,?,?,?,?,?)',out)
        print(out[0][1],len(out),sum(bool(x[-1]) for x in out),out[0][-1],flush=True)
if __name__=='__main__':
 if 'resume' in sys.argv and (R/'cancel').exists():(R/'cancel').replace(R/'cancelled.log')
 main()
