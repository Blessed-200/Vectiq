import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
O=pd.read_pickle('O.pkl'); O=O.sort_values('ts')
def curva(x,lab):
    # curva aditiva en unidades por boleto, día Cuba 6AM-6AM
    d=x.groupby('dia_cuba').u.sum(); n=x.groupby('dia_cuba').u.size()
    c=x.u.cumsum().values; pk=np.maximum.accumulate(np.r_[0,c])[1:]; dd=(pk-c).max()
    # racha de pérdidas máxima (boletos) y días negativos; "suelo diario": peor punto del día respecto al inicio
    run=best=0
    for v in x.u.values:
        run=run+1 if v<0 else 0; best=max(best,run)
    fl=[]
    for dday,gp in x.groupby('dia_cuba'):
        cc=gp.u.cumsum().values; fl.append(min(0,cc.min()))
    # caída máxima vs unidades/día
    print(f'{lab:26s} bol/día {len(x)/len(d):5.0f} | u/día {d.mean():+6.1f} | días negativos {int((d<0).sum())}/{len(d)} | caída máx {dd:5.1f} u ({dd/max(1e-9,d.mean()):.1f} días de ganancia) | peor racha {best:3d} bol | sd diario {d.std():5.1f} | u/día÷sd {d.mean()/d.std():.2f} | suelo medio del día {np.mean(fl):+5.1f}')
for lab,m in (('TODO',O.ev>-9),('EV>=0.10',O.ev>=0.10),('EV>=0.15',O.ev>=0.15),('EV>=0.20',O.ev>=0.20),('EV>=0.25',O.ev>=0.25),('top 50% del día',O.q>=0.5)):
    curva(O[m],lab)
print('\n--- solo ST reales ---')
S=O[O.tipo=='real']
for lab,m in (('ST todo',S.ev>-9),('ST EV>=0.10',S.ev>=0.10),('ST EV>=0.20',S.ev>=0.20)): curva(S[m],lab)
# deduplicar por partido+lado (una sola apuesta por partido y lado: la de mayor EV) para ver el efecto sin solape
D=O.sort_values('ev',ascending=False).drop_duplicates(['game_id','lado']).sort_values('ts')
print('\n--- una apuesta por partido+lado (la de mayor EV del modelo, n=%d) ---'%len(D))
for lab,m in (('dedup todo',D.ev>-9),('dedup EV>=0.10',D.ev>=0.10),('dedup EV>=0.20',D.ev>=0.20)): curva(D[m],lab)
# ¿qué variables mueven el modelo? comparar medias en EV alto vs bajo
hi=O[O.ev>=0.20]; lo=O[O.ev<0.05]
v=['pl_min','x_centro','mov1','rem','ns','hora','cuota','conc_prev']
print('\nperfil EV>=0.20 vs EV<0.05:'); print(pd.DataFrame({'alto':hi[v].mean(),'bajo':lo[v].mean()}).round(2).T.to_string())
print(hi.estrategia.value_counts().head(8).to_dict()); print('hora Cuba bajo ROI:'); O['hb']=(O.hora//3*3).astype(int); print(O.groupby('hb').apply(lambda x: pd.Series({'n':len(x),'ROI':round(100*x.u.mean(),1)})).T.to_string())
