import numpy as np, pandas as pd
b=pd.read_pickle('an6/sombra3.pkl'); real=pd.read_pickle('an6/real.pkl')
# --- A) tamaño de la alerta según reglas YA disparadas cuando salió (honesto, sin mirar el futuro)
def nbefore(r):
    g=b[(b.game_id==r.game_id)&(b.side==r.side)&(b.ts_ms<=r.ts_ms+60_000)]
    return g.rule.nunique()
real['nb']=[nbefore(r) for r in real.itertuples()]
real['g']=pd.cut(real.nb,[-1,0,1,2,99],labels=['0','1','2','3+'])
print('ROI alerta real según nº de reglas ya disparadas al salir la alerta')
t=real.groupby('g',observed=True).agg(n=('u','size'),roi=('u','mean'),hit=('result',lambda s:(s=='W').mean())); print(t.round(3))
print(real.groupby(['rule','g'],observed=True).agg(n=('u','size'),roi=('u','mean')).round(3).unstack(0).to_string())
# IC por bloques de 6 h: ROI(>=2 reglas antes) - ROI(0 reglas)
rng=np.random.default_rng(1); real['blk']=real.ts_ms//(6*3600*1000)
bl=real.blk.unique(); 
def diff(df): 
    a=df[df.nb>=2].u; z=df[df.nb==0].u
    return a.mean()-z.mean() if len(a) and len(z) else np.nan
d0=diff(real); bs=[]
G={k:v for k,v in real.groupby('blk')}
for _ in range(3000):
    pick=rng.choice(bl,len(bl)); bs.append(diff(pd.concat([G[k] for k in pick])))
print('Dif ROI (>=2 reglas antes) - (0 reglas): %.1f pts  IC95 [%.1f, %.1f]'%(d0*100,np.nanpercentile(bs,2.5)*100,np.nanpercentile(bs,97.5)*100), ' n>=2:',(real.nb>=2).sum(),' n0:',(real.nb==0).sum())
# --- B) simulación ADITIVA (sin interés compuesto): % de la banca inicial
def seq(pcts):
    parts=[]
    for k,p in pcts.items():
        d=real[real.rule==k] if k.startswith('ST') else b[b.rule==k]
        d=d[['game_id','ts_ms','u']].copy(); d['p']=p; parts.append(d)
    s=pd.concat(parts).sort_values('ts_ms').reset_index(drop=True)
    s['p']=np.where(s.groupby('game_id').cumcount()>=1,s.p*0.5,s.p); return s
def run(s):
    s=s.assign(st=s.ts_ms+45*60e3).sort_values('st'); pnl=s.p.values*s.u.values
    eq=np.cumsum(pnl); pk=np.maximum.accumulate(np.r_[0,eq])[1:]; dd=eq-pk
    day=((s.st.values-10*3600e3)//86400e3).astype(int); dd_=pd.Series(pnl).groupby(day).sum()
    tot=s.p.sum()
    return dict(n=len(s),stake_total=tot,ganancia=eq[-1],maxdd=dd.min(),ganancia_por_dd=eq[-1]/abs(dd.min()),peor_dia=dd_.min(),mejor_dia=dd_.max(),dias_neg=int((dd_<0).sum()),sharpe_dia=dd_.mean()/dd_.std(),roi_ponderado=eq[-1]/tot*100)
trio={'ST3':0.7,'ST5':1.0,'ST0':0.65}; R=['R1','R2','R3','R4','R5','R7','R10','R12','R13','R37']
sc={'Trío actual':trio}
for r in R: sc[f'Trío + {r} (0,5 %)']={**trio,r:0.5}
sc['Trío + 10 reglas (0,3 % c/u)']={**trio,**{r:0.3 for r in R}}
sc['Trío + R1,R3,R7,R12 (0,5 %)']={**trio,**{r:0.5 for r in ['R1','R3','R7','R12']}}
sc['Cartera 2: ST3+R1,R2,R3,R7,R12 (1,15 %)']={k:1.15 for k in ['ST3','R1','R2','R3','R7','R12']}
sc['Solo las 10 reglas (0,6 %)']={r:0.6 for r in R}
for r in R: sc[f'Solo {r} (1 %)']={r:1.0}
out=pd.DataFrame({k:run(seq(v)) for k,v in sc.items()}).T
pd.set_option('display.width',250); print(out.astype(float).round(2).to_string())
# --- C) sensibilidad: ¿y si el trío real sube el tamaño cuando ≥2 reglas ya coinciden? (x1,5 con ≥2 reglas, x1 resto, x0,7 con 0)
def sizing(mult):
    d=real.copy(); base={'ST3':0.7,'ST5':1.0,'ST0':0.65}; d['p']=d.rule.map(base)*d.nb.map(lambda n: mult[min(n,3)])
    d=d.sort_values('ts_ms'); d['p']=np.where(d.groupby('game_id').cumcount()>=1,d.p*0.5,d.p); return d[['game_id','ts_ms','u','p']]
for nm,m in {'plano (actual)':{0:1,1:1,2:1,3:1},'x0,6/1/1,4/1,8':{0:0.6,1:1,2:1.4,3:1.8},'x0,8/1/1,2/1,5':{0:0.8,1:1,2:1.2,3:1.5}}.items():
    r=run(sizing(m)); print(f'{nm:18s} gan={r["ganancia"]:.2f} maxdd={r["maxdd"]:.3f} gan/dd={r["ganancia_por_dd"]:.1f} stake_tot={r["stake_total"]:.1f} sharpe={r["sharpe_dia"]:.2f}')
real.to_pickle('an6/real2.pkl')
