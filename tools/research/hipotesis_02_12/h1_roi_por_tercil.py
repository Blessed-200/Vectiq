import pandas as pd, numpy as np
D=pd.read_pickle('an9/coh.pkl'); f=pd.read_pickle('an7/finals.pkl')
R=pd.read_pickle('an5/rungs_all.pkl'); R['final']=R.gid.map(f.final); R=R[R.k<=3].copy()
R['u']=np.where(R.final<R.line,R.un-1,np.where(R.final>R.line,-1.0,0.0)); R.loc[R.final.isna(),'u']=np.nan; R['aoff']=R.off.abs()
C=R.sort_values('aoff').groupby(['gid','k']).head(1)[['gid','k','u','un','line','centre','dayn']]
X=C.merge(D[['gid','k','coh','cH','cA','cT','league']],on=['gid','k'],how='inner'); X=X[X.u.notna()].copy()
print('estados con apuesta central y coh:',len(X))
rng=np.random.default_rng(1)
def st(g,B=700):
    a=g.groupby('dayn').u.agg(['sum','count']); s=a['sum'].values;c=a['count'].values
    b=[s[i].sum()/c[i].sum() for i in (rng.integers(0,len(s),len(s)) for _ in range(B))]; lo,hi=np.percentile(b,[2.5,97.5])*100
    return f'n={len(g):6d} ROI Under {g.u.mean()*100:+6.1f}% [{lo:+5.1f},{hi:+5.1f}] acierto {(g.u>0).mean()*100:4.1f}%'
cut=X.dayn.min()+22   # desarrollo = primeras ~3 semanas, prueba = el resto
for per,sub in [('TODO',X),('DESARROLLO',X[X.dayn<cut]),('PRUEBA',X[X.dayn>=cut])]:
    print('\n==',per)
    for k,g in sub.groupby('k'):
        # terciles de coh calculados DENTRO de la etapa y la liga con los datos de desarrollo (sin mirar la prueba)
        q=X[(X.dayn<cut)&(X.k==k)].coh.quantile([1/3,2/3]).values
        lo=g[g.coh<=q[0]]; hi=g[g.coh>=q[1]]; mid=g[(g.coh>q[0])&(g.coh<q[1])]
        print(f' k={k} coh bajo ',st(lo)); print(f'     coh medio',st(mid)); print(f'     coh alto ',st(hi))
