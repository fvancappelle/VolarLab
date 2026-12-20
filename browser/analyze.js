// Input stays in the browser. The only fetches here load static runtime and model files.
const imageCanvas=(w,h)=>Object.assign(document.createElement('canvas'),{width:w,height:h})
let engine
async function models(){
 const [mp,ort]=await Promise.all([import('./vision.mjs'),import('./ort.wasm.min.mjs')])
 const url=f=>new URL(f,document.baseURI).href
 const fileset={wasmLoaderPath:url('vision_wasm_internal.js'),wasmBinaryPath:url('vision_wasm_internal.wasm')}
 const hand=await mp.HandLandmarker.createFromOptions(fileset,{baseOptions:{modelAssetPath:url('hand.task')},numHands:2,runningMode:'IMAGE',minHandDetectionConfidence:.45})
 ort.env.wasm.numThreads=1
 ort.env.wasm.wasmPaths=url('./')
 const net=await ort.InferenceSession.create(url('crease.onnx'),{executionProviders:['wasm']})
 return {hand,net,ort}
}
const clamp=(v,l,h)=>Math.max(l,Math.min(h,v))
function palmFrame(image,hand){
 const w=image.width||image.naturalWidth,h=image.height||image.naturalHeight
 const s=Math.min(1,1000/Math.max(w,h))
 for(let i of [0,2,1,3]){
  let c=imageCanvas((i%2?h:w)*s,(i%2?w:h)*s),g=c.getContext('2d')
  g.translate(c.width/2,c.height/2);g.rotate(i*Math.PI/2);g.scale(s,s);g.translate(-w/2,-h/2);g.drawImage(image,0,0)
  const points=hand.detect(c).landmarks
  if(points.length>1)throw Error('Choose a photo of one open palm.')
  if(!points.length)continue
  let inv=g.getTransform().inverse()
  let lm=points[0].map(p=>{let v=inv.transformPoint({x:p.x*c.width,y:p.y*c.height});return [v.x,v.y]})
  let W=dist(lm[5],lm[17]),L=dist(lm[0],lm[9])
  if(W<80||L/W<.7||L/W>2.25)continue
  let [vx,vy]=lm[0].map((x,j)=>(x-lm[9][j])/L)
  let sign=Math.sign((lm[17][0]-lm[5][0])*vy-(lm[17][1]-lm[5][1])*vx)
  let k=512/Math.max(W*1.95,L*1.53)
  let [x,y]=lm[9].map((n,j)=>.53*n+.47*lm[0][j])
  let roi=imageCanvas(512,512),r=roi.getContext('2d',{willReadFrequently:true})
  r.translate(256,256);r.transform(k*vy*sign,k*vx,-k*vx*sign,k*vy,0,0);r.translate(-x,-y);r.drawImage(image,0,0)
  let back=r.getTransform().inverse()
  return {roi,W,lm,angle:Math.atan2(vx,vy),back:([x,y])=>{let p=back.transformPoint({x,y});return [p.x,p.y]}}
 }
 throw Error('Could not locate a full hand. Include the wrist and fingertips, or trace manually.')
}
function variants(roi){
 let n=512*512,a=roi.getContext('2d').getImageData(0,0,512,512).data
 let gray=new Float32Array(n),flat=new Float32Array(n),enhanced=new Float32Array(n)
 let hist=Array.from({length:64},()=>new Float32Array(256))
 let sum=new Float64Array(513*513)
 for(let y=0;y<512;y++){
  let row=0
  for(let x=0;x<512;x++){
   let i=y*512+x,v=Math.round(.299*a[i*4]+.587*a[i*4+1]+.114*a[i*4+2])
   gray[i]=v;hist[(y>>6)*8+(x>>6)][v]++
   row+=v;sum[(y+1)*513+x+1]=sum[y*513+x+1]+row
  }
 }
 for(let h of hist){
  let excess=h.reduce((s,x)=>s+Math.max(0,x-40),0),cdf=0
  for(let j=0;j<256;j++){cdf+=Math.min(h[j],40)+excess/256;h[j]=255*cdf/4096}
 }
 for(let y=0;y<512;y++)for(let x=0;x<512;x++){
  let i=y*512+x,v=gray[i],x0=Math.max(0,x-26),y0=Math.max(0,y-26),x1=Math.min(512,x+27),y1=Math.min(512,y+27)
  let avg=(sum[y1*513+x1]-sum[y0*513+x1]-sum[y1*513+x0]+sum[y0*513+x0])/((x1-x0)*(y1-y0))
  flat[i]=clamp(140+2*(v-avg),0,255)
  let u=clamp(x/64-.5,0,6.99999),b=clamp(y/64-.5,0,6.99999),j=Math.floor(b)*8+Math.floor(u)
  u%=1;b%=1
  enhanced[i]=((1-u)*hist[j][v]+u*hist[j+1][v])*(1-b)+((1-u)*hist[j+8][v]+u*hist[j+9][v])*b
 }
 return [enhanced,gray,flat]
}
async function masks({net,ort},a){
 const n=a.length,data=new Float32Array(n*3)
 for(let j=0;j<3;j++)for(let i=0;i<n;i++)data[j*n+i]=(a[i]/255-[.485,.456,.406][j])/[.229,.224,.225][j]
 const input=new ort.Tensor('float32',data,[1,3,512,512])
 const out=(await net.run({[net.inputNames[0]]:input}))[net.outputNames[0]],v=out.data
 const m=[1,2,3].map(()=>new Float32Array(n))
 for(let i=0;i<n;i++){
  const top=Math.max(v[i],v[i+n],v[i+2*n],v[i+3*n])
  let total=Math.exp(v[i]-top)
  for(let j=0;j<3;j++){m[j][i]=Math.exp(v[(j+1)*n+i]-top);total+=m[j][i]}
  for(let j=0;j<3;j++)m[j][i]/=total
 }
 input.dispose();out.dispose()
 return m
}
function course(prob,gray){
 let seen=new Uint8Array(prob.length),best=[],second=0
 for(let i=0;i<seen.length;i++){
  if(seen[i]||prob[i]<.24)continue
  let q=[i];seen[i]=1
  for(let j=0;j<q.length;j++){
   let t=q[j]
   for(let z of [t-1,t+1,t-512,t+512,t-511,t+511,t-513,t+513])
    if(!seen[z]&&prob[z]>=.24&&Math.abs(z%512-t%512)<=1){seen[z]=1;q.push(z)}
  }
  if(q.length>best.length){second=best.length;best=q}else second=Math.max(second,q.length)
 }
 if(best.length<350)return null
 let x=0,y=0,xx=0,yy=0,xy=0
 for(let i of best){let u=i%512,v=i>>9;x+=u;y+=v;xx+=u*u;yy+=v*v;xy+=u*v}
 let n=best.length,theta=.5*Math.atan2(2*(xy-x*y/n),xx-yy-(x*x-y*y)/n)
 let co=Math.cos(theta),si=Math.sin(theta),bins=new Map()
 for(let i of best){
  let u=i%512,v=i>>9,t=Math.floor((u*co+v*si)/8)
  if(!bins.has(t))bins.set(t,[])
  bins.get(t).push(i)
 }
 let path=[],fork=false,confidence=0
 for(let t of [...bins.keys()].sort((a,b)=>a-b)){
  let pts=bins.get(t),w=0,x=0,y=0,p=0,lo=Infinity,hi=-Infinity
  for(let i of pts){let u=i%512,v=i>>9,r=prob[i]**2;x+=u*r;y+=v*r;w+=r;p+=prob[i]*r;lo=Math.min(lo,v*co-u*si);hi=Math.max(hi,v*co-u*si)}
  if(hi-lo>33){fork=true;if(path.length>9)break;path=[];confidence=0;continue}
  if(w<1)continue
  let b=[x/w,y/w]
  if(path.length&&dist(b,path.at(-1))>21){if(path.length>9)break;path=[];confidence=0}
  path.push(b);confidence+=p/w
 }
 if(path.length<11)return null
 let dark=0
 const pixel=(x,y)=>gray[clamp(Math.round(y),0,511)*512+clamp(Math.round(x),0,511)]
 const offsets=path.map(([x,y],j)=>{
  let a=path[Math.max(0,j-1)],b=path[Math.min(path.length-1,j+1)],len=dist(a,b)||1
  let u=(a[1]-b[1])/len,v=(b[0]-a[0])/len
  const get=d=>(pixel(x+d*u,y+d*v)+pixel(x+d*u+v,y+d*v-u)+pixel(x+d*u-v,y+d*v+u))/3
  let best=-Infinity,off=0
  for(let d=-5;d<=5;d++){let score=(get(d-6)+get(d+6))/2-get(d)-.20*d*d;if(score>best){best=score;off=d}}
  if(best>2)dark++
  return [u*off,v*off]
 })
 let p=path.map((pt,j)=>pt.map((x,k)=>x+.5+(.5*offsets[j][k]+.25*(offsets[j-1]||offsets[j])[k]+.25*(offsets[j+1]||offsets[j])[k])))
 return {p,confidence:confidence/path.length,support:dark/path.length,branch:fork||second>=350}
}
function separation(a,b,W){
 const delta=(x,y)=>x.map(v=>Math.min(...y.map(u=>dist(v,u)))).sort((a,b)=>a-b)[Math.floor(.95*(x.length-1))]
 const ends=(u,v)=>Math.max(dist(a[0],u),dist(a.at(-1),v))
 return [Math.max(delta(a,b),delta(b,a))/W,Math.min(ends(b[0],b.at(-1)),ends(b.at(-1),b[0]))/W]
}
async function analyze(image,update){
 update('Loading local analysis tools…')
 let runtime
 try{runtime=await(engine??=models())}catch(e){engine=null;console.error(e);throw Error('Model load failed. Retry or trace manually.')}
 let frame=palmFrame(image,runtime.hand),{back,lm,W}=frame,images=variants(frame.roi),runs=[]
 for(let i=0;i<3;i++){
  update(['Finding creases','Checking grayscale','Checking lighting'][i]+' · '+(i+1)+'/3')
  await new Promise(r=>setTimeout(r,25))
  let prob=await masks(runtime,images[i])
  runs.push(prob.map(a=>course(a,images[1])))
 }
 let layers=[{k:'Width',p:[lm[5],lm[17]],color:'#73afff',auto:true,hide:true,proxy:true}],issues=[]
 for(let [j,k] of ['Heart','Head','Life'].entries()){
  let options=runs.map(r=>r[j]).filter(r=>r&&r.support>=.50&&r.confidence>=.4)
  if(!options.length){issues.push(k+' unclear');continue}
  let choice=options[0],p=choice.p.map(back)
  if(p.some(([x,y])=>x<0||y<0||x>=image.naturalWidth||y>=image.naturalHeight)){issues.push(k+' cropped');continue}
  let diffs=options.flatMap((a,i)=>options.slice(i+1).map(b=>separation(a.p.map(back),b.p.map(back),W)))
  let mismatch=options.length<3||diffs.some(([d,e])=>d>.04||e>.06)
  let qc=[mismatch?'Views disagree':'',choice.branch?'Possible branch or gap':'',choice.support<.72?'Low contrast':''].filter(Boolean).join(' · ')
  layers.push({k,p,color:colors[k],auto:true,qc,checks:options.length,spread:diffs.length?Math.max(...diffs.map(d=>d[0])):null})
 }
 return {layers,issues,angle:frame.angle}
}
