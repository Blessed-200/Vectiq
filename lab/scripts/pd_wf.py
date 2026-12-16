import pandas as pd,numpy as np
from sklearn.linear_model import Ridge
D=pd.read_pickle('/home/claude/data/pd_D.pkl'); D=D[D.r.notna()].copy()
groups={'base':['lg_c'],
 'jug_nivel':['h_r','a_r','h_r5','a_r5'],
 'jug_estilo':['h_N','a_N','h_tb','a_tb','h_blow','a_blow'],
 'fatiga':['h_s3h','a_s3h','h_rest','a_rest'],
 'pareja':['pair_r','pair_n'],
 'revancha':['rem','rem_ws','rem_tot','rem_min']}
D['lg_c']=D.lg-D.lg.mean()
for c in ['h_rest','a_rest']: D[c]=np.log1p(D[c])
D['rem_ws']=D.rem_ws; D['pair_n']=np.log1p(D.pair_n)
wks=sorted(D.wk.unique()); print(wks, D.groupby('wk').size().to_dict())
def run(cols,shuffle=False,seed=0):
    rs=np.random.RandomState(seed); res=[]
    for w in wks[3:]:
        tr=D[D.wk<w]; te=D[D.wk==w]
        if len(te)<100: continue
        # baseline = media por liga del train
        base=tr.groupby('league').r.mean(); gm=tr.r.mean()
        b_tr=tr.league.map(base).fillna(gm); b_te=te.league.map(base).fillna(gm)
        if cols:
            Xtr=tr[cols].fillna(0).values; Xte=te[cols].fillna(0).values
            mu=Xtr.mean(0); sd=Xtr.std(0)+1e-9; Xtr=(Xtr-mu)/sd; Xte=(Xte-mu)/sd
            if shuffle: Xte=Xte[rs.permutation(len(Xte))]
            m=Ridge(alpha=300).fit(Xtr,tr.r-b_tr); p=b_te+m.predict(Xte)
        else: p=b_te
        res.append((w,len(te),((te.r-b_te)**2).sum(),((te.r-p)**2).sum()))
    R=pd.DataFrame(res,columns=['wk','n','sse0','sse1'])
    return R
allc=sum([groups[g] for g in groups if g!='base'],[])
print('grupo | mejora RMSE % (acum semanas) | semanas mejoran')
for name,cols in [('todo',allc)]+[(g,groups[g]) for g in groups if g!='base']:
    R=run(cols); imp=1-np.sqrt(R.sse1.sum()/R.sse0.sum())
    print(f'{name:11s} {imp*100:6.2f}%  semanas+ {(R.sse1<R.sse0).sum()}/{len(R)}')
R=run(allc,shuffle=True); print('placebo (barajado)',round((1-np.sqrt(R.sse1.sum()/R.sse0.sum()))*100,2))
