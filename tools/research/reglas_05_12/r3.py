import sys,pandas as pd,numpy as np
sys.path.insert(0,'/tmp/claude-0/-home-claude/7be6db57-c02e-55dc-9cc5-2acd316d0a0e/scratchpad/vq/src')
from vectiq.signals import conjunta as cj
b=pd.read_pickle('Rb.pkl'); W=cj.WEIGHTS; b['w']=b.rule.map(W); b['pct']=0.4*b.w     # % de banca
CUT=1796292000000   # 03/12 10:00 UTC
def mdd(x):
    c=np.cumsum(x); pk=np.maximum.accumulate(np.concatenate([[0],c]))[1:]; return (c-pk).min()
def run(df,mode,hair=False):
    d=df.copy(); d['uu']=d.u-(0.03 if hair else 0)-(0.32*d.u.clip(lower=0)*0 if False else 0)
    if hair: d['uu']=np.where(d.u>0,d.u*0.68,d.u)-0.03    # recorte prudente: ganancias -32 %, -3 pts por apuesta
    if mode.startswith('ungrouped'):
        x=d[d.c>=(2 if 'c2' in mode else 1)].copy(); x['p']=x.pct*x.uu; x['t']=x.ts_ms; return x.sort_values('t'),len(x)
    # agrupado: un solo apunte por (partido, lado), stake sumado, resultado de la regla de más peso
    d=d[d.c>=(2 if 'c2' in mode else 1)]; rows=[]
    for (g,s),x in d.groupby(['game_id','side']):
        rep=x.loc[x.w.idxmax()]; rows.append((x.ts_ms.min(),x.pct.sum()*rep.uu))
    return pd.DataFrame(rows,columns=['t','p']).sort_values('t'),len(rows)
for nm,df in [('TODO el periodo (10 días)',b),('SOLO ciego (desde 03/12 10:00 UTC, ~2 días)',b[b.ts_ms>=CUT])]:
    days=(df.ts_ms.max()-df.ts_ms.min())/86.4e6
    print('\n',nm,'| %.1f días'%days)
    for mode,lab in [('ungrouped_c1','A) cada R por su cuenta, todas (sin condición)'),('ungrouped_c2','C) cada R por su cuenta, solo si coincide con otra'),('grouped_c2','B) la conjunta actual (agrupada, coincide)'),('grouped_c1','D) todas agrupadas por partido')]:
        r=[]
        for hair in (False,True):
            x,n=run(df,mode,hair); r.append((x.p.sum(),mdd(x.p.values)))
        print('  %-52s alertas/día %5.0f | ganancia %6.1f%% banca (prudente %6.1f) | caída máx %5.1f%% (prudente %5.1f)'%(lab,n/days,r[0][0],r[1][0],r[0][1],r[1][1]))
