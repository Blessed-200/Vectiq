import pandas as pd, numpy as np, json, sqlite3, glob
Z='zipx/results/'
m=pd.read_parquet(Z+'matches.parquet'); cal=pd.read_parquet(Z+'calibra_market.parquet')
def js(s):
    try: return json.loads(s)
    except Exception: return []
fin=m.set_index('gid').final.copy(); src=pd.Series(np.where(fin.notna(),'tape',''),index=fin.index)
# 1) ledgers de calibra (todas las copias)
led={}
for p in sorted(glob.glob('led*/calibra.sqlite')):
    try:
        d=pd.read_sql("select game_id g,max(final) f from mkt where final is not null group by game_id",sqlite3.connect(p))
        for g,f in zip(d.g,d.f): led[g]=f
    except Exception as e: pass
for g,f in cal.dropna(subset=['final']).groupby('gid').final.max().items(): led.setdefault(g,f)
ml=fin.isna() & fin.index.isin(list(led.keys())); fin[ml]=[led[g] for g in fin.index[ml]]; src[ml]='ledger'
# 2) último estado de la cinta si el partido terminó (un lado con 4 sets, sets cerrados)
def done(S):
    if not S: return None
    wa=sum(1 for a,b in S if a>b and a>=11 and a-b>=2); wb=sum(1 for a,b in S if b>a and b>=11 and b-a>=2)
    ok=all((max(a,b)>=11 and abs(a-b)>=2) for a,b in S)
    return sum(a+b for a,b in S) if (ok and max(wa,wb)>=4 and len(S)==wa+wb) else None
mm=m.set_index('gid')
for g in fin.index[fin.isna()]:
    v=done(js(mm.at[g,'last_sets']))
    if v: fin[g]=v; src[g]='lastsets'
print('finales: ',src.value_counts().to_dict(),' aún faltan',fin.isna().sum(),'de',len(fin))
# comprobación: donde hay 2 fuentes, ¿coinciden?
chk=[(fin[g],led[g]) for g in fin.index if src[g]=='tape' and g in led]
print('tape vs ledger coincide:',np.mean([a==b for a,b in chk]).round(4),len(chk))
chk=[(mm.at[g,'final'],done(js(mm.at[g,'last_sets']))) for g in fin.index[src=='tape'][:5000]]
chk=[(a,b) for a,b in chk if b]; print('tape vs lastsets coincide:',np.mean([a==b for a,b in chk]).round(4),len(chk))
out=pd.DataFrame({'final':fin,'src':src}); out.to_pickle('an7/finals.pkl')
