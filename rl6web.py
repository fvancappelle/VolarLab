from flask import Flask,request,abort,send_file,Response,session
from pathlib import Path
from functools import lru_cache
import secrets,io,json,hashlib,random,csv
from contextlib import closing
E=Path('private/rl6/results')
def install(app):
 from r7web import install7
 install7(app)
 if not app.secret_key:app.secret_key=secrets.token_bytes(32)
 @app.get('/network')
 def network():return send_file(Path('rl6.html').resolve())
 @app.get('/v6/files/<name>')
 def tables(name):
    if Path(name).name!=name or name.startswith('.') or Path(name).suffix not in ['.csv','.json','.png','.pdf','.svg','.md'] or not (E/name).is_file():abort(404)
    return send_file((E/name).resolve(),as_attachment=request.args.get('save')=='1')
 @lru_cache(maxsize=1)
 def index():
    from rl6base import rows
    methods={}
    for r in rows(E/'creases.csv'):methods.setdefault(r['image'],set()).add(r['method'])
    return [[r[k] for k in ('image','dataset','person','hand','side','gender','age','minor','junction_density','sharpness','principal')]+[' '.join(sorted(methods.get(r['image'],[])))] for r in rows(E/'images.csv') if not r['reason']]
 @app.get('/v6/index')
 def listing():
    from rl6base import conn
    with closing(conn()) as c:return dict(rows=index(),reviewed=[i for i,b in c.execute('select id,body from reviews') if json.loads(b).get('done')])
 @lru_cache(maxsize=1)
 def scores():
    from rl6base import rows
    d={}
    for f in ('deviations','shape_deviations','creases'):
        for r in rows(E/(f+'.csv')):d.setdefault(r['image'],{}).setdefault(f,[]).append(r)
    return d
 @app.get('/v6/maps/<ds>')
 def maps(ds):
    from rl6base import np
    if ds not in ['11K','Telkom','THU','Birjand','HaGRID','Demo']:abort(404)
    return np.load(E/(ds+'.npy')).tolist()
 @app.get('/v6/item/<i>')
 def item(i):
    from rl6base import conn,unpack
    with closing(conn()) as c:
        z=c.execute('select meta,graph,summary from frames join networks using(id) where id=?',(i,)).fetchone()
        if not z:abort(404)
        m=unpack(z[0]);return dict(paths=m['paths'],lm=m['lm'],graph=unpack(z[1]),metrics=json.loads(z[2]),scores=scores().get(i,{}))
 @app.get('/v6/photo/<i>/<kind>')
 def network_photo(i,kind):
    from rl6base import conn,get,unpack,encode
    if i.isdecimal() and not (Path('private/rl7/results/image_measurements.csv')).exists():
        import numpy as np
        return Response(encode(np.full((192,192),47,'u1')),mimetype='image/png')
    with closing(conn()) as c:
        z=c.execute('select frame,skeleton,ds,meta from frames join networks using(id) where id=?',(i,)).fetchone()
        if not z:abort(404)
        return Response(encode(get(z[2],unpack(z[3])['source'])[0]) if kind=='source' and z[2]!='Demo' else z[int(kind=='sk')],mimetype='image/png',headers={'Cache-Control':'no-store'})
 @app.post('/v6/review')
 def review():
    from rl6base import conn,R
    from werkzeug.security import generate_password_hash,check_password_hash
    if not request.is_json or request.headers.get('Origin',request.host_url[:-1])!=request.host_url[:-1]:abort(403)
    d=request.json
    with closing(conn()) as c,c:
        c.execute('create table if not exists accounts(name text primary key,proof text)')
        if d.get('logout'):session.clear();return {}
        if 'name' in d:
            name=d['name'].strip();pwd=d['password']
            if not name or not 8<=len(pwd)<=128:abort(400)
            row=c.execute('select proof from accounts where name=?',(name,)).fetchone()
            if row and not check_password_hash(row[0],pwd):abort(403)
            if not row:c.execute('insert into accounts values(?,?)',(name,generate_password_hash(pwd)))
            session['reviewer']=name
        name=session.get('reviewer')
        if not name:abort(403)
        ids=json.loads((R/'sample.json').read_text());random.Random('6041'+name).shuffle(ids)
        if 'record' in d:
            i=ids[int(d['slot'])];body=d['record']
            if not isinstance(body.get('lines'),list) or len(json.dumps(body))>2000000:abort(400)
            if body.get('done') and not body['lines'] and not body.get('skip'):abort(400)
            c.execute('insert or replace into reviews(id,observer,body) values(?,?,?)',(i,name,json.dumps(body)))
        done={i:json.loads(b) for i,b in c.execute('select id,body from reviews where observer=?',(name,))}
        todo=[i for i in ids if not done.get(i,{}).get('done')]
        if not todo:return dict(complete=True,total=len(ids))
        i=todo[0];session['slot']=ids.index(i)
        return dict(total=len(ids),slot=ids.index(i),completed=len(ids)-len(todo),record=done.get(i,{}))
 @app.get('/v6/blind')
 def blind():
    from rl6base import conn,R
    if 'slot' not in session:abort(403)
    ids=json.loads((R/'sample.json').read_text());random.Random('6041'+session['reviewer']).shuffle(ids)
    with closing(conn()) as c:
        return Response(c.execute('select frame from frames where id=?',(ids[session['slot']],)).fetchone()[0],mimetype='image/png',headers={'Cache-Control':'no-store'})
if __name__=='__main__':
 app=Flask(__name__,static_folder=None);app.config.update(TRUSTED_HOSTS=['localhost','127.0.0.1'],MAX_CONTENT_LENGTH=2500000);install(app)
 app.run('127.0.0.1',8776)

