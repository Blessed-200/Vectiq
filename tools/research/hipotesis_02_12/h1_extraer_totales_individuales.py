import pandas as pd, numpy as np, glob, json
from multiprocessing import Pool
def groups(q):
    G={}
    for g,sel,line,price in q:
        G.setdefault(g,{}).setdefault(sel,{})[line]=price
    return G
def ladder(G,g,so,su):
    if g not in G or so not in G[g] or su not in G[g]: return None
    rows=[(l,G[g][so][l],G[g][su][l]) for l in G[g][so] if l in G[g][su] and G[g][so][l]>1 and G[g][su][l]>1]
    if not rows: return None
    rows.sort(); ln,ov,un=(np.array(c,float) for c in zip(*rows)); pu=(1/un)/((1/un)+(1/ov)); return ln,pu
def kstate(sets):
    if not sets or sets[-1]!=[0,0]: return None
    prev=sets[:-1]
    if any(not(max(a,b)>=11 and abs(a-b)>=2) for a,b in prev): return None
    return len(prev)
def work(f):
    h=pd.read_parquet(f,columns=['ts','gid','sets','quotes']); out={}
    for ts,gid,s,q in zip(h.ts.values,h.gid.values,h.sets.values,h.quotes.values):
        try: sets=json.loads(s); Q=json.loads(q)
        except Exception: continue
        k=kstate(sets)
        if k is None or k>3: continue
        G=groups(Q); T=ladder(G,17,9,10); H=ladder(G,15,11,12); A=ladder(G,62,13,14)
        if T is None or H is None or A is None: continue
        out[(int(gid),k)]=(int(ts),T,H,A,G.get(2),G.get(1))     # nos quedamos con el último estado de cada (partido, etapa)
    return out
if __name__=='__main__':
    fs=sorted(glob.glob('zipx/data/hourly/*.parquet')); res={}
    with Pool(8) as p:
        for o in p.imap(work,fs,chunksize=8):
            for k,v in o.items():
                if k not in res or v[0]>res[k][0]: res[k]=v
    pd.to_pickle(res,'an9/coh_raw.pkl'); print('estados (partido,etapa):',len(res))
