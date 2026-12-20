from preliminary import preliminary
from contextlib import closing
import csv,json,sqlite3,sys,webbrowser
from pathlib import Path
from flask import Flask,request,abort,send_from_directory
from geometry import measure,cv2,np

app=Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=5000000,TRUSTED_HOSTS=['127.0.0.1','localhost'])
files={p.name for p in Path('Hands').glob('*.jpg')}
meta={}
for f in [Path('HandInfo.csv'),*Path('Hands').glob('*.csv')]:
    if f.exists():
        for r in csv.DictReader(f.open(encoding='utf-8-sig')):
            if r.get('imageName') in files:meta[r['imageName']]=r
for name in sorted(files-meta.keys()):
    meta[name]=dict(imageName=name,id=name,aspectOfHand='unknown',gender='unknown',age='')

def db():
    return sqlite3.connect('ridge.sqlite',timeout=10)
with closing(db()) as c, c:
    c.executescript('CREATE TABLE IF NOT EXISTS records(name TEXT PRIMARY KEY,data TEXT);CREATE TABLE IF NOT EXISTS log(time DEFAULT CURRENT_TIMESTAMP,note TEXT);')

def save(name,data):
    if name not in meta:abort(404)
    with closing(db()) as conn:
        old=conn.execute('SELECT data FROM records WHERE name=?',(name,)).fetchone()
    key=lambda a:json.dumps([a['k'],a['p'],a.get('noise',2)])
    cached={key(a):a['m'] for a in json.loads(old[0])} if old else {}
    for a in data:
        a['m']=cached.get(key(a)) or measure(a,a.get('noise',2))
    with closing(db()) as c, c:
        c.execute('REPLACE INTO records VALUES(?,?)',(name,json.dumps(data,allow_nan=False)))
        c.execute('INSERT INTO log(note) VALUES(?)',(f'{name} saved {len(data)} layers',))
    return data

@app.before_request
def guard():
    if request.method=='POST' and (not request.is_json or request.headers.get('Origin',request.host_url[:-1])!=request.host_url[:-1]):abort(403)

@app.get('/')
def home():return app.send_static_file('index.html')

@app.get('/data')
def data():
    with closing(db()) as c, c:
        return dict(preliminary=preliminary(),meta=meta,records={n:json.loads(d) for n,d in c.execute('SELECT * FROM records') if n in meta},log=c.execute('SELECT * FROM log ORDER BY rowid DESC').fetchall())

@app.post('/save/<name>')
def update(name):return save(name,request.json)

@app.post('/note')
def log():
    with closing(db()) as c, c:c.execute('INSERT INTO log(note) VALUES(?)',(request.json,))
    return []

@app.get('/image/<name>')
def photo(name):
    if name not in files:abort(404)
    if 'thumb' in request.args:
        im=cv2.imread('Hands/'+name,cv2.IMREAD_REDUCED_COLOR_8)
        return cv2.imencode('.jpg',im)[1].tobytes(),200,{'Content-Type':'image/jpeg'}
    return send_from_directory('Hands',name)

def detect(name):
    im=cv2.imread('Hands/'+name,cv2.IMREAD_REDUCED_COLOR_2)
    if im is None:return []
    h,w=im.shape[:2]
    b,g,r=cv2.split(im.astype(float))
    mask=((r-b>17)&(r-g>7)).astype('uint8')
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((13,13),np.uint8))
    dist=cv2.distanceTransform(np.pad(mask,1),cv2.DIST_L2,5)[1:-1,1:-1]
    _,R,_,(x,y)=cv2.minMaxLoc(dist)
    if not .09*w<R<.26*w or y>.6*h:return []
    def layer(k,p,color):return dict(k=k,p=(2*np.array(p)).tolist(),color=color,auto=True)
    layers=[layer('Diameter',[[x-R,y],[x+R,y]],'#27e1cf')]
    diff=cv2.GaussianBlur(g,(0,0),6)-cv2.GaussianBlur(g,(0,0),1)
    Y,X=np.ogrid[:h,:w]
    roi=((X-x)**2+(Y-y)**2<(.93*R)**2)&(dist>R*.18)
    binary=((diff>max(6,np.percentile(diff[roi],96)))&roi).astype('uint8')
    n,labels,stats,_=cv2.connectedComponentsWithStats(binary)
    choices=[]
    for i in range(1,n):
        if stats[i,4]<80:continue
        p=np.argwhere(labels==i)[:,::-1]
        u=np.linalg.svd(p-p.mean(0),full_matrices=False)[2]
        t,v=(p@u.T).T
        if np.ptp(t)<R*.65:continue
        path=[]
        for a in np.linspace(t.min(),t.max(),16):
            q=p[abs(t-a)<np.ptp(t)/28]
            if not len(q) or np.ptp(q@u[1])>10:break
            weights=diff[q[:,1],q[:,0]]
            path.append(np.average(q,axis=0,weights=weights**2))
        if len(path)==16:choices.append((float(diff[labels==i].sum()),path))
    choices.sort(key=lambda x:-x[0])
    if choices and (len(choices)==1 or choices[0][0]>1.4*choices[1][0]):
        layers.append(layer('Candidate',choices[0][1],'#ffb84e'))
    return layers

@app.post('/detect/<name>')
def suggest(name):
    if name not in files:abort(404)
    return detect(name)

@app.get('/heart-review')
def heart_review():
    path=Path('private/review75.html')
    if not path.exists():return 'Build a local review with heart75.py first.',404
    return send_from_directory('private','review75.html')

from rl6web import install
install(app)
if __name__=='__main__':
    if '--open' in sys.argv:
        import socket,threading
        with socket.socket() as sock:
            if sock.connect_ex(('127.0.0.1',8765))==0:
                webbrowser.open('http://127.0.0.1:8765')
                sys.exit(0)
        threading.Timer(1,webbrowser.open,args=['http://127.0.0.1:8765']).start()
    app.run('127.0.0.1',8765,threaded=True)
