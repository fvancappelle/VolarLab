function normalizedPlot(rows,data){
 const eligible=rows.filter(r=>r.Width>0&&r.Heart>0&&r.Life>0)
 const n=eligible.length
 if(!n)return {html:'<p>No hands with both radii and a measured width pass these filters.</p>'}
 const X=eligible.map(r=>r.Life/r.Width),Y=eligible.map(r=>r.Heart/r.Width)
 function corr(x,y){
  if(x.length<3)return NaN
  const mx=mean(x),my=mean(y)
  let a=0,b=0,c=0
  for(let i=0;i<x.length;i++){let u=x[i]-mx,v=y[i]-my;a+=u*v;b+=u*u;c+=v*v}
  return a/Math.sqrt(b*c)
 }
 const W=eligible.map(r=>Math.log(r.Width))
 function residual(k){
  let x=eligible.map(r=>Math.log(r[k])),beta=corr(x,W)*avgSD(x)/avgSD(W)
  return x.map((v,i)=>v-beta*W[i])
 }
 let seed=903
 const boot=[]
 if(n>=8)for(let b=0;b<2000;b++){
  const idx=X.map(()=>Math.floor(n*((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)))
  const v=corr(idx.map(j=>X[j]),idx.map(j=>Y[j]))
  if(finite(v))boot.push(v)
 }
 const summary={n,pearson:corr(X,Y),partialLog:corr(residual('Life'),residual('Heart')),medianRatio:quant(Y.map((v,i)=>v/X[i]),.5),ci:boot.length?[quant(boot,.025),quant(boot,.975)]:[]}
 const f=v=>finite(v)?v.toFixed(3):'—'
 const label=(x,y,t,size=14,w=400,anchor='start',color='#233e50')=>'<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+color+'" text-anchor="'+anchor+'" font-weight="'+w+'">'+esc(t)+'</text>'
 let s='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 680" font-family="Segoe UI, sans-serif"><rect width="940" height="680" fill="white"/>'
 s+=label(36,38,'Heart and life crease radii relative to palm width',24,650)
 s+=label(36,63,'11K Hands    /    '+n+' paired palms    /    One photograph per participant',15,400,'start','#567084')
 const max=Math.ceil(Math.max(...X,...Y)*5.35)/5,side=512
 const px=v=>84+side*v/max,py=v=>602-side*v/max
 for(let j=0;j<=6;j++){
  const v=j*max/6,x=px(v),y=py(v)
  s+='<path stroke="#d7e3eb" d="M84 '+y+'h512 M'+x+' 90v512"/>'
  s+=label(x,625,v.toFixed(2),13,400,'middle')+label(72,y+4,v.toFixed(2),13,400,'end')
 }
 s+='<path stroke="#c77c21" stroke-width="2.2" stroke-dasharray="7 5" d="M84 602L596 90"/>'
 s+=label(340,657,'Life radius / palm width',16,600,'middle')+'<g transform="translate(24 346) rotate(-90)">'+label(0,0,'Heart radius / palm width',16,600,'middle')+'</g>'
 summary.groups=[]
 const col=r=>r.wave===2?'#008574':'#3057ac'
 eligible.forEach((r,j)=>{
  s+='<circle data-r="'+data.indexOf(r)+'" cx="'+px(X[j])+'" cy="'+py(Y[j])+'" r="6.4" fill="'+col(r)+'" fill-opacity=".79" stroke="white" stroke-width="1.2"><title>'+esc(r.image)+' · Life '+f(X[j])+' · Heart '+f(Y[j])+' · Ratio '+f(Y[j]/X[j])+'</title></circle>'
 })
 s+='<rect x="628" y="90" width="285" height="512" rx="14" fill="#f3f7fa"/>'
 s+=label(650,125,'Association',18,650)+label(650,156,'Pearson correlation',14)+label(650,193,f(summary.pearson),32,650)
 s+=label(650,220,boot.length?'95% interval   '+summary.ci.map(f).join(' to '):'Insufficient for interval',14)
 s+=label(650,261,'Correlation adjusted for log width',14)+label(650,294,f(summary.partialLog),25,650)
 s+=label(650,340,'Median heart / life',14)+label(650,374,f(summary.medianRatio),25,650)
 s+='<path stroke="#c77c21" stroke-width="2.2" stroke-dasharray="7 5" d="M650 420h33"/>'
 s+=label(692,425,'Equal radii')+label(650,452,'Above the line, heart is larger.')+label(650,474,'Below it, life is larger.')
 ;['First 50','Additional 50'].forEach((t,i)=>{
  let a=eligible.filter(r=>r.wave===i+1),groupR=corr(a.map(r=>r.Life/r.Width),a.map(r=>r.Heart/r.Width))
  summary.groups.push({wave:i+1,n:a.length,r:groupR})
  s+='<rect x="650" y="'+(510+i*31)+'" width="13" height="13" rx="6" fill="'+col({wave:i+1})+'"/>'+label(675,522+i*31,t+'  ·  n = '+a.length+'  ·  r = '+f(groupR),13)
 })
 s+='</svg>'
 return {svg:s,summary,html:'<div class="stripplot normalized"><button id="exportNormalized">Export scatterplot SVG</button>'+s+'<p>Click a point to inspect its photograph. Width is the manually marked distal palm breadth. The interval resamples participants 2,000 times. The adjusted correlation uses residuals from separate regressions of each log radius on log width. Both measures can be affected by tracing error and selection.</p></div>'}
}
