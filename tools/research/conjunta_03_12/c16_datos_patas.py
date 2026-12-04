import numpy as np, pandas as pd
from sim import events, LAG
S=pd.read_pickle('S.pkl'); W={'R1':1.47,'R2':1.08,'R3':1.01,'R4':1.33,'R5':.65,'R7':1.06,'R10':.98,'R12':.52,'R13':.72,'R37':1.19}
def build():
    b=events(); b=b.rename(columns={'rule':'leg'})[['ts','p','u','leg','gid']]
    x=S[(~S.es_real)&(S.c>=2)].copy(); x['w']=x.rule.map(W); x['p']=.4*x.w; x['grp']=x.game_id.astype(str)+x.side+(x.ts_ms//60000).astype(str)
    rows=[]
    for _,g in x.groupby('grp'):
        r=g.loc[g.w.idxmax()]; rows.append((r.ts_ms,g.p.sum(),r.u,'CONJ',r.game_id,r.price))
    c=pd.DataFrame(rows,columns=['ts','p','u','leg','gid','price'])
    E=pd.concat([b,c]).sort_values('ts').reset_index(drop=True); E['st']=E.ts+LAG; E['day']=((E.ts/1000-10*3600)//86400).astype(int)
    return E[E.day>=20784].reset_index(drop=True)
if __name__=='__main__':
    E=build(); E.to_pickle('E.pkl'); print(E.groupby('leg').agg(n=('p','size'),expo=('p','sum'),roi=('u','mean')).round(2))
