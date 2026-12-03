import pandas as pd, numpy as np
D=pd.read_pickle('an9/coh.pkl'); A=pd.read_pickle('an8/alerts.pkl')
M=A.merge(D[['gid','k','coh','ts','cT']].rename(columns={'ts':'ts_c'}),on=['gid','k'],how='inner')
M=M[(M.ts_c-M.ts).abs()<20*60_000].copy()
print('alertas Under emparejadas con estado de coherencia:',len(M),M.kind.value_counts().to_dict(),' días',M.day.nunique())
rng=np.random.default_rng(3)
def st(g,B=800):
    a=g.groupby('day').u.agg(['sum','count']); s=a['sum'].values;c=a['count'].values
    b=[s[i].sum()/c[i].sum() for i in (rng.integers(0,len(s),len(s)) for _ in range(B))]; lo,hi=np.percentile(b,[2.5,97.5])*100
    return f'n={len(g):5d} ROI {g.u.mean()*100:+6.1f}% [{lo:+5.1f},{hi:+5.1f}] acierto {(g.y.mean())*100:4.1f}%'
cut=M.day.min()+20
for k,g in M.groupby('k'):
    q=g.coh.quantile([1/3,2/3]).values
    print(f'\nk={k}: terciles de coh {np.round(q,2)}')
    for nm,s in [('bajo',g[g.coh<=q[0]]),('medio',g[(g.coh>q[0])&(g.coh<q[1])]),('alto',g[g.coh>=q[1]])]: print(f'  coh {nm:5s}',st(s))
q=M.groupby('k').coh.transform(lambda s:pd.qcut(s.rank(method='first'),3,labels=False)); M['t']=q
print('\nTODAS las alertas por tercil de coh (dentro de cada etapa):'); 
for t,g in M.groupby('t'): print(' tercil',t,st(g))
for kd,g in M.groupby('kind'): print(' ',kd,' | '.join(f'T{t}: {x.u.mean()*100:+.1f}% (n={len(x)})' for t,x in g.groupby('t')))
hi=M[M.t==2]; lo=M[M.t==0]; bs=[]; days=M.day.unique(); Gd={k:v for k,v in M.groupby('day')}
for _ in range(2000):
    s=pd.concat([Gd[k] for k in rng.choice(days,len(days))]); bs.append(s[s.t==2].u.mean()-s[s.t==0].u.mean())
print('\nDif ROI tercil alto − bajo: %.1f pts IC95 [%.1f, %.1f]'%((hi.u.mean()-lo.u.mean())*100,np.percentile(bs,2.5)*100,np.percentile(bs,97.5)*100))
print('Primera mitad vs segunda mitad (dif alto−bajo):',[round((g[g.t==2].u.mean()-g[g.t==0].u.mean())*100,1) for g in (M[M.day<cut],M[M.day>=cut])])
M.to_pickle('an9/alerts_coh.pkl')
