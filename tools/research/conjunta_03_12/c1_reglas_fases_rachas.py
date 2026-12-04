import sqlite3, numpy as np, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',50)
REF={"R1":(43.6,58.3),"R2":(42.5,39.8),"R3":(43.2,39.1),"R4":(35.8,51.7),"R5":(29.7,28.2),"R7":(28.5,33.2),"R10":(30.2,29.6),"R12":(29.5,19.6),"R13":(29.2,24.4),"R37":(29.9,56.2)}
b=pd.read_sql("select * from bets",sqlite3.connect('led7/sombra.sqlite'))
b=b[b.result.isin(['W','L','V'])].copy()
b['u']=np.where(b.result=='W',b.price-1,np.where(b.result=='L',-1.0,0.0))
b['day']=((b.ts_ms/1000-10*3600)//86400).astype(int)
b['d']=pd.to_datetime(b.day*86400+10*3600,unit='s').dt.strftime('%d/%m')
CUT=pd.Timestamp('2026-12-02 01:02').value//10**6   # cierre de la revisión del 02/12
b['fase']=np.where(b.ts_ms<CUT,'A_sombra_revisada','B_ciego_nuevo')
b=b.sort_values('ts_ms').reset_index(drop=True)
rng=np.random.default_rng(0)
def ci(df,B=3000):
    g=df.groupby('day').u.agg(['sum','count']); s=g['sum'].values;c=g['count'].values
    if len(s)<2: return (np.nan,np.nan)
    r=[]
    for _ in range(B):
        i=rng.integers(0,len(s),len(s)); r.append(s[i].sum()/max(c[i].sum(),1))
    return tuple(np.percentile(r,[2.5,97.5])*100)
def liq(df): return df[df.result.isin(['W','L'])]
rows=[]
for r in REF:
    g=b[b.rule==r]; l=liq(g)
    A=liq(g[g.fase.str.startswith('A')]); B=liq(g[g.fase.str.startswith('B')])
    lo,hi=ci(l); lb,hb=ci(B)
    rows.append(dict(regla=r,conf=REF[r][0],ciego24h=REF[r][1],n=len(l),ROI=l.u.mean()*100,IC_lo=lo,IC_hi=hi,hit=(l.result=='W').mean()*100,
      nA=len(A),ROI_A=A.u.mean()*100,nB=len(B),ROI_B=B.u.mean()*100,IC_B=f'[{lb:.0f},{hb:.0f}]',hit_B=(B.result=='W').mean()*100 if len(B) else np.nan,
      ret_B=B.u.mean()*100/REF[r][0] if len(B) else np.nan, profit=l.u.sum(),profit_B=B.u.sum()))
T=pd.DataFrame(rows); print(T.round(1).to_string(index=False))
# ---- secuencia por día
print('\nGANANCIA POR DÍA (unidades de 1 u/apuesta) [n apuestas]; días 27/11 inicio parcial')
days=sorted(b.day.unique()); lab=[pd.to_datetime(d*86400+10*3600,unit='s').strftime('%d/%m') for d in days]
out={}
for r in REF:
    g=liq(b[b.rule==r]); s=g.groupby('day').u.agg(['sum','count'])
    out[r]=[f"{s.loc[d,'sum']:+.1f}[{int(s.loc[d,'count'])}]" if d in s.index else '-' for d in days]
print(pd.DataFrame(out,index=lab).T.to_string())
# ---- rachas, caída
def streaks(x):
    best=cur=0; 
    for v in x:
        if v: cur+=1; best=max(best,cur)
        else: cur=0
    return best
rows=[]
for r in REF:
    g=liq(b[b.rule==r]).sort_values('ts_ms'); loss=(g.result=='L').values
    eq=np.cumsum(g.u.values); pk=np.maximum.accumulate(np.r_[0,eq])[1:]; dd=eq-pk
    # laguna: horas máximas sin nuevo máximo
    t=g.ts_ms.values/3.6e6; last=t[0]; lag=0
    for i in range(len(eq)):
        if eq[i]>=pk[i]-1e-12 and (i==0 or eq[i]>=np.max(np.r_[0,eq[:i]])): lag=max(lag,t[i]-last); last=t[i]
    lag=max(lag,t[-1]-last)
    dp=g.groupby('day').u.sum(); neg=(dp<0).values
    p=(~loss).mean(); n=len(g)
    sim=[streaks(rng.random(n)>p) for _ in range(0)]
    # racha de pérdidas esperada por simulación con el mismo n y acierto
    sims=[]
    for _ in range(2000):
        x=rng.random(n)<(1-p); best=cur=0          # x = pérdida con la frecuencia observada
        for v in x:
            cur=cur+1 if v else 0; best=max(best,cur)
        sims.append(best)
    rows.append(dict(regla=r,n=n,dias=len(dp),dias_pos=int((~neg).sum()),dias_neg=int(neg.sum()),peor_dia=dp.min(),mejor_dia=dp.max(),
      racha_perd_obs=streaks(loss),racha_perd_esp_med=int(np.median(sims)),racha_perd_p95=int(np.percentile(sims,95)),racha_dias_neg=streaks(neg),
      caida_max_u=dd.min(),caida_actual_u=dd[-1],laguna_h=lag,ganancia=eq[-1],gan_sobre_caida=eq[-1]/abs(dd.min()) if dd.min()<0 else np.inf,
      desv_dia=dp.std(),sharpe_dia=dp.mean()/dp.std() if dp.std()>0 else np.nan))
S=pd.DataFrame(rows); print('\nRACHAS / CAÍDA (apuesta a apuesta, 1 u por apuesta)'); print(S.round(2).to_string(index=False))
b.to_pickle('b.pkl')
