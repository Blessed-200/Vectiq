import sys,sqlite3,pandas as pd,numpy as np,datetime as dt
sys.path.insert(0,'/tmp/claude-0/-home-claude/7be6db57-c02e-55dc-9cc5-2acd316d0a0e/scratchpad/vq/src')
from vectiq.signals import conjunta as cj
pd.set_option('display.width',200)
sdb=sqlite3.connect('sombra.sqlite'); st3=sqlite3.connect('st3.sqlite'); real={'st3':st3,'st5':sqlite3.connect('st5.sqlite'),'st0':sqlite3.connect('st0.sqlite')}
b=pd.read_sql("select id,rule,ts_ms,game_id,players,side,line,price,result,src from bets",sdb)
print(b.src.value_counts().to_dict(), 'desde',dt.datetime.fromtimestamp(b.ts_ms.min()/1000,dt.UTC).date())
b=b[b.result.isin(['W','L'])].copy(); b['u']=np.where(b.result=='W',b.price-1,-1.0)
b['day']=((b.ts_ms/1000-10*3600)//86400).astype(int)
b['c']=[cj.confluence(sdb,dict(rule=r.rule,game_id=r.game_id,side=r.side,ts_ms=r.ts_ms),real,st3)[0] for r in b.itertuples()]
b.to_pickle('Rb.pkl'); print('apuestas de reglas liquidadas',len(b),'días',b.day.nunique())
def g(x): return pd.Series({'n':len(x),'acierto':(x.u>0).mean(),'ROI':x.u.mean(),'ROI_ic95':1.96*x.u.std()/np.sqrt(max(len(x),1)),'u':x.u.sum()})
D=20791   # día 04/12 (6AM-6AM Cuba)
print('\nPOR REGLA — todo el periodo | solo el día 04/12 | solo lo posterior al estudio (≥03/12 10:00 UTC, ciego)')
T=b.groupby('rule').apply(g); Y=b[b.day==D].groupby('rule').apply(g); N=b[b.ts_ms>=1796292000000].groupby('rule').apply(g)
print(pd.concat([T[['n','acierto','ROI','ROI_ic95']].add_prefix('todo_'),Y[['n','acierto','ROI']].add_prefix('0412_'),N[['n','ROI']].add_prefix('ciego_')],axis=1).round(3).to_string())
print('TOTAL ciego',g(b[b.ts_ms>=1796292000000]).round(3).to_dict())
print('\nESCALERA por nº de señales c, solo datos ciegos (posteriores al estudio):')
n=b[b.ts_ms>=1796292000000]; print(n.groupby(n.c.clip(upper=4)).apply(g).round(3).to_string())
print('\nESCALERA todo el periodo:'); print(b.groupby(b.c.clip(upper=4)).apply(g).round(3).to_string())
print('\nPOR REGLA: sola (c=1) vs coincide (c>=2), todo el periodo'); 
print(pd.concat([b[b.c==1].groupby('rule').apply(g)[['n','ROI']].add_prefix('sola_'),b[b.c>=2].groupby('rule').apply(g)[['n','ROI']].add_prefix('coincide_')],axis=1).round(3).to_string())
