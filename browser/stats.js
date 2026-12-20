const tabs=[...document.querySelectorAll('nav button')]
tabs.forEach((b,i)=>b.onclick=async()=>{
 await queue
 tabs.forEach((el,j)=>{el.classList.toggle('active',i===j);[workspace,population,relations,journal][j].hidden=i!==j})
 if(i===1)plot()
 if(i===2)relationships();if(i===3){await refresh();entries.innerHTML=log.map(([t,s])=>'<div><small>'+t+' UTC</small> '+esc(s)+'</div>').join('')}
})
add.onclick=async()=>{if(note.value.trim()){await post('note',note.value);note.value='';tabs[3].click()}}
const vars=['Life','Heart','Head','Head/Life','Heart/Life','(Head+Life)/Heart','Width','Palm','Finger','Finger/Palm','Life/Width','Width/Life','Head/Width','Heart/Width','Age','Candidate','Circle','Arc','Life error','Life sensitivity']
function menu(key,opts){return '<select id="'+key+'">'+opts.map(o=>'<option>'+o+'</option>').join('')+'</select>'}
filters.innerHTML=menu('kind',['Histogram','Scatter','Left vs right'])+' X '+menu('vx',vars)+' Y '+menu('vy',vars)+menu('unit',['Participant','Hand','Photo'])+menu('lr',['Both sides','left','right'])+menu('sex',['All genders','male','female'])+
 '<label>Max RMS <input id=maxerr type=number min=0 value=10></label><label>Max SD % <input id=maxsd type=number value=20></label><label><input id=weak type=checkbox> Include unstable</label><label>Reference <input id=reference list=refs type=number value=1 step=any></label><datalist id=refs><option>1</option><option>1.5</option><option>1.618</option><option>2</option></datalist><button id=report>Report JSON</button><button id=fig>SVG</button><button id=tableCSV>CSV</button>'
vx.value='Life';vy.value='Heart';unit.selectedIndex=2;unit.hidden=lr.hidden=sex.hidden=true;kind.options[2].hidden=true;filters.onchange=plot
const mean=a=>a.reduce((s,v)=>s+v,0)/a.length,finite=Number.isFinite
function quant(a,q){let s=a.slice().sort((x,y)=>x-y),i=(s.length-1)*q;return s[Math.floor(i)]+(s[Math.ceil(i)]-s[Math.floor(i)])*(i%1)}
function row(n){
 let r=meta[n],o={image:n,participant:r.id,side:r.aspectOfHand.split(' ').pop(),Age:+r.age||undefined}
 for(let a of records[n]){
 let m=a.m||{}
 if((colors[a.k]&&!a.screened)||(!weak.checked&&m.unstable)||m.rmse>+maxerr.value||m.sensitivity>+maxsd.value)continue
 if(o[a.k]!=null)continue
 o[a.k]=m.radius??(['Diameter','Width','Palm','Finger'].includes(a.k)?m.length:undefined)
 if(a.k==='Life'){o['Life error']=m.rmse;o['Life sensitivity']=m.sensitivity}
 }
 for(let k of vars.filter(k=>k.includes('/'))){let [a,b]=k.split('/');o[k]=(a.startsWith('(')?o.Head+o.Life:o[a])/o[b]}
 return o
}
function plot(){
 let x=vx.value,y=vy.value,paired=kind.selectedIndex===2,hist=kind.selectedIndex===0
 let raw=Object.keys(records).filter(n=>records[n].length&&(!sex.selectedIndex||meta[n].gender===sex.value)&&(paired||!lr.selectedIndex||meta[n].aspectOfHand.includes(lr.value))).map(row)
 let groups=new Map()
 for(let r of raw){
 let k=paired||!unit.selectedIndex?r.participant:unit.selectedIndex===1?r.participant+r.side:r.image
 if(!groups.has(k))groups.set(k,[])
 groups.get(k).push(r)}
 let rows=[]
 for(let g of groups.values()){
 let a=g.find(r=>finite(r[x])&&(!paired?r[y]!=null&&finite(r[y])||hist:r.side==='left'))
 let b=paired?g.find(r=>finite(r[x])&&r.side==='right'):a
 if(a&&b)rows.push({...a,Y:paired?b[x]:b[y],other:b.image})
 }
 let N=rows.length,X=rows.map(r=>r[x]),Y=rows.map(r=>r.Y)
 stats.innerHTML=chart.innerHTML=matrix.innerHTML=''
 report.disabled=fig.disabled=tableCSV.disabled=!N
 if(!N){stats.textContent='No approved measurements for this selection. Check traces in Workspace first. Check variables, quality thresholds and available traces.';return}
 let mu=mean(X),sd=N>1?Math.sqrt(X.reduce((s,v)=>s+(v-mu)**2,0)/(N-1)):null,q=p=>quant(X,p),iq=q(.75)-q(.25)
 let seed=127,rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
 let boot=(paired||!unit.selectedIndex)&&N>=5?Array.from({length:1000},()=>mean(X.map(()=>X[Math.floor(rand()*N)]))):[]
 let summary={N,Mean:mu,Median:q(.5),SD:sd,Q1:q(.25),Q3:q(.75),Outliers:X.filter(v=>v<q(.25)-1.5*iq||v>q(.75)+1.5*iq).length}
 if(boot.length){summary.low95=quant(boot,.025);summary.high95=quant(boot,.975)}
 if(paired)summary.meanLeftMinusRight=mu-mean(Y)
 stats.innerHTML=Object.entries(summary).map(([k,v])=>'<div><small>'+k+'</small><b>'+fmt(v,3)+'</b></div>').join('')
 let lo=Math.min(...X),hi=Math.max(...X),bottom=Math.min(...Y),top=Math.max(...Y)
 if(lo===hi){lo-=1;hi+=1}
 if(bottom===top){bottom-=1;top+=1}
 let sx=v=>75+860*(v-lo)/(hi-lo),sy=v=>340-295*(v-bottom)/(top-bottom)
 let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 410" font-family="Segoe UI, sans-serif" font-size="14" fill="#284459"><rect width="1000" height="410" fill="white"/>'
 let label=(a,b,t)=>'<text x="'+a+'" y="'+b+'" text-anchor="middle">'+t+'</text>'
 let bins=Math.ceil(Math.sqrt(N)),width=(hi-lo)/bins
 if(hist){
 let freq=Array(bins).fill(0)
 X.forEach(v=>freq[Math.min(bins-1,Math.floor((v-lo)/width))]++)
 bottom=0;top=Math.max(...freq)*1.15
 freq.forEach((f,i)=>svg+='<rect fill="#49bcae" x="'+(sx(lo+i*width)+1)+'" width="'+(860/bins-2)+'" y="'+sy(f)+'" height="'+(340-sy(f))+'"/>')
 let h=Math.max(width*.5,1.06*sd*N**(-.2))
 svg+='<polyline stroke="#124068" stroke-width="2.5" fill="none" points="'+Array.from({length:151},(_,i)=>{let v=lo+i*(hi-lo)/150;return sx(v)+','+sy(X.reduce((s,j)=>s+Math.exp(-.5*((v-j)/h)**2),0)*width/h/2.50663)}).join(' ')+'"/>'
 }
 for(let i=0;i<=5;i++){
 let v=bottom+(top-bottom)*i/5,u=lo+(hi-lo)*i/5
 svg+=label(36,sy(v)+4,fmt(v))+label(sx(u),367,fmt(u))+'<path stroke="#7894ab" opacity=".22" d="M75 '+sy(v)+'h860"/>'}
 if(+reference.value>=lo&&+reference.value<=hi)svg+='<path stroke="#c7770b" stroke-dasharray="6 4" d="M'+sx(+reference.value)+' 35v305"/>'
 rows.forEach((r,i)=>{
 let outlier=X[i]<q(.25)-1.5*iq||X[i]>q(.75)+1.5*iq
 svg+='<circle data-index="'+i+'" cx="'+sx(X[i])+'" cy="'+(hist?334-rand()*12:sy(Y[i]))+'" r="5" fill="'+(outlier?'#ed6545':'#106193')+'" opacity=".72"><title>'+esc(r.image)+' · '+fmt(X[i],3)+(hist?'':' / '+fmt(Y[i],3))+'</title></circle>'})
 chart.innerHTML=svg+label(500,397,paired?'Left '+x:x)+label(500,22,hist?'Count · Gaussian density scaled to counts':paired?'Right '+x:y)+'</svg><p>Click a point to inspect '+(paired?'the left image, Shift-click for right':'its image')+'. Orange points lie beyond 1.5 × IQR on X. First qualifying photo per selected unit. Summary describes X. Repeated photos may come from the same participant. No reference is presumed significant.</p>'
 chart.querySelectorAll('circle').forEach(el=>el.onclick=e=>{let r=rows[el.dataset.index];tabs[0].click();openHand(e.shiftKey?r.other:r.image)})
 let keys=vars.filter(k=>rows.some(r=>finite(r[k])))
 let corr={}
 matrix.innerHTML='<h2>Pearson correlations · pairwise complete</h2><table><tr><th></th>'+keys.map(k=>'<th>'+k+'</th>').join('')+'</tr>'+keys.map(k=>'<tr><th>'+k+'</th>'+keys.map(l=>{
 let z=rows.filter(r=>finite(r[k])&&finite(r[l])),a=z.map(r=>r[k]),b=z.map(r=>r[l]),u=mean(a),v=mean(b)
 let c=mean(a.map((j,i)=>(j-u)*(b[i]-v)))/Math.sqrt(mean(a.map(j=>(j-u)**2))*mean(b.map(j=>(j-v)**2)))
 if(z.length<3)c=NaN
 corr[k+' vs '+l]={n:z.length,r:c}
 return '<td title="n='+z.length+'" style="background:rgba('+(c>0?'30,195,169':'243,119,89')+','+(Math.abs(c)||0)*.55+')">'+fmt(c)+'</td>'}).join('')+'</tr>').join('')+'</table>'
 fig.onclick=()=>download('figure.svg',chart.firstElementChild.outerHTML,'image/svg+xml')
 tableCSV.onclick=()=>csvOut(rows,'cohort.csv')
 report.onclick=()=>download('analysis.json',JSON.stringify({dataset:'Local session',exploratory:true,seed:127,settings:Object.fromEntries([...filters.querySelectorAll('input,select')].map(e=>[e.id,e.type==='checkbox'?e.checked:e.value])),summary,corr,rows,annotations:records,log},null,2),'application/json')
}
