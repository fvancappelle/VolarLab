const $=id=>document.getElementById(id), ctx=canvas.getContext('2d'), photo=new Image(), clone=structuredClone
const colors={Life:'#00d9ba',Head:'#ffb020',Heart:'#ff517c'}, sizes={Point:1,Line:2,Angle:3,Circle:2,Ellipse:2,Width:2,Palm:2,Finger:2}
let preliminary,meta,records,log,ids=[],offset=0,id,A=[],sel=-1,mode='Edit',draft=[],drag,historyA=[],future=[],zoomK=1,tx=0,ty=0,flip=-1,queue=Promise.resolve(),version=0,ref=1,space=false
const fmt=(x,n=2)=>Number.isFinite(x)?+x.toFixed(n):'—',dist=(p,q)=>Math.hypot(p[0]-q[0],p[1]-q[1]),esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
async function post(path,p){let r=await fetch('/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)});if(!r.ok)throw Error(r.status);return r.json()}
function save(){
 let n=id,s=clone(A),v=++version
 records[n]=s
 $('status').textContent='Saving…'
 queue=queue.then(async()=>{
 let data=await post('save/'+n,s)
 if(records[n]===s)records[n]=data
 if(v===version){$('status').textContent='● Saved locally';if(n===id&&!drag){A=clone(data);render()}}
 }).catch(()=>{$('status').textContent='Save failed · retry edit'})
 render()
}
function checkpoint(){historyA.push(clone(A));future=[]}
function travel(from,to){if(!from.length)return;to.push(A);A=from.pop();sel=A.length-1;tool('Edit');save()}
undo.onclick=()=>travel(historyA,future)
redo.onclick=()=>travel(future,historyA)
function browse(reset=true){
 ids=Object.keys(meta).filter(n=>{let r=meta[n],a=records[n]||[]
 return (n+' '+r.id).toLowerCase().includes(search.value.toLowerCase())&&r.aspectOfHand.includes(side.value)&&[true,a.some(z=>colors[z.k]),a.length,!a.length][scope.selectedIndex]})
 ids.sort((a,b)=>score(b)-score(a))
 function score(n){return (records[n]||[]).reduce((s,a)=>s+(colors[a.k]?10:a.k==='Candidate'?2:1),0)}
 if(reset)offset=0
 count.textContent=ids.length.toLocaleString()
 list.innerHTML=''
 ids.slice(offset,offset+30).forEach(n=>{
 let b=document.createElement('button'),r=meta[n]
 b.className='item'+(id===n?' selected':'')
 b.innerHTML='<img loading=lazy src="/image/'+encodeURIComponent(n)+'?thumb"><span>'+esc(n.split('.')[0])+'<small>'+esc(r.aspectOfHand.replace('palmar ',''))+' · '+(records[n]?.length||0)+' layers</small></span>'
 b.onclick=()=>openHand(n);list.append(b)})
 page.textContent=(ids.length?offset+1:0)+' – '+Math.min(ids.length,offset+30)
}
search.oninput=side.onchange=scope.onchange=()=>browse()
prev.onclick=()=>{offset=Math.max(0,offset-30);browse(false);list.scrollTop=0}
next.onclick=()=>{if(offset+30<ids.length)offset+=30;browse(false);list.scrollTop=0}
async function openHand(n){
 if(!n)return
 await queue
 id=n;A=clone(records[n]||[]);sel=A.findIndex(a=>colors[a.k]);if(sel<0)sel=A.length-1
 historyA=[];future=[];drag=null
 nameplate.textContent=n.split('.')[0];details.textContent=meta[n].aspectOfHand+' · P'+meta[n].id
 photo.onload=()=>frame(true);photo.src='/image/'+encodeURIComponent(n)
 tool('Edit');render();browse(false)
}
function frame(close){
 let w=photo.naturalWidth,h=photo.naturalHeight
 if(!w)return
 let d=A.find(a=>a.k==='Diameter'),c=d?[(d.p[0][0]+d.p[1][0])/2,d.p[0][1]]:[w/2,h*.27]
 zoomK=Math.min(view.clientWidth/w,view.clientHeight/h)*(close?1.88:.94)
 tx=view.clientWidth/2-flip*zoomK*(close?c[0]:w/2);ty=view.clientHeight/2-flip*zoomK*(close?c[1]:h/2);draw()
}
new ResizeObserver(()=>frame(true)).observe(view)
fit.onclick=()=>frame(false);palm.onclick=()=>frame(true);rotate.onclick=()=>{flip*=-1;frame(true)}
function zoomBy(f,x=view.clientWidth/2,y=view.clientHeight/2){if(zoomK*f<.02||zoomK*f>15)return;tx=x+(tx-x)*f;ty=y+(ty-y)*f;zoomK*=f;draw()}
plus.onclick=()=>zoomBy(1.25);out.onclick=()=>zoomBy(.8)
canvas.onwheel=e=>{e.preventDefault();zoomBy(e.deltaY<0?1.14:1/1.14,e.offsetX,e.offsetY)}
extend.onchange=enhance.onchange=()=>draw()
function draw(target){
 if(!photo.complete||!photo.naturalWidth)return
 let c=target||canvas,g=c.getContext('2d'),d=target?1:devicePixelRatio,z=target?1:zoomK
 c.width=target?photo.naturalWidth:view.clientWidth*d;c.height=target?photo.naturalHeight:view.clientHeight*d
 if(!target)g.setTransform(d*z*flip,0,0,d*z*flip,tx*d,ty*d)
 percent.textContent=Math.round(zoomK*100)+'%'
 if(enhance.checked)g.filter='contrast(145%) grayscale(1)'
 g.drawImage(photo,0,0);g.filter='none'
 function ring(x,y,r,fill=false){g.beginPath();g.arc(x,y,r,0,7);fill?g.fill():g.stroke()}
 function line(p){g.beginPath();p.forEach(([x,y])=>g.lineTo(x,y));g.stroke()}
 ;[...A,{p:draft,k:mode,color:colors[mode]||'#168cff'}].forEach((a,i)=>{
 if(a.hide||!a.p.length)return
 let m=a.m||preview(a),p=a.p
 g.save();g.strokeStyle=g.fillStyle=a.color;g.lineJoin=g.lineCap='round';g.globalAlpha=a.opacity??1
 g.lineWidth=2/z
 if(m.radius&&(extend.checked||a.k==='Circle')){
 if(a.k!=='Circle')g.setLineDash([8/z,5/z])
 ring(m.cx,m.cy,m.radius);g.setLineDash([]);ring(m.cx,m.cy,4/z,true)
 if(i===sel&&!target)ring(m.cx+m.radius,m.cy,6/z,true)
 }
 if(m.ellipse){let [x,y,w,h,t]=m.ellipse;g.beginPath();g.ellipse(x,y,w,h,t*Math.PI/180,0,7);g.stroke()}
 else if(a.k!=='Circle'||!m.radius){g.lineWidth=3/z;line(m.path||p)}
 if(a.k==='Point'||i===A.length||(!target&&i===sel))for(let q of p){g.fillStyle=a.color;ring(...q,4.7/z,true);g.fillStyle='white';ring(...q,2/z,true)}
 g.restore()
 })
}
function tool(k){mode=k;draft=[];extra.value=[...extra.options].some(o=>o.value===k)?k:''
 document.querySelectorAll('[data-k]').forEach(b=>b.classList.toggle('selected',b.dataset.k===k))
 tip.textContent=k==='Edit'?'Drag points · Scroll to zoom':k==='Pan'?'Drag to pan':sizes[k]?k+' · Click '+sizes[k]+' point(s)':k+' · Click or drag · Enter to fit'
 draw()}
function button(root,k,label){let b=document.createElement('button');b.title=k;b.dataset.k=k;b.innerHTML=label;b.onclick=()=>tool(k);root.append(b)}
for(let [k,s] of Object.entries({Edit:'➤',Pan:'✥',Point:'•',Line:'╱',Angle:'∠',Arc:'◜',Circle:'◯',Ellipse:'⬭',Spline:'∿'}))button(tools,k,s)
for(let k in colors)button(creases,k,'<i class=dot style="background:'+colors[k]+'"></i>'+k)
for(let k of ['Width','Palm','Finger','Curve','Parabola','Sine','Ellipse fit'])extra.add(new Option(({Width:'Palm width',Palm:'Palm length',Finger:'Finger length'})[k]||k,k))
extra.onchange=()=>tool(extra.value||'Edit')
function finish(){
 if(draft.length<(sizes[mode]||(mode==='Ellipse fit'?5:3)))return
 checkpoint();A.push({k:mode==='Ellipse fit'?'Ellipse':mode,p:draft,color:colors[mode]||'#168cff'});sel=A.length-1;tool('Edit');save()
}
function point(e){return [(e.offsetX-tx)/zoomK*flip,(e.offsetY-ty)/zoomK*flip]}
canvas.onpointerdown=e=>{
 if(e.button===2)return
 canvas.setPointerCapture(e.pointerId)
 let p=point(e),near=q=>dist(q,p)*zoomK<10
 if(mode==='Pan'||space||e.button===1){drag={pan:true,x:e.offsetX,y:e.offsetY};return}
 if(mode!=='Edit'){
 if(!draft.length||dist(p,draft.at(-1))*zoomK>2)draft.push(p);else return
 if(sizes[mode])finish();else drag={trace:true}
 draw();return}
 for(let i of new Set([sel,...A.keys()])){
 let a=A[i];if(!a||a.hide)continue
 let m=a.m||{},j=a.p.findIndex(near),center=[m.cx,m.cy],resize=m.radius&&near([m.cx+m.radius,m.cy])
 if(j>=0||resize||near(center)){
 sel=i;drag={j,p,orig:clone(a),resize,center};render();return}
 }
 drag={pan:true,x:e.offsetX,y:e.offsetY}
}
canvas.onpointermove=e=>{
 let p=point(e);xy.textContent=p.map(Math.round).join(', ')+' px'
 if(!drag)return
 if(drag.pan){tx+=e.offsetX-drag.x;ty+=e.offsetY-drag.y;drag.x=e.offsetX;drag.y=e.offsetY}
 else if(drag.trace){if(dist(p,draft.at(-1))*zoomK>9){draft.push(p);drag.moved=true}}
 else{
 if(!drag.moved)checkpoint();drag.moved=true
 let a=A[sel],{j,orig,center,resize}=drag
 if(j>=0){a.p[j]=p;delete a.m}
 else{let f=resize?dist(center,p)/orig.m.radius:1
 a.p=orig.p.map(q=>q.map((x,i)=>resize?center[i]+f*(x-center[i]):x+p[i]-drag.p[i]))
 a.m={cx:resize?center[0]:center[0]+p[0]-drag.p[0],cy:resize?center[1]:center[1]+p[1]-drag.p[1],radius:orig.m.radius*f}}
  let rad=(a.m||preview(a)).radius
 xy.textContent=rad?'Preview R '+fmt(rad)+' px':'Span '+fmt(dist(a.p[0],a.p.at(-1)))+' px'
 }
 draw()
}
canvas.onpointerup=canvas.onpointercancel=()=>{let d=drag;drag=null;if(d?.moved)d.trace?finish():save()}
canvas.ondblclick=finish
canvas.oncontextmenu=e=>{e.preventDefault();finish()}
function remove(i){checkpoint();A.splice(i,1);sel=A.length-1;save()}
detect.onclick=async()=>{let n=id,s=await post('detect/'+id,{});if(n!==id)return
 s=s.filter(a=>!A.some(b=>b.k===a.k))
 if(!s.length){tip.textContent='No new confident candidate';return}
 checkpoint();A.push(...s);sel=A.length-1;save()}

function val(k,v){return '<div class=val><span>'+k+'</span><b>'+v+'</b></div>'}
function render(){
 draw();total.textContent=A.length;layers.innerHTML=''
 A.forEach((a,i)=>{
 let el=document.createElement('div');el.className='layer row'+(i===sel?' selected':'')
 el.innerHTML='<input title="Visible" type=checkbox '+(!a.hide?'checked':'')+'><input title="Colour" type=color value="'+a.color+'"><b>'+esc(a.k)+'</b><div class=push></div><small>'+(a.m?.unstable?'⚠ ':'')+(a.m?.radius?'R '+fmt(a.m.radius,1):fmt(a.m?.length,1))+'</small><button title="Delete">×</button>'
 el.onclick=e=>{if(!e.target.matches('button,input')){sel=i;tool('Edit');render()}}
 let [vis,col]=el.querySelectorAll('input')
 vis.onchange=()=>{checkpoint();a.hide=!vis.checked;save()}
 col.onchange=()=>{checkpoint();a.color=col.value;save()}
 el.querySelector('button').onclick=()=>remove(i);layers.append(el)
 })
 let a=A[sel];metrics.innerHTML='';compare.innerHTML=''
 if(!a){metrics.textContent='Select a tool to start measuring.';return}
 let m=a.m||{},w=A.find(b=>b.k==='Width')?.m?.length
 metrics.innerHTML='<h2>'+esc(a.k)+' <small>'+(a.auto?'Auto · review':a.example?'Pilot example':'Manual')+'</small></h2><label class=row>Opacity<input id=alpha type=range min=0 max=1 step=.05 value="'+(a.opacity??1)+'"></label>'+
 (m.unstable?'<p class=warn>Unstable radius · excluded by default</p>':'')+
 (m.radius?val('Radius','<span class=hero>'+fmt(m.radius)+' px</span>')+val('Centre',fmt(m.cx,1)+', '+fmt(m.cy,1))+val('R / width',fmt(m.radius/w,3))+val('Width / R',fmt(w/m.radius,3)):'')+
 Object.entries({x:'X',y:'Y',length:'Path · px',angle:'Angle · °',coverage:'Coverage · °',arc:'Fitted arc · px',rmse:'RMS error · px',radiusSD:'Radius SD · px',sensitivity:'Sensitivity · %',curvature:'1/R · px⁻¹',localMean:'Local |κ| · px⁻¹',localSD:'SD of |κ|',area:'Area · px²',major:'Major axis',minor:'Minor axis',fitLength:'Fit length'}).map(([k,label])=>m[k]!=null?val(label,fmt(m[k],['curvature','localMean','localSD'].includes(k)?6:2)):'').join('')+
 (m.profile?'<svg viewBox="0 0 260 48"><polyline fill="none" stroke="#009d90" stroke-width="2" points="'+m.profile.map((v,i)=>[i*8,46-42*v/(Math.max(...m.profile)||1)].join(',')).join(' ')+'"/></svg><small>Local |κ| along trace · relative scale</small>':'')+
 (a.p.length>=3?'<p>Refit or classify</p><select id=refit>'+['Arc','Life','Head','Heart','Spline','Parabola','Sine','Ellipse','Curve'].map(k=>'<option '+(a.k===k?'selected':'')+'>'+k+'</option>').join('')+'</select> <button id=applyFit>Apply</button>':'')
 alpha.oninput=()=>{a.opacity=+alpha.value;draw()};alpha.onchange=()=>save()
 if(m.radiusSD!=null){
 let box=document.createElement('label')
 box.className='val';box.textContent='Trace noise σ · px'
 let noise=document.createElement('input');noise.type='number';noise.min=.1;noise.max=20;noise.step=.5;noise.value=a.noise??2;noise.style.width='74px'
 noise.onchange=()=>{checkpoint();a.noise=Math.max(.1,Math.min(20,+noise.value));save()}
 box.append(noise);metrics.append(box)
 }
 if($('applyFit'))applyFit.onclick=()=>{if(refit.value==='Ellipse'&&a.p.length<5)return alert('Select at least five points');checkpoint();a.k=refit.value;a.auto=false;a.color=colors[a.k]||a.color;save()}
 let others=A.map((b,i)=>[b,i]).filter(([b,i])=>i!==sel&&b.m?.radius)
 if(!m.radius||!others.length)return
 compare.innerHTML='<h2>Compare circles</h2><select id=other>'+others.map(([b,i])=>'<option value='+i+'>'+esc(b.k)+' #'+(i+1)+'</option>').join('')+'</select><div id=pair></div>'
 other.onchange=()=>{let b=A[other.value].m,d=Math.hypot(m.cx-b.cx,m.cy-b.cy)
 pair.innerHTML=val(a.k+' / '+A[other.value].k,fmt(m.radius/b.radius,4))+val('Centre distance',fmt(d)+' px')+val('Radius sum',fmt(m.radius+b.radius))+val('Centre bearing',fmt(Math.atan2(b.cy-m.cy,b.cx-m.cx)*180/Math.PI)+'°')+val('Relation',d>m.radius+b.radius?'Separate':d<Math.abs(m.radius-b.radius)?'Nested':'Intersecting')}
 other.onchange()
}
function show(html){content.innerHTML=html;modal.showModal()}
help.onclick=()=>show('<h2>Workspace controls</h2><p>1 Life · 2 Head · 3 Heart · V Edit · L Line · C Circle · A Fit arc · P Point · E Ellipse · G Angle</p><p>Click along a trace and press Enter, or drag and release. Esc cancels. Circle uses centre and rim. Ellipse uses opposite corners. Angle uses the middle vertex. Use More for anatomical lengths.</p><p>Drag the centre or right rim handle to move or scale the entire trace. Drag individual points to correct it. Space + drag pans. [ ] changes specimen. Delete removes a layer. Ctrl Z / Y undoes or redoes.</p>')
window.onkeydown=e=>{
 if(modal.open||workspace.hidden||e.target.matches('input,textarea,select'))return
 let k=e.key.toLowerCase()
 if(e.ctrlKey){if(['z','y'].includes(k)){e.preventDefault();(k==='z'?undo:redo).click()}return}
 if(k===' '){space=true;e.preventDefault()}
 if(k==='enter'){e.preventDefault();finish()}
 if(k==='delete'&&sel>=0)remove(sel)
 if(k==='['||k===']'){let j=ids.indexOf(id)+(k===']'?1:-1);if(ids[j]){offset=Math.floor(j/30)*30;openHand(ids[j])}}
 let t=({1:'Life',2:'Head',3:'Heart',v:'Edit',l:'Line',c:'Circle',a:'Arc',p:'Point',e:'Ellipse',g:'Angle',escape:'Edit'})[k];if(t)tool(t)
}
window.onkeyup=()=>space=false
function download(file,str,type='text/plain'){
 let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([str],{type}));a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
function csvOut(rows,file){
 let keys=[...new Set(rows.flatMap(r=>Object.keys(r)))]
 download(file,[keys,...rows.map(r=>keys.map(k=>r[k]??''))].map(row=>row.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(',')).join('\r\n'),'text/csv')
}
function flat(n){return (records[n]||[]).map((a,i)=>({image:n,layer:i+1,type:a.k,automatic:!!a.auto,...Object.fromEntries(Object.entries(a.m||{}).filter(([k,v])=>!Array.isArray(v)))}))}
exportBtn.onclick=async()=>{
 await queue
 show('<h2>Export locally</h2><p>Keep biometric files private.</p><button id=png>Annotated PNG</button><button id=single>Specimen CSV</button><button id=allcsv>All layers CSV</button><button id=backup>Project JSON</button>')
 png.onclick=()=>{let c=document.createElement('canvas');draw(c);c.toBlob(b=>download(id+'.png',b,'image/png'))}
 single.onclick=()=>csvOut(flat(id),id+'.csv');allcsv.onclick=()=>csvOut(Object.keys(records).flatMap(flat),'measurements.csv')
 backup.onclick=async()=>download('VolarLab.json',JSON.stringify(await (await fetch('/data')).json()),'application/json')
}
async function refresh(){({preliminary,meta,records,log}=await (await fetch('/data')).json())}
refresh().then(()=>{if(!Object.values(meta).some(r=>r.aspectOfHand.includes('palmar')))side.value='';browse();if(ids.length)openHand(ids[0]);else $('nameplate').textContent='Add JPG files to Hands and restart VolarLab'})


function preview(a){
 let p=a.p,n=p.length
 if(a.k==='Circle'&&n===2)return {cx:p[0][0],cy:p[0][1],radius:dist(...p)}
 if(n<3||!['Life','Head','Heart','Arc','Candidate'].includes(a.k))return {}
 let x=p.reduce((s,q)=>s+q[0],0)/n,y=p.reduce((s,q)=>s+q[1],0)/n
 let xx=0,yy=0,xy=0,xb=0,yb=0
 for(let q of p){let u=q[0]-x,v=q[1]-y,b=(u*u+v*v)/2;xx+=u*u;yy+=v*v;xy+=u*v;xb+=u*b;yb+=v*b}
 let det=xx*yy-xy*xy
 if(det<1e-6)return {}
 let cx=x+(xb*yy-yb*xy)/det,cy=y+(yb*xx-xb*xy)/det
 return {cx,cy,radius:p.reduce((s,q)=>s+dist(q,[cx,cy]),0)/n}
}
