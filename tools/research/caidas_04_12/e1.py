import sqlite3,json,pandas as pd,numpy as np
c=sqlite3.connect('st2.sqlite'); rows=[]
for gid,k,ts,d in c.execute("select game_id,k,ts_ms,data from obs"):
    d=json.loads(d); rows.append((gid,k,ts,d['league'],d['players'],d.get('centre'),json.dumps(d['sets']),d.get('start_ts'),d.get('line'),d.get('price'),d.get('over')))
O=pd.DataFrame(rows,columns=['gid','k','ts','league','players','centre','sets','start_ts','line','price','over'])
m=sqlite3.connect('calibra.sqlite'); M=pd.read_sql("select game_id gid,k,centre c,final from mkt",m)
fin=M.dropna(subset=['final']).groupby('gid').final.max().astype(float)
c0=M[M.k==0].set_index('gid').c
O1=O[O.k==1].drop_duplicates('gid').set_index('gid'); O2=O[O.k==2].drop_duplicates('gid').set_index('gid')
G=O1[['ts','league','players','centre','sets','start_ts']].rename(columns={'centre':'c1','sets':'sets1','ts':'ts1'})
G['c2']=O2.centre; G['c0']=c0; G['final']=fin; G=G.dropna(subset=['final','c1']).copy()
G['res1']=G.final-G.c1; G['res0']=G.final-G.c0
G['s1']=G.sets1.map(lambda s:json.loads(s)[0]); G['s1tot']=G.s1.map(sum); G['s1diff']=G.s1.map(lambda x:abs(x[0]-x[1]))
G['t']=pd.to_datetime(G.ts1,unit='ms'); G['day']=((G.ts1/1000-10*3600)//86400).astype(int)
G['a'],G['b']=zip(*G.players.map(lambda s:[x.strip() for x in s.split(' vs ')]))
G.to_pickle('G.pkl'); print(len(G),G.t.min(),G.t.max()); print(G[['res0','res1']].describe().round(2))
# ventana de la caída
w0,w1=pd.Timestamp('2026-12-04 02:28'),pd.Timestamp('2026-12-04 09:44')
W=G[(G.t>=w0)&(G.t<=w1)]; R=G[(G.t<w0)|(G.t>w1)]
print('\nVENTANA 02:28-09:44 UTC: %d partidos | resto: %d'%(len(W),len(R)))
for col in ('res0','res1'):
    print(col,'ventana %.2f (se %.2f) | resto %.2f | diferencia %.2f'%(W[col].mean(),W[col].std()/np.sqrt(len(W)),R[col].mean(),W[col].mean()-R[col].mean()))
print('puntos del set 1 en ventana %.1f vs resto %.1f ; paliza(≥6 dif) %.2f vs %.2f'%(W.s1tot.mean(),R.s1tot.mean(),(W.s1diff>=6).mean(),(R.s1diff>=6).mean()))
# percentil de la ventana entre todas las ventanas de 7.3 h (muestreo por inicios cada hora)
h=pd.date_range(G.t.min().floor('h'),G.t.max()-pd.Timedelta(hours=7.3),freq='1h'); vals=[]
for s in h:
    x=G[(G.t>=s)&(G.t<s+pd.Timedelta(hours=7.3))]; 
    if len(x)>60: vals.append((s,x.res1.mean(),len(x)))
V=pd.DataFrame(vals,columns=['s','m','n']); print('ventanas de 7.3 h: n=%d media %.2f sd %.2f ; la de la caída: %.2f -> percentil %.1f%% (mayor = peor para Under)'%(len(V),V.m.mean(),V.m.std(),W.res1.mean(),(V.m<W.res1.mean()).mean()*100))
print(V.sort_values('m',ascending=False).head(6).round(2).to_string())
print('\npor liga (ventana vs resto): res1')
print(pd.concat([W.groupby('league').res1.agg(['size','mean']).add_prefix('vent_'),R.groupby('league').res1.agg(['size','mean']).add_prefix('rest_')],axis=1).round(2).to_string())
