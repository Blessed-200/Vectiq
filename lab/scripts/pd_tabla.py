"""PDField paso 0: tabla de partidos completos (sets, total, centro de la casa) con historia por jugador."""
import pickle,numpy as np,pandas as pd
G,META,FIN=pickle.load(open('/home/claude/data/games.pkl','rb'))
mk=pd.read_pickle('/home/claude/data/market.pkl')
rows=[]
for gid,rs in G.items():
    fin=FIN.get(gid)
    if fin is None: continue
    best=None
    for r in rs:
        s=r[3]
        if s and sum(a+b for a,b in s)==fin: best=s;break
    if best is None: continue
    n=len(best); w=sum(a>b for a,b in best); 
    if max(w,n-w)!=4: continue
    rows.append((gid,best,fin))
T=pd.DataFrame(rows,columns=['gid','sets','fin'])
meta=pickle.load(open('/home/claude/data/info.pkl','rb'))
T['league']=[meta[g]['league'] for g in T.gid];T['home']=[meta[g]['home'] for g in T.gid];T['away']=[meta[g]['away'] for g in T.gid]
T['start']=[meta[g]['start'] for g in T.gid]
T['N']=T.sets.map(len)
m0=mk.sort_values('t').groupby('g').first().reset_index()  # primer cotización
T=T.merge(m0[['g','centre','vig','low_line','low_under','low_over','k']].rename(columns={'g':'gid'}),on='gid',how='left')
T=T.sort_values('start').reset_index(drop=True)
T.to_pickle('/home/claude/data/pd_T.pkl')
print(len(T),T.centre.notna().mean(),T.k.value_counts().head(),T.start.min(),T.start.max())
print(T.N.value_counts(normalize=True).sort_index())
