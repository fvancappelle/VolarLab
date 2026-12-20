function pairedFigure(rows,pairs,refs,band,data){
 const width=1220,H=174+rows.length*24
 const text=(x,y,s,size=14,weight=400,color='#21394d',anchor='start')=>'<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-weight="'+weight+'" text-anchor="'+anchor+'" fill="'+color+'">'+esc(s)+'</text>'
 let s='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+width+' '+H+'" font-family="Segoe UI, sans-serif"><rect width="100%" height="100%" fill="white"/>'
 s+=text(20,29,'VolarLab   /   Crease radius ratios',23,650)+text(1195,28,rows.length+' palms   ·   One per participant   ·   Exploratory',15,500,'#007669','end')
 s+=text(20,53,'Blank cells indicate an unavailable pair. Shaded bands show ±'+fmt(100*band)+'% around references. Each dot opens its photograph.',14,400,'#4a6374')
 const y=j=>148+24*j
 const top=134,bottom=top+24*rows.length
 rows.forEach((r,j)=>{
 if(j%2===0)s+='<rect x="14" y="'+(y(j)-14)+'" width="1190" height="24" fill="#f3f7fa"/>'
 s+=text(22,y(j)+4,r.image.replace('Hand_','').replace('.jpg',''),13,500)
 })
 s+=text(22,120,'Photo',14,600)
 let limit=Math.max(3,Math.ceil(Math.max(...pairs.flatMap(([a,b])=>rows.map(r=>r[a]/r[b]).filter(finite)),...refs.map(v=>1.1*v))*2)/2)
 pairs.forEach(([a,b],i)=>{
 const l=113+365*i,x=v=>l+v*310/limit
 const values=rows.map(r=>r[a]/r[b]).filter(finite)
 s+=text(l,82,a+' / '+b,19,650)+text(l+320,82,'n = '+values.length,16,600,'#007669','end')
 s+=text(l,103,'Mean '+fmt(mean(values),3)+'     Median '+(values.length?fmt(quant(values,.5),3):'—')+'     SD '+fmt(avgSD(values),3),14)
 refs.forEach((v,j)=>{
 let c=['#009889','#a47632','#ef8500','#6871ed','#be337e'][j]
 s+='<rect x="'+x(v*(1-band))+'" y="'+top+'" width="'+(x(v*(1+band))-x(v*(1-band)))+'" height="'+(bottom-top)+'" fill="'+c+'" opacity=".09"/><path d="M'+x(v)+' '+top+'V'+bottom+'" stroke="'+c+'" stroke-dasharray="5 4" stroke-width="1.5"/>'
 s+=text(x(v),j===1?116:130,v===1.618?'φ':v,13,600,c,'middle')
 })
 for(let t=0;t<=limit;t+=limit>5?1:.5)s+=text(x(t),bottom+20,t,12,400,'#617585','middle')
 rows.forEach((r,j)=>{
 let v=r[a]/r[b];if(!finite(v))return
 s+='<g data-r="'+data.indexOf(r)+'" style="cursor:pointer"><title>'+esc(r.image)+' · '+fmt(v,4)+'</title><circle cx="'+x(v)+'" cy="'+y(j)+'" r="5.6" fill="#235374" stroke="white"/>'+text(x(v)+10,y(j)+4,v.toFixed(2),13,600)+'</g>'
 })
 })
 return s+'</svg>'
}
