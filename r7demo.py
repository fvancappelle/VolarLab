"""Synthetic-only geometry and web demonstration in an empty distribution directory."""
from r7run import *
from flask import Flask
from r7web import install7
def create():
 if (E/'trace_input.csv').exists() or (E/'image_measurements.csv').exists():raise RuntimeError('Run the demo in an isolated folder')
 E.mkdir(parents=True,exist_ok=True)
 from r7predict import arc,xy,cumulative_trapezoid
 x=np.linspace(0,1,41)
 z={f'arc_{a}':arc(x,-np.deg2rad(a)/2,np.deg2rad(a),np.zeros(2)) for a in [0,.01,1,5,10,20,30,45,60,90,120,160,180]}
 z.update(ellipse=np.stack([.5-.5*np.cos(x*np.pi),.19*np.sin(x*np.pi)],1),clothoid=xy(cumulative_trapezoid(np.exp(1j*2*x*x),x,initial=0)))
 for k,y in dict(parabola=.55*x*(1-x),asym=.18*np.sin(np.pi*x)*(1.5-x),S=.06*np.sin(2*np.pi*x),piece=.31*abs(x-.5),local=.12*np.sin(np.pi*x)+.07*np.exp(-((x-.3)/.045)**2)).items():z[k]=np.stack([x,y],1)
 p=np.stack([z[k]*.8+[.36,.74] for k in z]);q,ch,A=frame(p);n=len(p)
 le=norm(np.diff(p,axis=1),axis=2).sum(1)
 d,profiles=measure(q,ch,le,np.full(n,124),S)
 d=d.assign(crease='Heart',person=range(n),trace_id=range(n),image=range(n),side='synthetic',source='Demo',strict=False,length=le,old_err=d.alg_rms_length,note=list(z.keys()))
 d.to_csv(E/'crease_measurements.csv',index=False)
 np.savez(E/'ordered_coordinates.npz',p=p,q=q)
 pd.DataFrame(dict(stratum='all',source='Demo',crease='Heart',mean_x=q.mean(0)[:,0],mean_y=q.mean(0)[:,1])).to_csv(E/'template_coordinates.csv',index=False)

if __name__=='__main__':create()
