const namesR=['Life','Head','Heart'],pairsR=[['Head','Life'],['Heart','Life'],['Head','Heart']],palette=['#007f75','#bf6900','#cf3c68']
let excluded=new Set(),reverseR=[false,false,false],selectedR=1
relations.innerHTML='<h1>Mathematical relationships <small>Exploratory · 11K Hands grouped by participant</small></h1><div class=row id=rcontrols>'+
 menu('sourceR',['Screened pairs','11K Hands','Preliminary manual'])+menu('styleR',['Histogram + density','Density','Box plots'])+
 '<label>Min arc ° <input type=number id=covR value=40 min=0></label><label>Max RMS px <input type=number id=errR value=10 min=0></label><label>Max SD % <input type=number id=sdR value=20 min=0></label><label><input id=unstableR type=checkbox> Allow unstable</label><button id=relax>Preview all fits</button><button id=strict>Reset quality</button><label>Band ± % <input id=tol type=number min=0 max=100 value=5></label><label>Custom <input type=number id=custom min=0 step=any></label><button id=rCSV>Export CSV</button><button id=rReport>Save analysis</button></div><section id=resultsR></section>'
rcontrols.onchange=relationships
relax.onclick=()=>{covR.value=0;sdR.value=errR.value=100000;unstableR.checked=true;relationships()}
strict.onclick=()=>{covR.value=40;sdR.value=20;errR.value=10;unstableR.checked=false;relationships()}
const avgSD=a=>a.length>1?Math.sqrt(a.reduce((s,x)=>s+(x-mean(a))**2,0)/(a.length-1)):NaN
function summaryR(a){return 'n '+a.length+' · mean '+fmt(mean(a),3)+' · median '+(a.length?fmt(quant(a,.5),3):'—')+' · SD '+fmt(avgSD(a),3)}
function relationships(){
 const screened=sourceR.selectedIndex===0,manual=sourceR.selectedIndex===2,refs=[...new Set([1,1.5,1.618,2,+custom.value].filter(v=>v>0))],band=Math.min(1,Math.max(0,+tol.value/100))
 let data=manual?(preliminary||[]).map((r,i)=>({...r,key:'trial'+i})):Object.entries(records).map(([image,aa])=>{
 let r={image,key:image,participant:meta[image].id,wave:aa.find(a=>a.k==='Width')?.wave,Width:aa.find(a=>a.k==='Width')?.m?.length}
 for(let k of namesR){
 let a=aa.find(a=>(!screened||a.screened)&&a.k===k&&a.m?.radius&&a.m.coverage>=+covR.value&&a.m.rmse<=+errR.value&&a.m.sensitivity<=+sdR.value&&(unstableR.checked||!a.m.unstable))
 if(a)r[k]=a.m.radius}
 return r
 }).filter(r=>namesR.some(k=>r[k]))
 data.sort((a,b)=>namesR.filter(k=>b[k]).length-namesR.filter(k=>a[k]).length||a.image.localeCompare(b.image))
 if(!manual)data=data.filter((r,i)=>data.findIndex(t=>t.participant===r.participant)===i)
 let rows=data.filter(r=>!excluded.has(r.key))
 let pairs=pairsR.map((p,i)=>reverseR[i]?p.slice().reverse():p)
 const txt=(x,y,s)=>'<text x="'+x+'" y="'+y+'" text-anchor="middle">'+esc(s)+'</text>'
 const svg=s=>'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 224" font-family="Segoe UI, sans-serif" font-size="11" fill="#466074">'+s+'</svg>'
 const dot=(r,x,y,c,v)=>'<circle data-r="'+data.indexOf(r)+'" cx="'+x+'" cy="'+y+'" r="4.6" stroke="white" fill="'+c+'" opacity=".86"><title>'+esc(r.image)+' · '+v+'</title></circle>'
 const card=(title,s)=>'<section class=card><h2>'+title+'</h2>'+s+'</section>'
 const values=(rows,fn)=>rows.map(fn).filter(finite)
 function distribution(fn,i,ratio=false){
 let rr=rows.filter(r=>finite(fn(r))),a=rr.map(fn),n=a.length,c=palette[i]
 let pre='<p>Before · '+summaryR(values(data,fn))+'</p><b>'+summaryR(a)+'</b>'
 if(!n)return pre+'<p>No qualifying values</p>'
 let lo=Math.min(...a,...(ratio?refs:[Infinity])),hi=Math.max(...a,...(ratio?refs:[-Infinity])),pad=(hi-lo||hi||1)*.1
 lo=Math.max(0,lo-pad);hi+=pad
 let span=hi-lo,x=v=>26+308*(v-lo)/span,s='',bins=Math.max(3,Math.ceil(Math.sqrt(n))),bw=span/bins
 if(ratio)refs.forEach(v=>{s+='<rect fill="#fcb633" opacity=".14" x="'+x(v*(1-band))+'" width="'+(x(v*(1+band))-x(v*(1-band)))+'" y="24" height="160"/><path stroke="#b48530" stroke-dasharray="3 4" d="M'+x(v)+' 24v160"/>'+txt(x(v),v===1.5?11:22,v)})
 let h=Math.max(1.06*(avgSD(a)||0)*n**(-.2),span/100),grid=Array.from({length:151},(_,j)=>lo+j*span/150)
 let kde=(v,h)=>mean(a.map(t=>Math.exp(-.5*((t-v)/h)**2)))/(h*2.50663)
 let density=grid.map(v=>kde(v,h)),f=Array(bins).fill(0)
 for(let v of a)f[Math.min(bins-1,Math.floor((v-lo)/bw))]+=1/n/bw
 let max=Math.max(...density,...f),y=v=>180-140*v/max
 if(styleR.selectedIndex===2){
 let [l,q,m,t,u]=[0,.25,.5,.75,1].map(p=>x(quant(a,p)))
 s+='<path d="M'+l+' 105H'+u+'" stroke="'+c+'"/><rect x="'+q+'" y="73" width="'+(t-q)+'" height="64" fill="'+c+'" opacity=".35"/><path stroke="'+c+'" stroke-width="3" d="M'+m+' 73v64 M'+l+' 95v20 M'+u+' 95v20"/>'
 }else{
 if(!styleR.selectedIndex)f.forEach((v,j)=>s+='<rect fill="'+c+'" opacity=".26" x="'+x(lo+j*bw)+'" width="'+(308/bins-1)+'" y="'+y(v)+'" height="'+(180-y(v))+'"/>')
 if(n>=3)s+='<polyline stroke="'+c+'" stroke-width="2" fill="none" points="'+density.map((v,j)=>x(grid[j])+','+y(v)).join(' ')+'"/>'
 }
 for(let j=0;j<=4;j++)s+=txt(26+j*77,218,fmt(lo+span*j/4,3))
 rr.forEach((r,j)=>s+=dot(r,x(a[j]),187+j%3*6,c,fmt(a[j],4)))
 let modes=[]
 if(n>=50&&avgSD(a)>0){
 let peaks=h=>grid.filter((v,j)=>j>0&&j<150&&kde(v,h)>kde(grid[j-1],h)&&kde(v,h)>kde(grid[j+1],h)&&a.filter(t=>Math.abs(t-v)<h).length>=.1*n)
 let broad=peaks(h*1.35)
 modes=peaks(h).filter(v=>broad.some(t=>Math.abs(t-v)<h))}
 return pre+svg(s)+(ratio?'<p>'+(modes.length>1?'Candidate modes near '+modes.map(v=>fmt(v,3)).join(', ')+' · replicate independently':n<50?'Cluster screening withheld below n = 50':'No persistent multimodality detected')+'</p>':'')
 }
 let html='<p>'+(manual?'Imported manual traces. Independence unknown. Compare ratios only, since pixel scales differ. Quality filters do not apply. '+(data.length?'':'No readable all_11_tests.csv found.'):'Click any dot to open the palm. Missing creases are omitted. Use Preview all fits to examine shallow arcs. Quality filters apply per crease.')+'</p><h2>Radius ratios</h2><div class=cards>'
 html=html.slice(0,-17)
 const overview=screened?pairedFigure(rows,pairs,refs,band,data):''
 if(screened)html='<div class="stripplot overview"><button id="allPairs">Export three plots SVG</button>'+overview+'</div>'+html
 const normal=screened?normalizedPlot(rows,data):{}
 if(screened)html=normal.html+html
 let [num,den]=pairs[selectedR],shown=rows.filter(r=>r[num]&&r[den]),vv=shown.map(r=>r[num]/r[den])
 let height=160+shown.length*32,limit=Math.max(4,...refs.map(v=>v*1.1)),pos=v=>137+Math.min(v/limit,1)*660
 let strip='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 930 '+height+'" font-family="Segoe UI, sans-serif" font-size="14" fill="#192f44"><rect width="930" height="'+height+'" fill="white"/><text x="24" y="28" font-size="19" font-weight="600">'+num+' / '+den+'   ·   '+(manual?'Manual CSV':'11K Hands')+'</text>'+txt(530,27,summaryR(vv))+
 '<text x="24" y="55" font-size="13">Exploratory · ±'+fmt(band*100)+'% bands · amber marks unstable fits · arrows indicate clipped values</text>'
 for(let j=0;j<=4;j++)strip+=txt(pos(j*limit/4),height-12,fmt(j*limit/4))
 refs.forEach((v,j)=>{
 let c=['#009889','#a47632','#ef8500','#6871ed','#be337e'][j]
 strip+='<g fill="'+c+'"><rect opacity=".09" x="'+pos(v*(1-band))+'" y="101" width="'+(pos(v*(1+band))-pos(v*(1-band)))+'" height="'+(height-134)+'"/><path stroke="'+c+'" stroke-width="2" stroke-dasharray="6 5" d="M'+pos(v)+' 101V'+(height-33)+'"/>'+txt(pos(v),j%2?95:78,v===1.618?'φ':v)+'</g>'})
 shown.forEach((r,j)=>{
 let v=vv[j],y=118+32*j,bad=!manual&&records[r.image].some(a=>[num,den].includes(a.k)&&a.m.unstable)
 strip+='<path stroke="#dce4ea" d="M137 '+y+'H797"/>'+txt(69,y+5,r.image.replace('.jpg',''))+dot(r,pos(v),y,bad?'#c27912':'#295d7c',fmt(v,4))+'<text x="'+(pos(v)+12)+'" y="'+(y+5)+'">'+v.toFixed(2)+(v>limit?' →':'')+'</text>'})
 strip+='</svg>'
 html+='<div class=stripplot>'+menu('stripRatio',pairs.map(p=>p.join(' / ')))+' <button id=stripExport>Export dot plot SVG</button>'+strip+'</div>'


 html+='<div class=cards>'
 pairs.forEach(([a,b],i)=>html+=card(a+' / '+b+' <button data-rev="'+i+'">⇄ Reverse</button>',distribution(r=>r[a]/r[b],i,true)))
 html+='</div><h2>Reference frequency · observed vs continuous null</h2><p>Observed within ±'+fmt(band*100)+'% of each reference. Expected counts use a fitted normal distribution of log ratios, a smooth baseline with no preferred constants. Estimates require 30 participants and variable ratios. Bands can overlap. These are exploratory counts, not significance tests.</p><div class=cards>'
 let counts=[]
 pairs.forEach(([a,b],i)=>{
 let v=values(rows,r=>r[a]/r[b]),logs=v.map(Math.log),mu=mean(logs),sd=avgSD(logs)
 function cdf(t){if(t<=0)return 0;let z=(Math.log(t)-mu)/sd,u=Math.abs(z),k=1/(1+.2316419*u),p=Math.exp(-u*u/2)/Math.sqrt(2*Math.PI)*k*(.31938153+k*(-.356563782+k*(1.781477937+k*(-1.821255978+k*1.330274429))))
 return z>0?1-p:p}
 html+=card(a+' / '+b,'<small>Reference · observed / expected</small>'+refs.map(t=>{
 let obs=v.filter(x=>Math.abs(x-t)<=t*band+1e-12).length,exp=v.length>=30&&sd>0?v.length*(cdf(t*(1+band))-cdf(t*(1-band))):NaN
 counts.push({a,b,t,obs,exp,n:v.length});return val(t,obs+' / '+fmt(exp,1))}).join(''))})
 html+='</div>'
 if(!manual){html+='<h2>Pairwise radii · image pixels</h2><div class=cards>'
 pairs.forEach(([a,b],i)=>{
 let rr=rows.filter(r=>r[a]&&r[b]),u=rr.map(r=>r[a]),v=rr.map(r=>r[b]),mx=Math.max(...u)*1.05,my=Math.max(...v)*1.05
 let corr=mean(u.map((x,j)=>(x-mean(u))*(v[j]-mean(v))))*rr.length/(rr.length-1)/avgSD(u)/avgSD(v)
 let s='<path stroke="#a1b5c3" fill="none" d="M45 15v175h293"/>'+txt(24,18,fmt(my,0))+txt(45,206,0)+txt(320,206,fmt(mx,0))+txt(185,220,a)+txt(22,108,b)
 rr.forEach(r=>s+=dot(r,45+290*r[a]/mx,190-170*r[b]/my,palette[i],fmt(r[a])+', '+fmt(r[b])))
 html+=card(a+' × '+b,'n '+rr.length+' · Pearson r '+fmt(rr.length>=3?corr:NaN,3)+svg(s))})
 html+='</div>'
 for(let t of [0,1]){
 html+='<h2>'+(t?'Dimensionless curvature · width / radius':'Normalized radius · radius / palm width')+'</h2><div class=cards>'
 namesR.forEach((k,i)=>html+=card(k,distribution(r=>t?r.Width/r[k]:r[k]/r.Width,i)))
 html+='</div>'}
 }
 let complete=rows.filter(r=>namesR.every(k=>r[k])),s='<path fill="#edf6f5" stroke="#76a39c" d="M180 24L54 195H306Z"/>'+txt(180,14,'Life')+txt(55,212,'Head')+txt(306,212,'Heart')
 for(let r of complete){let sum=r.Life+r.Head+r.Heart;s+=dot(r,(180*r.Life+54*r.Head+306*r.Heart)/sum,195-171*r.Life/sum,palette[0],namesR.map(k=>fmt(r[k]/sum,3)).join(' / '))}
 let ranked=complete.filter(r=>r.Width).sort((a,b)=>Math.max(...namesR.map(k=>a[k]/a.Width))-Math.max(...namesR.map(k=>b[k]/b.Width)))
 html+='<div class=cards>'+card('Share of total radius · n '+complete.length,svg(s))+card('Smallest maximum R / width','<p>Complete triples, ranked by the largest of the three normalized radii. Lower values indicate all three are small relative to width. Check repeat photos before inferring consistency.</p>'+ranked.slice(0,10).map(r=>val(esc(r.image),fmt(Math.max(...namesR.map(k=>r[k]/r.Width)),3))).join(''))+'</div>'
 html+='<h2>Specimen exclusions</h2><p>Exclusions affect this dashboard only. Values in pixels unless imported in other units.</p><table><tr><th>Exclude</th><th>Image</th><th>Life</th><th>Head</th><th>Heart</th><th>Width</th></tr>'+data.map((r,j)=>'<tr><td><input data-ex="'+j+'" type=checkbox '+(excluded.has(r.key)?'checked':'')+'></td><td><button data-r="'+j+'">'+esc(r.image)+'</button></td>'+[...namesR,'Width'].map(k=>'<td>'+fmt(r[k])+'</td>').join('')+'</tr>').join('')+'</table>'
 resultsR.innerHTML=html
 if(normal.svg)exportNormalized.onclick=()=>download('normalized-heart-life.svg',normal.svg,'image/svg+xml')
 if(screened)allPairs.onclick=()=>download('screened-pairs.svg',overview,'image/svg+xml')
 stripRatio.selectedIndex=selectedR
 stripRatio.onchange=()=>{selectedR=stripRatio.selectedIndex;relationships()}
 stripExport.onclick=()=>download('dotplot.svg',strip,'image/svg+xml')
 resultsR.querySelectorAll('[data-ex]').forEach(e=>e.onchange=()=>{let k=data[e.dataset.ex].key;excluded.has(k)?excluded.delete(k):excluded.add(k);relationships()})
 resultsR.querySelectorAll('[data-rev]').forEach(e=>e.onclick=()=>{let j=e.dataset.rev;reverseR[j]=!reverseR[j];relationships()})
 resultsR.querySelectorAll('[data-r]').forEach(e=>e.onclick=async()=>{
 let r=data[e.dataset.r];if(manual)return show('<h2>Exploratory manual measurement</h2>'+esc(r.image)+namesR.map(k=>val(k,fmt(r[k]))).join(''))
 tabs[0].click();extend.checked=true;await openHand(r.image);A.forEach(a=>{if(colors[a.k])a.hide=false});render()})
 rCSV.onclick=()=>csvOut(rows.map(r=>({...r,...Object.fromEntries(pairs.map(([a,b])=>[a+'/'+b,fmt(r[a]/r[b],8)])),...Object.fromEntries(namesR.flatMap(k=>[[k+'/width',fmt(r[k]/r.Width,8)],['width/'+k,fmt(r.Width/r[k],8)]]))})),'ratios.csv')
 rReport.onclick=()=>download('relationships.json',JSON.stringify({exploratory:true,settings:Object.fromEntries([...rcontrols.querySelectorAll('input,select')].map(e=>[e.id,e.type==='checkbox'?e.checked:e.value])),normalized:normal.summary,pairs,counts,data,excluded:[...excluded],rows,method:'Lognormal ratio null fitted to sample log mean and SD. '},null,2),'application/json')
}
