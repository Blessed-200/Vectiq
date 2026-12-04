import numpy as np, pandas as pd
E=pd.read_pickle('E.pkl'); E=E.sort_values('st').reset_index(drop=True); E['pnl']=E.p*E.u
LEGS=['ST3','ST5','ST0','CONJ']
def dd_info(x,t):
    eq=np.cumsum(x); pk=np.maximum.accumulate(np.r_[0,eq])[1:]; dd=eq-pk; i=dd.argmin(); j=np.where(eq[:i+1]==pk[i])[0]
    # laguna: horas más largas bajo el pico
    under=dd<-1e-9; best=0;start=None
    for k in range(len(dd)):
        if under[k] and start is None: start=t[k]
        if not under[k] and start is not None: best=max(best,t[k]-start); start=None
    if start is not None: best=max(best,t[-1]-start)
    return dd.min(),best/3.6e6,i
t=E.st.values
print('Pata        exposición  gan%banca  caída máx  laguna máx(h)  ROI')
for leg in LEGS+['TRÍO','TRÍO+CONJ']:
    m=E.leg.isin(['ST3','ST5','ST0']) if leg=='TRÍO' else (np.ones(len(E),bool) if leg=='TRÍO+CONJ' else E.leg==leg)
    d=E[m]; dd,lag,_=dd_info(d.pnl.values,d.st.values)
    print('%-10s %9.0f %9.1f %9.2f %12.1f %8.1f%%'%(leg,d.p.sum(),d.pnl.sum(),dd,lag,d.pnl.sum()/d.p.sum()*100))
# ¿qué pata hunde en el peor tramo de la cartera completa?
eq=np.cumsum(E.pnl.values); pk=np.maximum.accumulate(np.r_[0,eq])[1:]; dd=eq-pk; i=dd.argmin(); j=np.where(eq[:i+1]==pk[i])[0][-1]
w=E.iloc[j+1:i+1]; print('\nPeor caída de la cartera: %.2f puntos de banca, de %s a %s (%.1f h)'%(dd.min(),pd.to_datetime(E.st.iloc[j],unit='ms').strftime('%d/%m %H:%M'),pd.to_datetime(E.st.iloc[i],unit='ms').strftime('%d/%m %H:%M'),(E.st.iloc[i]-E.st.iloc[j])/3.6e6))
print(w.groupby('leg').pnl.agg(['sum','size']).round(2).T.to_string())
# P&L por día y pata
d=E.groupby(['day','leg']).pnl.sum().unstack().round(1); d['TRÍO']=d[['ST3','ST5','ST0']].sum(axis=1); print('\nPor día (% banca):'); print(d.to_string())
print('\nCorrelación diaria entre patas:'); print(d[LEGS].corr().round(2).to_string())
# correlación horaria
E['h']=(E.st//3.6e6).astype(int); hp=E.groupby(['h','leg']).pnl.sum().unstack().fillna(0); print('\nCorrelación por hora:'); print(hp[LEGS].corr().round(2).to_string())
