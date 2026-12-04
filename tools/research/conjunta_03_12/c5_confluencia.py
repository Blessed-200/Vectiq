import numpy as np, pandas as pd
pd.set_option('display.width',250)
l=pd.read_pickle('l.pkl'); real=pd.read_pickle('real.pkl'); real=real[real.result.isin(['W','L'])]
# tabla única de señales: (game, side, ts, strat, u, price)
S=pd.concat([l[['game_id','side','ts_ms','rule','u','fase','price']],real[['game_id','side','ts_ms','rule','u','fase','price']]]).sort_values('ts_ms').reset_index(drop=True)
S['es_real']=S.rule.isin(['ST3','ST5','ST0'])
grp={k:v for k,v in S.groupby(['game_id','side'])}
c=[]
for r in S.itertuples():
    g=grp[(r.game_id,r.side)]
    c.append(1+g[(g.rule!=r.rule)&(g.ts_ms<=r.ts_ms+60_000)].rule.nunique())
S['c']=c; S['cc']=S.c.clip(upper=5)
print('ROI por nº de estrategias coincidentes al momento de la señal (c=1 sola) — SOLO apuestas de reglas')
x=S[~S.es_real]; print(x.groupby('cc').u.agg(n='size',roi=lambda v:v.mean()*100,hit=lambda v:(v>0).mean()*100).round(1).T.to_string())
print('\nIdem, solo alertas reales'); y=S[S.es_real]; print(y.groupby('cc').u.agg(n='size',roi=lambda v:v.mean()*100,hit=lambda v:(v>0).mean()*100).round(1).T.to_string())
print('\nReglas por fase A / B'); print(x.groupby(['cc','fase']).u.agg(n='size',roi=lambda v:v.mean()*100).round(1).unstack().to_string())
print('\nReales por fase A / B'); print(y.groupby(['cc','fase']).u.agg(n='size',roi=lambda v:v.mean()*100).round(1).unstack().to_string())
# ¿hay alguna alerta real ya (c incluye real)? separar: confluencia sin real
S['n_real']=[ (lambda g:(g[(g.es_real)&(g.rule!=r.rule)&(g.ts_ms<=r.ts_ms+60_000)].rule.nunique()))(grp[(r.game_id,r.side)]) for r in S.itertuples()]
S['n_reg']=S.c-1-S.n_real
x=S[~S.es_real]
print('\nApuestas de reglas: ROI por (nº reales coincidentes, nº otras reglas)')
print(x.groupby([x.n_real.clip(upper=2),x.n_reg.clip(upper=3)]).u.agg(n='size',roi=lambda v:v.mean()*100).round(1).unstack().to_string())
S.to_pickle('S.pkl')
