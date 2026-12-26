"""One organisation as an example for docs/GIAI_THICH (development part, one split, LR): picked by rule, the gain nearest the mean among those with 5 to 15 TPs in the first 20."""
import sys

sys.path.insert(0, ".")
import numpy as np, pandas as pd
from src import feat3 as f
f.init('dev'); d=f.D
train,g=f.setup(d,0,0,-1); loc=f.Local(d,f.ALL,g); o_=f.offsets(d,f.ALL,'lr',train); first=d.first[g]; k=20
y=d.y[first].astype(float); there=o_[d.rep[loc.cells]]
full=there+loc.correct(o_[first[:,:k]],y[:,:k],*f.PRIOR['full']); lev=there+f.level(o_[first[:,:k]],y[:,:k],f.PRIOR['level'][0])[loc.row]
pos,neg=d.pos[loc.cells],d.neg[loc.cells]
rows=[]
for r in range(len(g)):
    q=loc.row==r
    if pos[q].sum()<5 or neg[q].sum()<5: continue
    a=lambda s: f.areas(s[q],pos[q],neg[q],np.zeros(q.sum(),int))['auc']
    rows.append((r,int(pos[q].sum()),int(neg[q].sum()),int(y[r,:k].sum()),a(there),a(full)))
t=pd.DataFrame(rows,columns=['r','tp','other','tp20','auc0','auc20']); t['gain']=t.auc20-t.auc0
print(len(t), t.gain.describe().round(3).to_dict(), 'share worse', (t.gain<0).mean())
m=t[(t.tp20>=5)&(t.tp20<=15)]
pick=m.iloc[(m.gain-t.gain.mean()).abs().argsort()[:1]].iloc[0]; print(pick)
r=int(pick.r)
for c,n in (('d','detector'),('c','category'),('e','entity')):
    x=d.b[c]; lab=pd.DataFrame([(v,y[r,j]) for j in range(k) for v in x[first[r,j]].indices],columns=['v','y']).groupby('v').y.agg(['size','sum'])
    lab.index=[d.names[c][i] for i in lab.index]
    i=np.flatnonzero(d.org==d.tested[g[r]]); i=i[d.t0[i]>d.t0[d.first[g[r],-1]]+3600]
    later={}
    for v in lab.index:
        j=d.names[c].index(v); h=np.asarray((x[i][:,j]>0).todense()).ravel(); later[v]=(int(h.sum()),round(float(d.y[i][h].mean()),2) if h.any() else None)
    lab['later']=[later[v] for v in lab.index]; print(n); print(lab.sort_values('size',ascending=False).head(6).to_string())
