import numpy as np, pandas as pd
l=pd.read_pickle('l.pkl'); real=pd.read_pickle('real.pkl'); real=real[real.result.isin(['W','L'])].copy()
BASE={'ST3':0.7,'ST5':1.0,'ST0':0.65}; CAP=0.5; LAG=45*60e3
R=['R1','R2','R3','R4','R5','R7','R10','R12','R13','R37']
def events(rule_stakes=None, refuerzo=0.0, real_mult=None):
    """rule_stakes: {regla: % banca}. Alertas de regla: la 1ª de cada partido (sin alerta real ya emitida) a su stake;
    posteriores del mismo partido+lado: refuerzo*stake (0 = no se alertan). Alertas reales: base, x CAP si ya hubo otra real en el partido."""
    ev=[]
    rr=real.sort_values('ts_ms')
    cnt={}
    for r in rr.itertuples():
        n=cnt.get(r.game_id,0); cnt[r.game_id]=n+1
        m=BASE[r.rule]*(CAP if n>=1 else 1.0)
        if real_mult is not None: m*=real_mult(r)
        ev.append((r.ts_ms,r.game_id,r.rule,m,r.u))
    if rule_stakes:
        rt=real.groupby('game_id').ts_ms.min().to_dict()
        L=l[l.rule.isin(rule_stakes)].sort_values('ts_ms'); seen={}
        for r in L.itertuples():
            real_before=r.game_id in rt and rt[r.game_id]<=r.ts_ms+60_000
            n=seen.get(r.game_id,0); seen[r.game_id]=n+1
            if real_before:
                m=rule_stakes[r.rule]*(refuerzo if refuerzo>0 else 0.0)   # el partido ya tiene alerta real
            else:
                m=rule_stakes[r.rule]*(1.0 if n==0 else refuerzo)
            if m>0: ev.append((r.ts_ms,r.game_id,r.rule,m,r.u))
    return pd.DataFrame(ev,columns=['ts','gid','rule','p','u']).sort_values('ts').reset_index(drop=True)
def metrics(E,t0=None,t1=None):
    E=E.copy(); E['st']=E.ts+LAG; 
    if t0 is not None: E=E[E.ts>=t0]
    if t1 is not None: E=E[E.ts<t1]
    E=E.sort_values('st'); pnl=(E.p*E.u).values; eq=np.cumsum(pnl)
    pk=np.maximum.accumulate(np.r_[0,eq])[1:]; dd=(eq-pk).min() if len(eq) else 0
    day=((E.st.values-10*3600e3)//86400e3).astype(int); dp=pd.Series(pnl).groupby(day).sum()
    return dict(n=len(E),exposicion=E.p.sum(),gan=eq[-1],maxdd=dd,gan_dd=eq[-1]/abs(dd) if dd<0 else np.inf,peor_dia=dp.min(),dias_neg=int((dp<0).sum()),sharpe=dp.mean()/dp.std(),roi_pond=eq[-1]/E.p.sum()*100)
CUT=pd.Timestamp('2026-12-02 01:02').value//10**6
