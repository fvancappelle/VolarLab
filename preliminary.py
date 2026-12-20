import csv,re,math
from pathlib import Path

def preliminary():
    f=next((p for p in (Path("all_11_tests.csv"),Path("Hands/all_11_tests.csv")) if p.exists()),None)
    if not f:return []
    out=[]
    with f.open(encoding='utf-8-sig') as file:
        for i,r in enumerate(csv.DictReader(file)):
            row={'image':'Trial '+str(i+1),'participant':str(i+1)}
            for k,v in r.items():
                key=re.sub('[^a-z]','',(k or '').lower())
                if key in ['image','imagename','filename','specimen','test']:row['image']=v
                if key in ['participant','subject','id']:row['participant']=v
                for name in ['Life','Head','Heart','Width']:
                    if key.replace('palm','').replace('radius','').replace('line','') in [name.lower(),'r'+name.lower(),name.lower()+'r']:
                        try:
                            x=float(v)
                            if math.isfinite(x) and x>0:row[name]=x
                        except (TypeError,ValueError):pass
            if len(row)>2:out.append(row)
    return out
