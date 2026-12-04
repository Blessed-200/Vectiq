# Repetición con el código REAL de conjunta.py sobre la sombra descargada: ¿coincide con la simulación?
import sys, sqlite3, numpy as np, pandas as pd
sys.path.insert(0,'../vq/src')
from vectiq.signals import conjunta
src=sqlite3.connect('led7/sombra.sqlite'); mem=sqlite3.connect(':memory:'); src.backup(mem)
conjunta.init(mem)
st3=sqlite3.connect('led7/st3.sqlite'); real={'st3':st3,'st5':sqlite3.connect('led7/st5.sqlite'),'st0':sqlite3.connect('led7/st0.sqlite')}
# 'alerts' tabla de st3 solo con kinds reales
bets=pd.read_sql("select id,rule,ts_ms,game_id,players,league,side,line,price,result from bets order by ts_ms",mem)
rows=[]
for r in bets.itertuples():
    bet=dict(id=r.id,rule=r.rule,ts_ms=r.ts_ms,game_id=r.game_id,side=r.side)
    c,names=conjunta.confluence(mem,bet,real,st3)
    rows.append((r.id,c))
bets['c']=[c for _,c in rows]; bets['u']=np.where(bets.result=='W',bets.price-1,np.where(bets.result=='L',-1.0,np.nan))
S=pd.read_pickle('S.pkl'); x=S[~S.es_real]
print('n apuestas código real c>=2 liquidadas:',int(((bets.c>=2)&bets.u.notna()).sum()),'| simulación:',int((x.c>=2).sum()))
b2=bets[bets.u.notna()]
print('ROI c>=2 código real: %.1f%%  | simulación %.1f%%'%(b2[b2.c>=2].u.mean()*100,x[x.c>=2].u.mean()*100))
print(b2.groupby(b2.c.clip(upper=5)).u.agg(n='size',roi=lambda v:v.mean()*100).round(1).T.to_string())
