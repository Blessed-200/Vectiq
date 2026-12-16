"""PDField paso 3: regimen de liga (residuo reciente) + regresion simbolica (gplearn) sobre el residuo."""
import pandas as pd,numpy as np
from sklearn.linear_model import Ridge
from gplearn.genetic import SymbolicRegressor
D=pd.read_pickle('/home/claude/data/pd_D.pkl'); D=D[D.r.notna()].reset_index(drop=True)
D['end']=D.end.astype(float)
# regimen: media del residuo de los ultimos m partidos de la misma liga TERMINADOS antes del inicio
for m in (20,60):
    col=f'reg{m}'; D[col]=np.nan
    for lg,g in D.groupby('league'):
        g=g.sort_values('start'); e=g.end.values; r=g.r.values; s=g.start.values
        order=np.argsort(e); es=e[order]; rs=r[order]
        cs=np.concatenate([[0],np.cumsum(rs)])
        idx=np.searchsorted(es,s,side='left')   # terminados antes
        val=[]
        for i,k in enumerate(idx):
            lo=max(0,k-m); val.append((cs[k]-cs[lo])/(k-lo) if k-lo>=m//2 else np.nan)
        D.loc[g.index,col]=val
wks=sorted(D.wk.unique()); 
def wf(cols):
    se0=se1=0
    for w in wks[3:]:
        tr=D[D.wk<w]; te=D[D.wk==w]
        b=tr.groupby('league').r.mean(); gm=tr.r.mean()
        Xtr=tr[cols].fillna(0).values; mu=Xtr.mean(0); sd=Xtr.std(0)+1e-9
        m=Ridge(alpha=300).fit((Xtr-mu)/sd,tr.r-tr.league.map(b).fillna(gm))
        bt=te.league.map(b).fillna(gm); p=bt+m.predict((te[cols].fillna(0).values-mu)/sd)
        se0+=((te.r-bt)**2).sum(); se1+=((te.r-p)**2).sum()
    return 1-np.sqrt(se1/se0)
print('regimen20',wf(['reg20']).round(4),'regimen60',wf(['reg60']).round(4))
# simbolica: residuo ~ f(features) entrenando semanas<=2969, test >=2970
cols=['h_r','a_r','h_N','a_N','h_tb','a_tb','h_blow','a_blow','pair_r','rem_ws','h_s3h','a_s3h','reg20']
tr=D[D.wk<=2969].sample(9000,random_state=1); te=D[D.wk>=2970]
b=D[D.wk<=2969].groupby('league').r.mean(); gm=D[D.wk<=2969].r.mean()
ytr=tr.r-tr.league.map(b).fillna(gm); yte=te.r-te.league.map(b).fillna(gm)
Xtr=tr[cols].fillna(0).values; Xte=te[cols].fillna(0).values
sr=SymbolicRegressor(population_size=800,generations=12,function_set=('add','sub','mul','div','tanh' if False else 'abs','neg'),parsimony_coefficient=0.01,metric='mse',random_state=0,n_jobs=2,verbose=0)
sr.fit(Xtr,ytr)
pr=sr.predict(Xte); print('SR  mejora RMSE test',round(1-np.sqrt(((yte-pr)**2).mean()/(yte**2).mean()),4)); print('formula',sr._program)
print('nombres',dict(enumerate(cols)))
