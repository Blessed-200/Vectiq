import pandas as pd, numpy as np, sqlite3, json, warnings; warnings.filterwarnings('ignore')
pd.set_option('display.width',200)
L='../led9/'
# ---- mercado completo: ROI de Under/Over por escalón respecto al centro (toda la cinta con final)
mk=pd.read_sql("select game_id,k,centre,ladder,final from mkt where final is not null",sqlite3.connect(L+'calibra.sqlite'))
rows=[]
for r in mk.itertuples():
    try: lad=json.loads(r.ladder)
    except Exception: continue
    for l,o,u in lad:
        d=l-r.centre
        rows.append((r.k,round(d,1),l,o,u,r.final,r.game_id))
M=pd.DataFrame(rows,columns=['k','d','l','o','u','f','g'])
M['U']=np.where(M.f<M.l,M.u-1,-1.0); M['O']=np.where(M.f>M.l,M.o-1,-1.0)
M['db']=pd.cut(M.d,[-30,-6,-4,-2,-1,0,1,2,4,6,30])
print('MERCADO COMPLETO (todas las líneas ofrecidas con final; n filas=%d, partidos=%d)'%(len(M),M.g.nunique()))
print('ROI% de apostar Under / Over en cada escalón según (línea − centro), por momento k (0 prepartido, 1 tras set 1, 2 tras set 2)')
for k in (0,1,2):
    x=M[M.k==k].groupby('db',observed=True).agg(n=('U','size'),Under=('U','mean'),Over=('O','mean'),precio_U=('u','mean')); x[['Under','Over']]*=100
    print('k=%d'%k); print(x.round(1).T.to_string())
# ---- stakes reales ST: tope de exposición por partido+lado, en % de banca
def ld(n):
    db=sqlite3.connect(L+n+'.sqlite'); x=pd.read_sql("select ts_ms,game_id,side,price,ev,sets,stake,bankroll_before,pnl,result from bets where result in ('W','L')",db); x['leg']=n; return x
B=pd.concat([ld('st3'),ld('st5'),ld('st0')]); k=B.sets.fillna('').str.count('-')
B=B[((B.leg=='st3')&(B.price>=2.1-1e-9))|((B.leg=='st5')&(B.ev>0.15)&(B.ev<=0.30+1e-9)&(k<=2))|(B.leg=='st0')]
B['pct']=B.stake/B.bankroll_before; B['u']=np.where(B.result=='W',B.price-1,-1.0)
B['dia']=((B.ts_ms/1000-10*3600)//86400).astype(int); B=B[B.dia>=(pd.Timestamp('2026-11-22')-pd.Timestamp('1970-01-01')).days].sort_values('ts_ms').reset_index(drop=True)
B['rk']=B.groupby(['game_id','side']).cumcount(); B['cum_pct']=B.groupby(['game_id','side']).pct.cumsum()-B.pct
def sim(pct,lab,base=None):
    g=(pct*B.u*100); d=g.groupby(B.dia).sum(); c=g.cumsum().values; pk=np.maximum.accumulate(np.r_[0,c])[1:]; dd=(pk-c).max()
    fl=np.mean([min(0,g[gp.index].cumsum().min()) for _,gp in B.groupby('dia')])
    run=best=0
    for v in B.u.values*(pct.values>0):
        run=run+1 if v<0 else 0; best=max(best,run)
    s=1.0 if base is None else base/d.mean()
    print(f'{lab:46s} %banca/día {d.mean():+5.2f} | sd {d.std():4.2f} | días<0 {int((d<0).sum())}/{len(d)} | caída máx {dd:5.2f}% | suelo medio del día {fl:+5.2f}% || A IGUAL GANANCIA (x{s:.2f}): sd {d.std()*s:4.2f}  caída {dd*s:5.2f}%  suelo {fl*s:+5.2f}%')
    return d.mean()
print('\nSTAKES REALES ST3+ST5+ST0 (elegibles, desde 22/11, n=%d, partidos+lado=%d); repetidos=%.0f%%'%(len(B),B.groupby(['game_id','side']).ngroups,100*(B.rk>0).mean()))
b0=sim(B.pct,'A) como está (con tilts y freno)')
for F in (0.012,0.010,0.008):
    room=(F-B.cum_pct).clip(lower=0); sim(np.minimum(B.pct,room),f'B) tope {F*100:.1f}% de banca por partido+lado',b0)
sim(B.pct*np.where(B.rk==0,1.0,0.35),'C) repetidos ×0.35',b0)
sim(B.pct*np.where(B.rk==0,1.0,0.0),'D) solo el primer boleto del partido+lado',b0)
