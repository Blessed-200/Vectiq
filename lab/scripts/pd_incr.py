"""PDField paso 2: ¿r_hat (estado dinamico) agrega informacion sobre la probabilidad p de la azul? walk-forward, offset logit(p), SE por dia."""
import pandas as pd,numpy as np,statsmodels.api as sm
from sklearn.linear_model import Ridge
D=pd.read_pickle('/home/claude/data/pd_D.pkl'); Dr=D[D.r.notna()].copy()
Dr['lg_c']=Dr.lg-Dr.lg.mean()
for c in ['h_rest','a_rest']: Dr[c]=np.log1p(Dr[c])
Dr['pair_n']=np.log1p(Dr.pair_n)
cols=['h_r','a_r','h_r5','a_r5','h_N','a_N','h_tb','a_tb','h_blow','a_blow','h_s3h','a_s3h','h_rest','a_rest','pair_r','pair_n','rem','rem_ws','rem_tot','rem_min']
wks=sorted(D.wk.unique()); rh={}
for w in wks[3:]:
    tr=Dr[Dr.wk<w]; te=D[D.wk==w].copy()
    base=tr.groupby('league').r.mean(); gm=tr.r.mean()
    f=lambda X:X.assign(h_rest=np.log1p(X.h_rest),a_rest=np.log1p(X.a_rest),pair_n=np.log1p(X.pair_n))
    trf=f(D.loc[tr.index].copy().assign(h_rest=D.loc[tr.index,'h_rest'],a_rest=D.loc[tr.index,'a_rest'])) if False else tr
    Xtr=tr[cols].fillna(0).values; mu=Xtr.mean(0); sd=Xtr.std(0)+1e-9
    m=Ridge(alpha=300).fit((Xtr-mu)/sd,tr.r-tr.league.map(base).fillna(gm))
    te2=te.copy(); te2['h_rest']=np.log1p(te2.h_rest); te2['a_rest']=np.log1p(te2.a_rest); te2['pair_n']=np.log1p(te2.pair_n)
    Xte=(te2[cols].fillna(0).values-mu)/sd
    for g,v in zip(te.gid,m.predict(Xte)): rh[g]=v    # solo la parte dinamica (sin base de liga)
P=pd.read_pickle('/home/claude/data/c1_picks.pkl'); P['rh']=P.gid.map(rh)
P=P[P.rh.notna()].copy(); print('picks con r_hat',len(P))
sg=np.where(P.side=='under',-1,1); P['z']=sg*P.rh/21.3     # positivo = evidencia a favor de la apuesta
P['lp']=np.log(P.p/(1-P.p)); P['yy']=P.y.astype(float)
# calibracion primero
X=sm.add_constant(P[['z']]); r=sm.GLM(P.yy,X,family=sm.families.Binomial(),offset=P.lp).fit(cov_type='cluster',cov_kwds={'groups':P.day})
print('offset logit(p) + z  coef',r.params.round(3).to_dict(),'z-score',r.tvalues.round(2).to_dict())
print('sd r_hat',P.rh.std().round(2),'| corr(z,lp)',np.corrcoef(P.z,P.lp)[0,1].round(3))
for w,g in P.groupby('wk'):
    X=sm.add_constant(g[['z']]);rr=sm.GLM(g.yy,X,family=sm.families.Binomial(),offset=g.lp).fit()
    print(w,len(g),'coef z',rr.params['z'].round(3))
P['q']=pd.qcut(P.z,5,labels=False)
print(P.groupby('q').agg(n=('yy','size'),acierto=('yy','mean'),p=('p','mean'),z=('z','mean')).round(3))
P.to_pickle('/home/claude/data/pd_P.pkl')
