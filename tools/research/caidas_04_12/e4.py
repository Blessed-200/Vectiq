import pandas as pd,numpy as np
G=pd.read_pickle('G.pkl'); B=pd.read_pickle('B_full.pkl')
t0=pd.Timestamp('2026-12-04 02:28'); t1=pd.Timestamp('2026-12-04 09:44'); inw=(G.t>=t0)&(G.t<=t1)
print('Partidos de TODA la casa (no solo alertas): % con total ≤95 (barridas/cortos) y % ≥120 (largos)')
for nm,m in [('ventana',inw),('resto',~inw)]:
    x=G[m]; print('  %-8s n=%5d  ≤95: %.3f  ≥120: %.3f  media total %.1f  centro pre-partido medio %.1f'%(nm,len(x),(x.final<=95).mean(),(x.final>=120).mean(),x.final.mean(),x.c0.mean()))
# ritmo por hora de todos los partidos: residuo medio por hora (UTC) en los últimos 3 días
G['h']=G.t.dt.floor('h'); H=G.groupby('h').agg(n=('res1','size'),res=('res1','mean'),corto=('final',lambda s:(s<=95).mean())).reset_index()
print(H[H.h>='2026-12-03 18:00'].round(2).to_string(index=False))
# T1: autocorrelación del residuo horario (todos los partidos) y del ROI de nuestras alertas
H=H[H.n>=8].copy(); H['res_dem']=H.res-H.res.mean()
ac=[np.corrcoef(H.res_dem.values[:-l],H.res_dem.values[l:])[0,1] for l in (1,2,3)]; print('\nautocorrelación del residuo horario (todos los partidos) lags 1,2,3 h:',np.round(ac,3))
B['h']=B.t.dt.floor('h'); Q=B.groupby('h').agg(n=('u','size'),u=('u','mean')).reset_index(); Q=Q[Q.n>=8]
ac2=[np.corrcoef(Q.u.values[:-l]-Q.u.mean(),Q.u.values[l:]-Q.u.mean())[0,1] for l in (1,2,3)]; print('autocorrelación del ROI horario de las alertas lags 1,2,3 h:',np.round(ac2,3))
# T1b: ¿predice el residuo de las 6 h previas (partidos ya terminados) el ROI de la hora siguiente?
G=G.sort_values('ts1'); 
rows=[]
for h in Q.h:
    prev=G[(G.t>=h-pd.Timedelta(hours=7))&(G.t<h-pd.Timedelta(hours=1))]   # terminados antes de h (margen ~1h)
    if len(prev)>=40: rows.append((h,prev.res1.mean(),Q[Q.h==h].u.iloc[0]))
X=pd.DataFrame(rows,columns=['h','prev_res','roi']); print('corr(residuo de partidos de las 7→1 h previas , ROI de la hora siguiente) = %.3f  n=%d'%(X.prev_res.corr(X.roi),len(X)))
X['q']=pd.qcut(X.prev_res,4,labels=False); print(X.groupby('q').agg(res=('prev_res','mean'),roi=('roi','mean'),n=('roi','size')).round(3))
