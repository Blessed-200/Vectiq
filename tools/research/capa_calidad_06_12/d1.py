import sqlite3, pandas as pd, numpy as np, json, warnings; warnings.filterwarnings('ignore')
pd.set_option('display.width',230); pd.set_option('display.max_rows',200)
L='led9/'
def ld(n):
    x=pd.read_sql("select ts_ms,game_id,price,ev,sets,result from bets where result in ('W','L')",sqlite3.connect(L+n+'.sqlite')); x['leg']=n.upper(); return x
B=pd.concat([ld('st3'),ld('st5'),ld('st0')]); k=B.sets.fillna('').str.count('-')
B=B[((B.leg=='ST3')&(B.price>=2.1-1e-9))|((B.leg=='ST5')&(B.ev>0.15)&(B.ev<=0.30+1e-9)&(k<=2))|(B.leg=='ST0')]
sel=set(B.game_id)
mk=pd.read_sql("select game_id,k,ts_ms,league,centre,ladder,final from mkt where final is not null",sqlite3.connect(L+'calibra.sqlite'))
mk['dia']=((mk.ts_ms/1000-10*3600)//86400).astype(int); mk['res']=mk.final-mk.centre; mk['sel']=mk.game_id.isin(sel)
mk=mk[mk.dia>=pd.Timestamp('2026-11-22').toordinal()-719163]
print('cobertura: partidos con boleto ST / partidos Masters con final, por día (k0)')
c=mk[mk.k==0].groupby('dia').agg(n=('sel','size'),usados=('sel','sum')); c['pct']=100*c.usados/c.n; print(c.tail(5).round(0).T.to_string()); print('media usados %.0f%%'%c.pct.mean())
# alfa de selección: residuo (final-centro) de partidos elegidos vs no elegidos, por día, k=0 y k=1
for kk in (0,1):
    x=mk[mk.k==kk].groupby(['dia','sel']).res.mean().unstack(); x['dif']=x[True]-x[False]; x['n_sel']=mk[(mk.k==kk)&mk.sel].groupby('dia').size()
    print(f'\nk={kk}: residuo medio elegidos {mk[(mk.k==kk)&mk.sel].res.mean():+.2f} vs no elegidos {mk[(mk.k==kk)&~mk.sel].res.mean():+.2f}  | dif media por día {x.dif.mean():+.2f} (sd {x.dif.std():.2f}) | corr(dif, no elegidos del día)={np.corrcoef(x.dif,x[False])[0,1]:+.2f}')
    print('últimos 6 días (elegidos, no elegidos):',[(int(d),round(r[True],1),round(r[False],1)) for d,r in x.tail(6).iterrows()])
mk.to_pickle('lab2/mk_pool.pkl')
