"""¿El volumen que la azul NO elegiria es el que empeora la curva de la operacion? Divide la operacion en 'tronco' (mismo partido y lado que una alerta azul) y 'sobrante'."""
import numpy as np,pandas as pd
O=pd.read_pickle('/home/claude/data/op_ref.pkl'); B=pd.read_pickle('/home/claude/data/c1_picks.pkl')
O=O[(O.t>=B.t.min())&(O.t<=B.t.max())].copy()
ks=set(zip(B.gid,B.side)); O['tronco']=[(g,s) in ks for g,s in zip(O.gid,O.side)]
O['dia']=((O.t/1000-11*3600)//86400).astype(int)
def rep(nm,x):
    x=x.sort_values('t'); s=x.groupby('dia').u.sum(); eq=x.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    tt=x.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    se=x.u.std()/np.sqrt(len(x))
    print(f'{nm:28s} apuestas {len(x):5d} ({len(x)/len(s):3.0f}/día) | acierto {100*x.y.mean():5.1f}% | cuota {x.price.mean():.2f} | ROI {100*x.u.mean():+5.1f}% ±{196*se:.1f} | u/día {s.mean():+5.1f} | Sharpe diario {s.mean()/s.std():4.2f} | caída máx {dd.max():5.1f}u ({dd.max()/s.mean():.2f} días) | laguna más larga {mx:4.1f} h')
print('== OPERACIÓN dividida (22 días) =='); rep('operación completa',O); rep('tronco (azul también apuesta)',O[O.tronco]); rep('sobrante (azul NO apuesta)',O[~O.tronco])
print('\n== por estrategia: tronco vs sobrante ==')
for st,x in O.groupby('st'):
    for t,nm in ((True,'tronco'),(False,'sobrante')):
        y=x[x.tronco==t]
        if len(y)>50: print(f'{st} {nm:9s} n={len(y):5d} acierto {100*y.y.mean():5.1f}% ROI {100*y.u.mean():+5.1f}% cuota {y.price.mean():.2f}')
# ROI marginal del volumen extra segun la frontera: operacion tronco vs completo
tr=O[O.tronco]; sb=O[~O.tronco]
print(f'\nROI del sobrante {100*sb.u.mean():+.1f}% vs línea base "Under en todo" ≈ +7,3%; sobrante aporta {sb.u.sum():+.0f}u de {O.u.sum():+.0f}u ({100*sb.u.sum()/O.u.sum():.0f}%) con {100*len(sb)/len(O):.0f}% de las apuestas')
# curva sin sobrante vs completa: correlacion diaria
a=O.groupby('dia').u.sum(); b=tr.groupby('dia').u.sum(); c=sb.groupby('dia').u.sum()
print('correlación diaria tronco–sobrante:',round(np.corrcoef(b,c)[0,1],2))
