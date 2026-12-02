import pandas as pd, numpy as np, sqlite3, glob
# ---------- 1) tabla de partidos: nombres, centro prepartido (k=0), final, hora de inicio
st=pd.read_pickle('an5/stage_all.pkl'); f=pd.read_pickle('an7/finals.pkl')
k0=st[(st.k==0)&st.centre.notna()&(st.centre>85)&(st.centre<135)][['gid','home','away','centre','ts']].rename(columns={'centre':'c0','ts':'t0'})
k0['final']=k0.gid.map(f.final)
m=pd.read_parquet('zipx/results/matches.parquet').set_index('gid'); k0['start']=k0.gid.map(m.start)*1000
G=[k0]
# partidos posteriores a la cinta del laboratorio: ledger calibra (k=0 + final) con nombres de sombra
s=sqlite3.connect('led6/sombra.sqlite'); names=pd.read_sql("select game_id gid,home,away from games",s)
c=sqlite3.connect('led6/calibra.sqlite'); mk=pd.read_sql("select game_id gid,ts_ms,centre,final from mkt where k=0",c)
mk=mk.sort_values('ts_ms').groupby('gid').agg(t0=('ts_ms','first'),c0=('centre','first'),final=('final','max')).reset_index()
late=mk.merge(names,on='gid'); late=late[~late.gid.isin(k0.gid)]; late['start']=late.t0
G.append(late[['gid','home','away','c0','t0','final','start']])
games=pd.concat(G,ignore_index=True).drop_duplicates('gid')
games=games[games.c0.notna()]; print('partidos con centro:',len(games),' con final:',games.final.notna().sum(), pd.to_datetime(games.t0.min(),unit='ms'),pd.to_datetime(games.t0.max(),unit='ms'))
games.to_pickle('an8/games.pkl')
# ---------- 2) alertas Under reales con su fila de apuesta
al=pd.read_sql("select game_id gid,kind,ts_ms alert_ms from alerts where kind in ('bet','st0','st5')",sqlite3.connect('led6/st3.sqlite'))
rows=[]
for fl,kind in [('st3','bet'),('st5','st5'),('st0','st0')]:
    b=pd.read_sql("select game_id gid,players,sets,line,price,result,final_total,ts_ms from bets where side='under'",sqlite3.connect(f'led6/{fl}.sqlite'))
    b=b.merge(al[al.kind==kind],on='gid'); b['kind']=kind; rows.append(b)
A=pd.concat(rows,ignore_index=True); A=A[A.result.isin(['W','L'])].copy()
A['ts']=A.alert_ms; A['u']=np.where(A.result=='W',A.price-1,-1.0); A['y']=(A.result=='W').astype(float)
def pset(s):
    if not isinstance(s,str) or not s: return []
    return [tuple(int(x) for x in p.split('-')) for p in s.split(';') if '-' in p]
A['S']=A.sets.map(pset); A['k']=A.S.map(len); A['pts']=A.S.map(lambda S:sum(a+b for a,b in S)); A['sab']=A.S.map(lambda S:sum(abs(a-b) for a,b in S))
A['lastm']=A.S.map(lambda S:(S[-1][0]-S[-1][1]) if S else 0)
nm=A.players.str.split(' vs ',expand=True); A['a']=nm[0]; A['b']=nm[1]
A['day']=((A.ts-36_000_000)//86_400_000).astype(int)
A=A.sort_values('ts').reset_index(drop=True)
print('alertas Under liquidadas',len(A),A.kind.value_counts().to_dict(),' días',A.day.nunique())
A.to_pickle('an8/alerts.pkl'); print(A.groupby('kind').agg(roi=('u','mean'),hit=('y','mean')).round(3))
