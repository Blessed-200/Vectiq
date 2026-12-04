import numpy as np, pandas as pd, itertools, io, contextlib
from sim import events, LAG
S=pd.read_pickle('S.pkl'); X=S[~S.es_real].copy(); X=X[X.c>=2].copy()
X['day']=((X.ts_ms/1000-10*3600)//86400).astype(int); X=X[X.day>=20784]
R=['R1','R2','R3','R4','R5','R7','R10','R12','R13','R37']
base=events(); base['day']=((base.ts/1000-10*3600)//86400).astype(int); base=base[base.day>=20784]
DAYS=sorted(X.day.unique()); BASE_PCT=0.4
def port(Ev):
    """Ev: ts,p,u -> métricas aditivas, orden por liquidación"""
    st=Ev.ts.values+LAG; o=np.argsort(st); pnl=(Ev.p.values*Ev.u.values)[o]; eq=np.cumsum(pnl)
    pk=np.maximum.accumulate(np.r_[0,eq])[1:]; dd=(eq-pk).min(); d=((st[o]-10*3600e3)//86400e3).astype(int)
    dp=pd.Series(pnl).groupby(d).sum()
    return eq[-1],dd,dp
def shrink(df,n0=55,lo=.3,hi=1.6):
    g=df.groupby('rule').u.agg(['mean','size']).reindex(R).fillna(0); pooled=df.u.mean()
    post=pooled+(g['mean']-pooled)*g['size']/(g['size']+n0); w=(post/post.mean()).clip(lo,hi); return w.to_dict()
def norm(w,df):
    m=df.rule.map(w).mean(); return {k:v/m for k,v in w.items()} if m>0 else w
def opt_weights(df,grid=(0,.5,1,1.5,2),passes=2):
    w={r:1.0 for r in R}
    def score(w):
        d=df.assign(p=BASE_PCT*df.rule.map(w)); d=d[d.p>0]
        if len(d)<30: return -1e9
        g,dd,_=port(pd.concat([base[base.day.isin(df.day.unique())][['ts','p','u']],d.rename(columns={'ts_ms':'ts'})[['ts','p','u']]]))
        return g/abs(dd) if dd<0 else g
    best=score(w)
    for _ in range(passes):
        for r in R:
            for v in grid:
                w2=dict(w); w2[r]=v; s=score(w2)
                if s>best+1e-9: best,w=s,w2
    return w
def policy(name,tr):
    if name=='todas planas': return {r:1.0 for r in R}
    if name=='pesos encogidos (en vivo)': return norm(shrink(tr),tr)
    if name.startswith('top'):
        k=int(name[3:]); m=tr.groupby('rule').u.mean().reindex(R).fillna(-9).sort_values(ascending=False); return {r:(1.0 if r in m.index[:k] else 0.0) for r in R}
    if name=='optimizada (gan/caída)': return norm(opt_weights(tr),tr)
    if name=='c>=3 plano': return {r:1.0 for r in R}
res={}
names=['todas planas','pesos encogidos (en vivo)','top3','top5','top7','optimizada (gan/caída)','c>=3 plano']
for nm in names:
    ev=[]
    for d in DAYS:
        tr=X[X.day!=d]; te=X[X.day==d]
        if nm=='c>=3 plano': tr=tr[tr.c>=3]; te=te[te.c>=3]
        w=policy(nm,tr)
        t=te.assign(p=BASE_PCT*te.rule.map(w)); ev.append(t[t.p>0].rename(columns={'ts_ms':'ts'})[['ts','p','u','rule']])
    E=pd.concat(ev)
    g,dd,dp=port(pd.concat([base[['ts','p','u']],E[['ts','p','u']]])); gb,ddb,dpb=port(base[['ts','p','u']])
    res[nm]=dict(alertas=len(E),exposicion=E.p.sum(),gan_extra=g-gb,roi_extra=(E.p*E.u).sum()/E.p.sum()*100,caida_cartera=dd,gan_sobre_caida=g/abs(dd),peor_dia=dp.min(),dias_neg=int((dp<0).sum()))
print('Trío solo:  gan %.1f caída %.2f gan/caída %.1f'%(gb,ddb,gb/abs(ddb)))
print('FUERA DE MUESTRA (deja-un-día-fuera: pesos/subconjunto elegidos con los otros 6 días)')
print(pd.DataFrame(res).T.round(2).to_string())
# en muestra, para referencia (sobreajuste): mejor subconjunto por búsqueda exhaustiva (1023) con objetivo gan/caída
best=[]
Xi=X.assign(ts=X.ts_ms)
for k in range(1,11):
    pass
import random
bs=None
def sc(sub):
    d=Xi[Xi.rule.isin(sub)].assign(p=BASE_PCT)
    g,dd,_=port(pd.concat([base[['ts','p','u']],d[['ts','p','u']]])); return g/abs(dd),g,dd,len(d)
allsub=[c for k in range(1,11) for c in itertools.combinations(R,k)]
sc_all=sorted(((sc(s),s) for s in allsub),key=lambda z:-z[0][0])
print('\nEN MUESTRA (con sesgo: mirando los mismos 7 días) mejores 5 subconjuntos por gan/caída:')
for (r_,g,dd,n),s in sc_all[:5]: print(' ',','.join(s),'| gan/caída %.1f gan_extra %.0f caída %.2f alertas %d'%(r_,g,dd,n))
print('  las 10 planas: gan/caída %.1f'%sc(tuple(R))[0],'| el peor subconjunto de 3+: %.1f'%min(v[0][0] for v in sc_all if len(v[1])>=3))
