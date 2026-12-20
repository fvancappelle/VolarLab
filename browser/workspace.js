const photos=new Map(),sessionAngles=new Map()
let busy=false
function notice(s){$('notice').textContent=s}
function lock(v){
 busy=v
 for(let el of [detect,$('choose'),$('picker'),$('clearAll')])el.disabled=v||(!id&&el===detect)
}
function verifyQC(){
 let traces=A.filter(a=>colors[a.k])
 $('checkPane').hidden=!traces.length
 if(!traces.length)return
 $('qcList').innerHTML=traces.map((a,j)=>'<div class="qcRow"><label><input type="checkbox" data-approve="'+j+'" '+(a.screened?'checked':'')+'> '+a.k+'</label><span>'+ (a.m?.radius?fmt(a.m.radius,1)+' px':'—')+'</span></div><small>'+(a.auto? (a.edited?'Edited · check again':a.checks+'/3 runs · '+(a.qc||'Consistent')):'Manual')+(a.m?.unstable?' · Unstable radius':'')+'</small>').join('')
 $('qcList').querySelectorAll('input').forEach(box=>box.onchange=()=>{checkpoint();traces[+box.dataset.approve].screened=box.checked;save()})
 let html=''
 for(let [a,b] of [['Head','Life'],['Heart','Life'],['Head','Heart']]){
  let x=traces.find(q=>q.k===a),y=traces.find(q=>q.k===b)
  if(x?.m?.radius&&y?.m?.radius)html+=val(a+' / '+b,fmt(x.m.radius/y.m.radius,3)+(x.m.unstable||y.m.unstable?' *':''))
 }
 $('ratios').innerHTML=html?'<h3>Preview ratios</h3>'+html+'<small>* Unstable fit. Inspect before use.</small>':''
}
async function loadFiles(fileList){
 if(busy)return
 lock(true)
 try{
  let names=[],bad=0,dupes=0
  for(let f of fileList){
   if(!['image/jpeg','image/png','image/webp'].includes(f.type)||f.size>25*1024*1024){bad++;continue}
   let key=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await f.arrayBuffer()))).map(n=>n.toString(16).padStart(2,'0')).join('')
   let n=[...photos.keys()].find(n=>meta[n].key===key)
   if(n){dupes++;names.push(n);continue}
   let url=URL.createObjectURL(f),im=new Image();im.src=url
   try{await im.decode();if(im.naturalWidth*im.naturalHeight>50000000)throw Error()}catch{URL.revokeObjectURL(url);bad++;continue}
   n='Palm '+String(photos.size+1).padStart(2,'0')
   photos.set(n,url)
   meta[n]={id:n,aspectOfHand:'palmar unknown',gender:'unknown',age:'',key}
   names.push(n)
  }
  if(names.length){
   search.value='';scope.selectedIndex=0;side.value='';offset=0
   $('empty').hidden=true;$('stage').classList.remove('waiting')
   await openHand(names[0]);await photo.decode()
  }
  notice([names.length?'Choose Analyze palm or draw a crease.':'',bad?bad+' unreadable or oversized.':'',dupes?dupes+' already open.':''].filter(Boolean).join(' '))
 }finally{lock(false);$('picker').value=''}
}
$('picker').onchange=e=>loadFiles([...e.target.files])
$('choose').onclick=$('start').onclick=()=>$('picker').click()
window.ondragover=e=>{e.preventDefault()}
window.ondrop=e=>{e.preventDefault();if(!workspace.hidden)loadFiles([...e.dataTransfer.files])}
$('clearAll').onclick=()=>{
 if(!photos.size||!confirm('Clear all images, layers and notes from this tab? Export first to keep your measurements.'))return
 for(let url of photos.values())URL.revokeObjectURL(url)
 location.reload()
}
detect.onclick=async()=>{
 if(!id||busy)return
 let n=id,start=version
 lock(true);detect.textContent='Analyzing…'
 try{
  await photo.decode()
  let r=await analyze(photo,notice)
  if(n!==id||start!==version){notice('Image or layers changed. Run again.');return}
  let fresh=r.layers.filter(a=>!A.some(b=>a.k===b.k))
  sessionAngles.set(id,r.angle)
  flip=Math.cos(r.angle)<0?-1:1
  if(fresh.length){
   checkpoint();A.push(...fresh);sel=A.findIndex(a=>colors[a.k]);tool('Edit');save()
  }
  frame(true)
  let count=fresh.filter(a=>colors[a.k]).length
  notice([count?count+' new crease proposals. Check each trace.':'No new crease proposed. Existing layers kept.',...r.issues].join(' · '))
 }catch(e){console.error(e);notice(e.message||'Analysis unavailable. Trace manually.')}
 finally{lock(false);detect.textContent='Analyze palm'}
}
function localSave(name,arr){
 for(let a of arr)if(!a.m||!a.m.length||a.m.cx!=null&&a.m.curvature==null)a.m=measureLayer(a)
 log.unshift([new Date().toISOString(),name+' · '+arr.length+' layers'])
 return arr
}
function boot(){meta={};records={};preliminary=[];log=[];side.value='';browse();lock(false)}
boot()

