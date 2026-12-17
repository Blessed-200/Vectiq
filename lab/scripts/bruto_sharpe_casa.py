"""(1) ROI bruto de apostar Under en TODOS los partidos con cuotas reales de la cinta (3 reglas fijadas de antemano por posicion en la escalera);
(2) Sharpe diario por flujo; (3) ventaja del modelo frente a la casa (log loss / Brier vs probabilidad implicita sin margen)."""
import numpy as np,pandas as pd
from sklearn.metrics import log_loss,brier_score_loss
d=pd.read_pickle('/home/claude/data/d.pkl'); D=pd.read_pickle('/home/claude/data/pd_D.pkl').set_index('gid')
u=d[(d.k==0)&(d.side=='under')].copy()
u=u.sort_values('t').groupby('gid').head(60)            # primera cotizacion prepartido (todas las lineas de la escalera de ese instante)
t0=u.groupby('gid').t.transform('min'); u=u[u.t<=t0+60000]
u['fin']=u.gid.map(D.fin); u['centre']=u.gid.map(D.centre); u=u[u.fin.notna()]
u['gana']=(u.fin<u.line).astype(int); u['u']=np.where(u.gana==1,u.price-1,-1.0)
assert abs(u.gana.mean()-u.y.mean())<0.01,(u.gana.mean(),u.y.mean())
def regla(nm,fn):
    r=u.groupby('gid',group_keys=False).apply(fn); dm=r.groupby('day').u.mean()
    ci=1.96*dm.std()/np.sqrt(len(dm))
    print(f'{nm:34s} partidos {len(r):5d} | acierto {100*r.gana.mean():5.1f}% | cuota media {r.price.mean():.2f} | ROI {100*r.u.mean():+5.1f}% ±{100*ci:.1f} (por día) | por día: ROI mín {100*dm.min():+.0f}% máx {100*dm.max():+.0f}%, días >0 {100*(dm>0).mean():.0f}%')
    return r
print('== (1) UNDER en todos los partidos, cuotas reales de la escalera prepartido ==')
c=regla('línea más cercana al centro',lambda g:g.iloc[[np.argmin(abs(g.line-g.centre))]] if g.centre.notna().all() else g.iloc[:0])
regla('primer peldaño (línea más baja)',lambda g:g.iloc[[np.argmin(g.line.values)]])
regla('último peldaño (línea más alta)',lambda g:g.iloc[[np.argmax(g.line.values)]])
print('cuota de equilibrio con 58,4%: ',round(1/0.584,2),'| cuota media real en la línea central',round(c.price.mean(),2))
print('\n== (2) SHARPE DIARIO (unidades por día; anualizado ×√365; solo 3 semanas, supone que la ventaja persiste) ==')
O=pd.read_pickle('/home/claude/data/op_ref.pkl'); B=pd.read_pickle('/home/claude/data/c1_picks.pkl'); A=pd.read_pickle('/home/claude/data/azulp_wf.pkl')
O=O[(O.t>=B.t.min())&(O.t<=B.t.max())]
for nm,x in (('operación',O),('azul',B),('AZUL-P',A),('operación+azul',pd.concat([O,B]))):
    x=x.copy(); x['dia']=((x.t/1000-11*3600)//86400).astype(int); s=x.groupby('dia').u.sum(); sr=s.mean()/s.std()
    print(f'{nm:15s} u/día {s.mean():+6.1f} ± {s.std():5.1f} | Sharpe diario {sr:4.2f} | anualizado {sr*np.sqrt(365):5.1f} | por apuesta {x.u.mean()/x.u.std():.3f} | días negativos {(s<0).sum()}/{len(s)}')
print('\n== (3) ¿CUÁNTO SABE EL MODELO MÁS QUE LA CASA? (alertas azul; imp = prob. de la casa sin margen) ==')
y=B.y.astype(int)
for nm,p in (('casa (imp)',B.imp.clip(.01,.99)),('modelo azul (p)',B.p.clip(.01,.99))): print(f'{nm:16s} log loss {log_loss(y,p):.4f} | Brier {brier_score_loss(y,p):.4f}')
print('modelo − casa: log loss',round(log_loss(y,B.p)-log_loss(y,B.imp.clip(.01,.99)),4),'| p medio',round(B.p.mean(),3),'imp medio',round(B.imp.mean(),3),'acierto real',round(y.mean(),3))
print('hueco medio p−imp (lo que el modelo cree saber más que la casa):',round((B.p-B.imp).mean(),3))
