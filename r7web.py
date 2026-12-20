from flask import Flask,request,send_file,abort,session,Response
from pathlib import Path
from functools import lru_cache
import secrets,sqlite3,csv,json
from contextlib import closing
from werkzeug.security import generate_password_hash,check_password_hash
R=Path('private/rl7')
E=R/'results'
C=R/'cases'
@lru_cache(1)
def data():
 from r7run import load7,np,pd
 t,p,q=load7()
 def table(n):return pd.read_csv(E/(n+'.csv'),low_memory=False)
 a=table('template_coordinates');a=a[a.stratum=='all']
 refs={(s,k):g[['mean_x','mean_y']].values for (s,k),g in a.groupby(['source','crease'])}
 idx=t[['trace_id','source','crease','side','strict','err','old_err','coverage','bend','r_width','k_width','skew','fine','centroid','anti_energy','k_sd','length','identifiable']].copy()
 if (E/'transverse_geometry.csv').exists():
    h=table('transverse_geometry').set_index('heart')
    for k in ['distance','endpoint','angle','overlap','extension_gap','delta_skew','delta_abs_k','heart_extent','head_extent']:idx[k]=h[k]
    b=table('bilateral_pairs');b=b[(b.measure=='skew')]
    for (s,k),g in t[t.side=='left'].groupby(['source','crease']):
        pair=b[(b.source==s)&(b.crease==k)].set_index('person')
        for person,u in g.groupby('person'):
            if person in pair.index:
                j=(u['skew']-pair.loc[person,'left']).abs().idxmin()
                idx.loc[j,['left','right']]=pair.loc[person,['left','right']].values
 pct=table('hand_percentiles').set_index(['hand','source','crease']) if (E/'hand_percentiles.csv').exists() else None
 if (E/'morphology_screen.csv').exists():
    idx=idx.join(table('morphology_screen')[['end_deg','origin_gap','span','upturn','junction','wide','near_pair','close_origin','dense','break_proxy','piece_candidate']])
    ratios=table('radius_ratios');ratios=ratios[ratios.version=='revised'].set_index(['source','image'])
    idx=idx.join(ratios[['Head_Life','Heart_Life','Head_Heart']].reindex(pd.MultiIndex.from_frame(t[['source','image']])).reset_index(drop=True))
 return t,p,q,refs,idx.to_json(orient='records'),pct
def detail(i):
 from r7predict import np,frame,zz,xy,model
 import cv2
 t,p,q,refs,_,pct=data()
 if i>=len(t):abort(404)
 r=t.iloc[i];v=p[i];_,ch,A=frame(v[None]);U=A[0]*ch[0]
 def canvas(a):return ((a@U+v[0])*124).tolist()
 a=q[i];m=a.mean(0);d=np.linalg.svd(a-m,full_matrices=False)[2][0]
 ell=cv2.fitEllipse(a.astype('f'));s=np.linspace(0,2*np.pi,201);c=np.deg2rad(ell[2])
 el=np.stack([np.cos(s),np.sin(s)],1)*np.array(ell[1])/2@np.array([[np.cos(c),np.sin(c)],[-np.sin(c),np.cos(c)]])+ell[0]
 layers={'Trace':canvas(a),'Line':canvas(m+np.array([[-1],[1]])*d),'Ellipse':canvas(el),'Reflection':canvas([1,0]+a[::-1]*[-1,1])}
 ref=refs.get((r.source,r.crease))
 if ref is not None:
    curves=model(zz(a[None]),np.ones(41,bool),np.tile(zz(ref),(5,1,1)))
    for k,name in [(7,'Shared'),(8,'Adjustable'),(11,'Asymmetric')]:layers[name]=canvas(xy(curves[k][0]))
 g=t[(t.person==r.person)&(t.crease==r.crease)&(t.source==r.source)&(t.side!=r.side)]
 opp=None
 if len(g):
    opp=int((g['skew']-g['skew'].median()).abs().idxmin());layers['Opposite']=canvas(q[opp])
 for j in t[(t.image==r.image)&(t.source==r.source)&(t.crease!=r.crease)].index:layers[t.loc[j,'crease']]=(p[j]*124).tolist()
 circles={};rays=[]
 for key,n in [('alg','Algebraic'),('signed','Geometric')]:
    ctr=np.array([r[key+'_u'],r[key+'_v']]);rad=r[key+'_radius']
    if np.isfinite(ctr).all() and rad<1e6:
        circles[n]=canvas(ctr)+[rad*ch[0]*124]
        if n=='Geometric':rays=canvas(ctr+(a-ctr)*rad/np.maximum(np.linalg.norm(a-ctr,axis=1)[:,None],1e-14))
 from r7geometry import curvature
 rank={}
 if pct is not None and (r.hand,r.source,r.crease) in pct.index:rank=json.loads(pct.loc[(r.hand,r.source,r.crease)].to_json())
 return dict(row=json.loads(r.to_json()),layers=layers,circles=circles,rays=rays,heat=curvature(a[None])[0][0].tolist(),opp=opp,rank=rank)
def install7(app):
 if not app.secret_key:app.secret_key=secrets.token_bytes(32)
 @app.get('/curvature')
 def curvature7():return send_file(Path('r7.html').resolve())
 @app.get('/v7/index')
 def listing7():return Response(data()[4],mimetype='application/json')
 @app.get('/v7/trace/<int:i>')
 def trace7(i):return detail(i)
 @app.get('/v7/file/<name>')
 def report7(name):
    if Path(name).name!=name or ':' in name or name.startswith('.'):abort(404)
    ext=Path(name).suffix
    if ext not in ['.png','.svg','.pdf','.csv','.md']:abort(404)
    f=(E if ext in ['.md','.csv'] else E/'figures')/name
    if not f.is_file():abort(404)
    return send_file(f.resolve())
 @app.get('/v7/taxonomy')
 def vocab7():return send_file(Path('taxonomy.json').resolve())
 @app.post('/v7/labels/<int:i>')
 def labels7(i):
    if request.host.split(':')[0] not in ('127.0.0.1','localhost') or request.headers.get('Origin')!=request.host_url.rstrip('/'):abort(403)
    d=request.get_json();n=d.get('observer','').strip()
    if not n or len(n)>80 or i>=len(data()[0]):abort(400)
    with closing(sqlite3.connect(R/'morphology.sqlite')) as db,db:
        db.execute('create table if not exists labels(trace integer,observer text,body text,ts default current_timestamp)')
        row=db.execute('select rowid,body from labels where trace=? and observer=? order by rowid desc limit 1',(i,n)).fetchone()
        rev=row[0] if row else 0
        if 'body' in d:
            if rev!=d.get('rev'):abort(409)
            b=d['body'];allowed={u['code'] for u in json.loads(Path('taxonomy.json').read_bytes())}
            if len(json.dumps(b))>500000 or any(k not in allowed or v not in ['yes','no','uncertain','unobservable'] for k,v in b['tags'].items()):abort(400)
            rev=db.execute('insert into labels(trace,observer,body) values(?,?,?)',(i,n,json.dumps(b))).lastrowid
            return dict(rev=rev,body=b)
        return dict(rev=rev,body=json.loads(row[1]) if row else {})
 @app.post('/v7/review')
 def review7():
    if request.host.split(':')[0] not in ('127.0.0.1','localhost') or request.headers.get('Origin')!=request.host_url.rstrip('/'):abort(403)
    if not (C/'review_key.csv').exists():abort(404)
    x=request.get_json()
    with (C/'review_key.csv').open() as f:ids=[row['review'] for row in csv.DictReader(f)]
    with closing(sqlite3.connect(R/'case_reviews.sqlite')) as db,db:
        db.execute('create table if not exists observers(name primary key,pw)')
        db.execute('create table if not exists ratings(name,id,body,ts default current_timestamp,primary key(name,id))')
        if 'name' in x:
            n=x['name'].strip();pw=x['password']
            if not n or not 8<=len(pw)<=128:abort(400)
            row=db.execute('select pw from observers where name=?',(n,)).fetchone()
            if row and not check_password_hash(row[0],pw):abort(403)
            if not row:db.execute('insert into observers values(?,?)',(n,generate_password_hash(pw)))
            session['r7']=n
        n=session.get('r7')
        if not n:abort(403)
        done={j for j, in db.execute('select id from ratings where name=?',(n,))}
        if 'rating' in x:
            j=session.get('item7');b=x['rating']
            if j not in ids or j in done or x.get('slot')!=len(done) or not (b.get('skip') or b.get('paths')):abort(400)
            db.execute('insert into ratings(name,id,body) values(?,?,?)',(n,j,json.dumps(b)));done.add(j)
        session['item7']=next((j for j in ids if j not in done),None)
        return dict(total=len(ids),slot=len(done))
 @app.get('/v7/frame')
 def frame7():
    if not session.get('item7'):abort(403)
    resp=send_file((C/'review'/(session['item7']+'.png')).resolve(),download_name='review.png',etag=False,conditional=False)
    resp.headers['Cache-Control']='no-store';resp.headers.pop('Last-Modified',None);return resp
if __name__=='__main__':
 app=Flask(__name__,static_folder=None);app.config.update(TRUSTED_HOSTS=['localhost','127.0.0.1'],MAX_CONTENT_LENGTH=2500000,SESSION_COOKIE_NAME='rl7')
 if Path('rl6web.py').exists():
    from rl6web import install
    install(app)
 else:install7(app)
 @app.get('/')
 def home7():return app.view_functions['curvature7']()
 app.run('127.0.0.1',8777)
