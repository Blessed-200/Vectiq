import sqlite3, pandas as pd, numpy as np, datetime as dt
from scipy import stats
a=pd.read_sql("select game_id,kind,ts_ms as ats from alerts",sqlite3.connect('st3.sqlite'))
km={'bet':'ST3','st5':'ST5','st0':'ST0'}; a=a[a.kind.isin(km)].copy(); a['leg']=a.kind.map(km)
fr=[]
for n,leg in [('st3','ST3'),('st5','ST5'),('st0','ST0')]:
    b=pd.read_sql("select ts_ms,game_id,side,line,price,result,league,final_total,sets,players from bets",sqlite3.connect(n+'.sqlite')); b['leg']=leg; fr.append(b)
B=pd.concat(fr).merge(a[['game_id','leg','ats']],on=['game_id','leg'])
B=B[B.result.isin(['W','L'])].copy(); B['u']=np.where(B.result=='W',B.price-1,-1.0)
B['day']=((B.ats/1000-10*3600)//86400).astype(int); B=B.sort_values('ats').reset_index(drop=True)
print('alertas liquidadas desde',dt.datetime.fromtimestamp(B.ats.min()/1000,dt.UTC).date(),':',len(B),'días',B.day.nunique(),'ROI',B.u.mean().round(3),'wr',(B.u>0).mean().round(3),'sd por apuesta',B.u.std().round(2))
# 1) ventanas de 117 alertas consecutivas
u=B.u.values; W=117; cs=np.concatenate([[0],np.cumsum(u)]); win=cs[W:]-cs[:-W]
print('ventana de 117: media %.1f sd %.1f | min histórico %.1f | frac ≤ -21.8: %.4f'%(win.mean(),win.std(),win.min(),(win<=-21.8).mean()))
# 2) caída máx por día (intradía) y por 'semana móvil'
def mdd(x):
    c=np.cumsum(x); pk=np.maximum.accumulate(np.concatenate([[0],c]))[1:]; return (c-pk).min()
dd=B.groupby('day').u.apply(lambda s: mdd(s.values)); print('caída máx intradía por día (u):'); print(dd.round(1).to_string())
print('hoy rank: de',len(dd),'días, peor =',dd.min().round(1),'| hoy',dd.loc[20790].round(1))
# 3) Monte Carlo: bloques de días con ROI esperado -> prob. de una caída >=21.8u en un día con ~370 alertas
rng=np.random.default_rng(1); pool=B.u.values
for roi in (0.10,0.13,0.15):
    x=pool-pool.mean()+roi; r=[mdd(rng.choice(x,370)) for _ in range(4000)]; r=np.array(r)
    print('iid ROI %.2f: P(caída intradía ≤ -21.8 en un día de 370) = %.3f ; mediana caída %.1f'%(roi,(r<=-21.8).mean(),np.median(r)))
# 4) por hora UTC histórica
B['hod']=pd.to_datetime(B.ats,unit='ms').dt.hour
g=B[B.day<20790].groupby('hod').u.agg(['size','mean']).round(3); print(g.T.to_string())
