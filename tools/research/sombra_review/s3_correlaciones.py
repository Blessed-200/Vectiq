import sqlite3, numpy as np, pandas as pd
b=pd.read_pickle('an6/sombra2.pkl'); b=b[b.result.isin(['W','L'])].copy()
t0=b.ts_ms.min(); print('inicio sombra',pd.to_datetime(t0,unit='ms'),'fin',pd.to_datetime(b.ts_ms.max(),unit='ms'))
def u(r): return np.where(r.result=='W',r.price-1,np.where(r.result=='L',-1.0,0.0))
real=[]
for f,k in [('st3','ST3'),('st5','ST5'),('st0','ST0')]:
    c=sqlite3.connect(f'led6/{f}.sqlite')
    bets=pd.read_sql("select * from bets where result in ('W','L')",c)
    kind={'st3':'bet','st5':'st5','st0':'st0'}[f]
    al=pd.read_sql(f"select game_id from alerts where kind='{kind}'",sqlite3.connect('led6/st3.sqlite'))
    bets=bets[bets.game_id.isin(al.game_id)].drop_duplicates('game_id')
    bets=bets[bets.ts_ms>=t0].copy(); bets['u']=u(bets); bets['rule']=k; real.append(bets[['rule','game_id','ts_ms','side','price','u','result']])
real=pd.concat(real); print(real.groupby('rule').agg(n=('u','size'),roi=('u','mean')).round(3))
# bloques de 6 h
def blk(ts): return (ts//(6*3600*1000))
b['blk']=blk(b.ts_ms); real['blk']=blk(real.ts_ms)
P=pd.concat([b[['rule','blk','u']],real[['rule','blk','u']]])
M=P.pivot_table(index='blk',columns='rule',values='u',aggfunc='sum',fill_value=0)
C=M.corr().round(2)
order=['ST3','ST5','ST0','R1','R2','R3','R4','R5','R7','R10','R12','R13','R37']
print('blocks',len(M)); print(C.loc[order,order].to_string())
# correlacion diaria con ST3 (principal)
print('\nCorr bloques 6h con cada alerta real:'); print(C.loc[[r for r in order if r.startswith('R')],['ST3','ST5','ST0']].T.to_string())
# la apuesta de la regla coincide en partido y lado con una alerta real?
r2=real.copy(); key=r2.groupby('game_id').side.apply(set)
b['mismo_lado']=[ (g in key.index and s in key[g]) for g,s in zip(b.game_id,b.side)]
b['partido_real']=b.game_id.isin(key.index)
print('\nregla | n | %mismo partido y lado | %mismo partido lado contrario | ROI coincide | ROI no coincide')
for r,g in b.groupby('rule'):
    ml=g[g.mismo_lado]; ct=g[g.partido_real&~g.mismo_lado]; nc=g[~g.mismo_lado]
    print(f'{r:4s} {len(g):4d} {len(ml)/len(g)*100:5.1f} {len(ct)/len(g)*100:5.1f} {ml.u.mean()*100 if len(ml) else float("nan"):7.1f} {nc.u.mean()*100:7.1f}')
b.to_pickle('an6/sombra3.pkl'); real.to_pickle('an6/real.pkl')
