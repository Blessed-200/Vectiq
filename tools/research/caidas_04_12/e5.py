import sqlite3,json,pandas as pd,numpy as np
c=sqlite3.connect('st2.sqlite'); rows=[]
for gid,k,ts,d in c.execute("select game_id,k,ts_ms,data from obs"):
    d=json.loads(d); a,b=[x.strip() for x in d['players'].split(' vs ')]
    for s in d['sets']: rows.append((gid,k,ts,a,b,s[0]-s[1],s[0]+s[1]))
S=pd.DataFrame(rows,columns=['gid','k','ts','a','b','d','tot']).drop_duplicates(['gid','a','b','d','tot'])
S=S.drop_duplicates(['gid','d','tot'])   # sets repetidos entre k=1 y k=2
print('sets',len(S),'partidos',S.gid.nunique(),'jugadores',len(set(S.a)|set(S.b)))
S.to_pickle('SETS.pkl')
