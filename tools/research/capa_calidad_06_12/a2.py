import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from sklearn.ensemble import HistGradientBoostingClassifier as HGB
from sklearn.linear_model import LogisticRegression as LR
from sklearn.preprocessing import StandardScaler
pd.set_option('display.width',220)
T=pd.read_pickle('T.pkl'); T['u']=np.where(T.y==1,T.cuota-1,-1.0)
num=['linea','cuota','ns','pts','m_last','p_last','m_max','x_centro','mov1','mov2','rem','rem_ps','pace','hora','under','pl_min','pl_mean','pl_n','conc_prev','fem','min_desde_inicio','centro_now']
cat=['estrategia','pais']
X=T[num].copy()
for c in cat:
    for v in T[c].value_counts().index[:14]: X[f'{c}_{v}']=(T[c]==v).astype(int)
Xl=X.copy()
for c in num: Xl[c+'_na']=Xl[c].isna().astype(int)
Xl=Xl.fillna(Xl.median())
days=sorted(T.dia_cuba.unique()); test_days=[d for d in days if d>='2026-11-17']
T['p_h']=np.nan; T['p_l']=np.nan
for d in test_days:
    tr=(T.dia_cuba<d).values; te=(T.dia_cuba==d).values
    if te.sum()==0: continue
    h=HGB(max_iter=120,learning_rate=0.04,max_depth=3,min_samples_leaf=60,l2_regularization=5.0).fit(X[tr],T.y[tr]); T.loc[te,'p_h']=h.predict_proba(X[te])[:,1]
    sc=StandardScaler().fit(Xl[tr]); l=LR(C=0.05,max_iter=400).fit(sc.transform(Xl[tr]),T.y[tr]); T.loc[te,'p_l']=l.predict_proba(sc.transform(Xl[te]))[:,1]
O=T[T.dia_cuba>='2026-11-17'].copy(); O['p']=(O.p_h+O.p_l)/2; O['ev']=O.p*O.cuota-1
# línea base: tasa de acierto histórica por estrategia (expanding, solo pasado)
O['p0']=np.nan
for d in test_days:
    for e,gp in T.groupby('estrategia'):
        m=(O.dia_cuba==d)&(O.estrategia==e); pr=gp[gp.dia_cuba<d]
        if m.any() and len(pr): O.loc[m,'p0']=pr.y.mean()
b=lambda p:np.mean((p-O.y)**2)
print('OOS n',len(O),'dias',O.dia_cuba.nunique(),'| Brier: tasa-por-estrategia %.4f  implicita(1/cuota) %.4f  HGB %.4f  LR %.4f  ensamble %.4f'%(b(O.p0.fillna(O.y.mean())),b(1/O.cuota),b(O.p_h),b(O.p_l),b(O.p)))
O['q']=O.groupby('dia_cuba').ev.rank(pct=True)
# umbral ex-ante: EV mínimo
rng=np.random.default_rng(1); gid=O.game_id.values
def ci(x,B=400):
    g=O.loc[x.index,'game_id']; s=pd.Series(x.values,index=g.values).groupby(level=0).agg(['sum','count']); n=len(s); idx=rng.integers(0,n,(B,n)); v=s['sum'].values; c=s['count'].values
    r=v[idx].sum(1)/c[idx].sum(1); return 100*np.percentile(r,2.5),100*np.percentile(r,97.5)
def rep(m,lab):
    x=O[m]; lo,hi=ci(x.u); print(f'{lab:34s} n={len(x):5d} ({100*len(x)/len(O):4.0f}%) acierto {100*x.y.mean():5.1f}  ROI {100*x.u.mean():+6.1f} [{lo:+5.1f},{hi:+5.1f}]  u {x.u.sum():+7.1f}')
rep(O.ev>-9,'TODO (sin filtro)')
for t in (0.0,0.05,0.10,0.15,0.20,0.25): rep(O.ev>=t,f'EV_modelo >= {t:.2f}')
print('\n-- por tipo (ST reales / R sombra) --')
for ty in ('real','sombra'):
    for t in (None,0.10,0.20):
        m=(O.tipo==ty)&((O.ev>=t) if t is not None else True); rep(m,f'{ty} '+('todo' if t is None else f'EV>={t}'))
print('\n-- estabilidad por semana: EV>=0.10 vs todo (ROI, n) --')
O['sem']=pd.cut(O.dia,pd.to_datetime(['2026-11-16','2026-11-24','2026-12-01','2026-12-07']),labels=['17-23/11','24-30/11','01-05/12'])
for s,gp in O.groupby('sem',observed=True):
    a=gp[gp.ev>=0.10]; print(s,'todo %+5.1f (n %d) | EV>=0.10 %+5.1f (n %d) | EV<0.10 %+5.1f (n %d)'%(100*gp.u.mean(),len(gp),100*a.u.mean(),len(a),100*gp[gp.ev<0.10].u.mean(),(gp.ev<0.10).sum()))
O.to_pickle('O.pkl')
# importancias (permutación simple en el último modelo HGB)
