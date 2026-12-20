function solve3(A,b){
 let m=A.map((row,i)=>[...row,b[i]])
 for(let j=0;j<3;j++){
  for(let k=j+1;k<3;k++)if(Math.abs(m[k][j])>Math.abs(m[j][j]))[m[j],m[k]]=[m[k],m[j]]
  if(Math.abs(m[j][j])<1e-10)return null
  let f=m[j][j];m[j]=m[j].map(v=>v/f)
  for(let k=0;k<3;k++)if(k!==j){let r=m[k][j];m[k]=m[k].map((v,i)=>v-r*m[j][i])}
 }
 return m.map(row=>row[3])
}
function fitArc(p){
 let {cx,cy,radius}=preview({k:'Arc',p})
 if(!radius)return null
 let v=[cx,cy,radius]
 for(let step=0;step<40;step++){
  let h=Array.from({length:3},()=>[0,0,0]),b=[0,0,0]
  for(let q of p){
   let d=Math.max(1e-9,dist(v,q)),r=d-v[2],w=1/Math.hypot(1,r/2)
   let g=[(v[0]-q[0])/d,(v[1]-q[1])/d,-1]
   for(let i=0;i<3;i++){b[i]-=g[i]*w*r;for(let j=0;j<3;j++)h[i][j]+=w*g[i]*g[j]}
  }
  let dv=solve3(h,b)
  if(!dv)return null
  v=v.map((x,i)=>x+dv[i])
  if(v[2]>1e6||v[2]<=0)return null
  if(Math.hypot(...dv)<1e-5)break
 }
 return v.every(Number.isFinite)?v:null
}
function measureLayer(a){
 const k=a.k,p=a.p.filter((v,j)=>!j||dist(v,a.p[j-1])>1e-5),n=p.length
 if(n<2)return {x:p[0]?.[0],y:p[0]?.[1]}
 let m={length:p.slice(1).reduce((s,v,j)=>s+dist(p[j],v),0)}
 if(k==='Angle'&&n===3)m.angle=Math.acos(clamp((dist(p[0],p[1])**2+dist(p[1],p[2])**2-dist(p[0],p[2])**2)/(2*dist(p[0],p[1])*dist(p[1],p[2])),-1,1))*180/Math.PI
 if(k==='Ellipse'&&n===2){
  let [x,y]=p[0],w=p[1][0]-x,h=p[1][1]-y
  return {ellipse:[x+w/2,y+h/2,Math.abs(w/2),Math.abs(h/2),0],area:Math.abs(Math.PI*w*h/4)}
 }
 if(n>=3){
  let values=[]
  for(let j=1;j<n-1;j++){
   let x=p[j-1],y=p[j],z=p[j+1]
   values.push(2*Math.abs((y[0]-x[0])*(z[1]-x[1])-(y[1]-x[1])*(z[0]-x[0]))/Math.max(1e-8,dist(x,y)*dist(y,z)*dist(x,z)))
  }
  m.profile=Array.from({length:33},(_,i)=>values[Math.round(i*(values.length-1)/32)])
  m.localMean=mean(values);m.localSD=Math.sqrt(mean(values.map(v=>(v-m.localMean)**2)))
 }
 if(k==='Spline'&&n>2){
  m.path=[]
  for(let i=0;i<n-1;i++)for(let j=0;j<10;j++){
   let t=j/10
   m.path.push([0,1].map(d=>{let [a,b,c,e]=[-1,0,1,2].map(z=>p[clamp(i+z,0,n-1)][d]);return b+.5*t*(c-a+t*(2*a-5*b+4*c-e+t*(3*b-a-3*c+e))) }))
  }
  m.path.push(p[n-1]);m.fitLength=m.path.slice(1).reduce((s,v,j)=>s+dist(m.path[j],v),0)
 }
 if(!['Arc','Circle','Heart','Life','Head'].includes(k))return m
 let f=k==='Circle'?[...p[0],m.length]:fitArc(p)
 if(!f)return {...m,unstable:true}
 let [cx,cy,radius]=f
 Object.assign(m,{cx,cy,radius,area:Math.PI*radius**2,curvature:1/radius})
 if(k==='Circle')return m
 let ts=[]
 for(let [x,y] of p){
  let t=Math.atan2(y-cy,x-cx)
  if(ts.length){while(t-ts.at(-1)>Math.PI)t-=2*Math.PI;while(t-ts.at(-1)<-Math.PI)t+=2*Math.PI}
  ts.push(t)
 }
 let span=Math.max(...ts)-Math.min(...ts),seed=42,rr=[]
 const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)+1)/4294967297
 for(let j=0;j<32;j++){
  let r=fitArc(p.map(q=>q.map(v=>v+(a.noise??2)*Math.sqrt(-2*Math.log(rand()))*Math.cos(2*Math.PI*rand()))))
  if(r)rr.push(r[2])
 }
 let radiusSD=rr.length?Math.sqrt(mean(rr.map(r=>(r-mean(rr))**2))):radius
 return {...m,coverage:span*180/Math.PI,arc:radius*span,rmse:Math.sqrt(mean(p.map(q=>(dist(f,q)-radius)**2))),radiusSD,sensitivity:100*radiusSD/radius,unstable:n<5||span<.7||radiusSD>.2*radius||rr.length<30}
}
