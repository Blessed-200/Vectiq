import numpy as np, pandas as pd
S=pd.read_pickle('S.pkl'); W={'R1':1.47,'R2':1.08,'R3':1.01,'R4':1.33,'R5':.65,'R7':1.06,'R10':.98,'R12':.52,'R13':.72,'R37':1.19}
x=S[(~S.es_real)&(S.c>=2)].copy(); x=x[x.ts_ms>=pd.Timestamp('2026-11-28 10:00').value//10**6].sort_values('ts_ms'); x['p']=0.4*x.rule.map(W)
x['blk']=(x.ts_ms//(6*3600e3)).astype(int); m=x.u.mean(); rng=np.random.default_rng(5)
B=[(g.p.values,g.u.values) for _,g in x.groupby('blk')]
def day_min(edge,N=4000):
    out=[];fin=[]
    for _ in range(N):
        pick=rng.integers(0,len(B),4); p=np.concatenate([B[i][0] for i in pick]); u=np.concatenate([B[i][1] for i in pick])-m+edge
        c=np.cumsum(p*u); out.append(c.min()); fin.append(c[-1])
    return np.array(out),np.array(fin)
for e in (.20,.10,.0,-.10):
    mn,fn=day_min(e); print('borde %+.0f%%: día termina en media %+.1f%% de banca, SD %.1f; P(mínimo del día ≤ −4%%)=%.1f%%  ≤ −6%%=%.1f%%  ≤ −8%%=%.1f%%  ≤ −10%%=%.1f%%'%(e*100,fn.mean(),fn.std(),(mn<=-4).mean()*100,(mn<=-6).mean()*100,(mn<=-8).mean()*100,(mn<=-10).mean()*100))
