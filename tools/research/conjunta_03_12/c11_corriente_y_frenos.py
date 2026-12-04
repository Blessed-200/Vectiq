import numpy as np, pandas as pd
from sim import events, LAG
pd.set_option('display.width',220)
S=pd.read_pickle('S.pkl'); real=pd.read_pickle('real.pkl'); r=real[real.result.isin(['W','L'])].copy()
W={'R1':1.47,'R2':1.08,'R3':1.01,'R4':1.33,'R5':.65,'R7':1.06,'R10':.98,'R12':.52,'R13':.72,'R37':1.19}
x=S[(~S.es_real)&(S.c>=2)].copy(); x['pct']=0.4*x.rule.map(W); x['day']=((x.ts_ms/1000-10*3600)//86400).astype(int); x=x[x.day>=20784]
# (1) La corriente de la conjunta, alerta a alerta
x=x.sort_values('ts_ms'); loss=(x.u<0).values
def mxs(a):
    b=c=0
    for v in a: c=c+1 if v else 0; b=max(b,c)
    return b
print('CONJUNTA (live): alertas %d  acierto %.0f%%  ROI %.1f%%  racha pérdidas máx %d  racha aciertos máx %d'%(len(x),(~loss).mean()*100,x.u.mean()*100,mxs(loss),mxs(~loss)))
dp=(x.pct*x.u).groupby(x.day).sum()
print('Por día (% de banca, teórico):',{int(k):round(v,1) for k,v in dp.items()},'| días negativos:',int((dp<0).sum()))
# por día comparado con el trío
b=events(); b['day']=((b.ts/1000-10*3600)//86400).astype(int); b=b[b.day>=20784]; bp=(b.p*b.u).groupby(b.day).sum()
print('Trío por día:',{int(k):round(v,1) for k,v in bp.items()})
# Correlación diaria
print('Correl diaria trío–conjunta: %.2f'%np.corrcoef(bp.reindex(dp.index).fillna(0),dp)[0,1])
# (2) ¿R mejor que ST? comparación en igualdad
print('\nROI unitario: ST3 %.1f%% (n %d) | ST5 %.1f%% (%d) | ST0 %.1f%% (%d)'%tuple(v for k in ('ST3','ST5','ST0') for v in (r[r.rule==k].u.mean()*100,(r.rule==k).sum())))
xs=S[~S.es_real]; print('Reglas R: todas %.1f%% (%d) | solas c=1 %.1f%% (%d) | con respaldo c>=2 %.1f%% (%d)'%(xs.u.mean()*100,len(xs),xs[xs.c==1].u.mean()*100,(xs.c==1).sum(),xs[xs.c>=2].u.mean()*100,(xs.c>=2).sum()))
# alertas reales: ¿ganan más cuando alguna regla coincide? (mismo partido bueno)
rr=S[S.es_real]; print('Alertas reales (ST) según haya o no regla de acuerdo (c=1 sola vs c>=2): ',rr.groupby(rr.c>=2).u.agg(n='size',roi=lambda v:v.mean()*100).round(1).to_dict('index'))
# (3) Frenos: repetición de la pausa sobre los 7 días
KW,KROI,DS=100,-0.05,0.06
x['st']=x.ts_ms+LAG; xs_=x.sort_values('st'); u=xs_.u.values
roll=pd.Series(u).rolling(KW).mean(); print('\nFreno ROI-100: mínimo del ROI móvil de 100 alertas = %.1f%%  (umbral −5%%) -> %s'%(roll.min()*100,'SE HABRÍA ACTIVADO' if roll.min()<KROI else 'no se activa'))
print('Freno día 6%%: peor día = %.1f%% de la banca (umbral −6%%) -> %s'%(dp.min(),'se activa' if dp.min()<=-6 else 'no se activa'))
# potencia/falsas alarmas del freno ROI-100 por remuestreo de alertas: con borde real (la tasa observada rebajada) y con borde cero
rng=np.random.default_rng(3); uu=x.u.values; n=len(uu)
def trip(shift,N=3000,L=700):          # L alertas ~ 3 días... 30 días = ~7000; usamos L=7000
    t=0
    for _ in range(N):
        s=rng.choice(uu,7000)+shift; rm=np.convolve(s,np.ones(KW)/KW,'valid'); t+= (rm<KROI).any()
    return t/N
m=uu.mean()
print('Prob. de que el freno-100 se active en 30 días (7.000 alertas): con el borde observado (%+.0f%%): %.1f%% | con el borde rebajado a la mitad (%+.0f%%): %.1f%% | con borde CERO: %.1f%% | con borde −10%%: %.1f%%'%(m*100,trip(0)*100,m*50,trip(-m/2)*100,trip(-m)*100,trip(-m-0.10)*100))
