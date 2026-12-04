import numpy as np, pandas as pd
from sim import events, LAG
S=pd.read_pickle('S.pkl'); W={'R1':1.47,'R2':1.08,'R3':1.01,'R4':1.33,'R5':.65,'R7':1.06,'R10':.98,'R12':.52,'R13':.72,'R37':1.19}
x=S[(~S.es_real)&(S.c>=2)].copy(); x['day']=((x.ts_ms/1000-10*3600)//86400).astype(int); x=x[x.day>=20784].sort_values('ts_ms'); x['w']=x.rule.map(W); x['p']=.4*x.w
base=events(); base['day']=((base.ts/1000-10*3600)//86400).astype(int); base=base[base.day>=20784]
def port(E):
    st=E.ts.values+LAG; o=np.argsort(st); pnl=(E.p.values*E.u.values)[o]; eq=np.cumsum(pnl); pk=np.maximum.accumulate(np.r_[0,eq])[1:]; return eq[-1],(eq-pk).min()
def mx(a):
    b=c=0
    for v in a: c=c+1 if v else 0; b=max(b,c)
    return b
def rep(nm,E):
    g,dd=port(pd.concat([base[['ts','p','u']],E[['ts','p','u']]])); g0,d0=port(base[['ts','p','u']])
    allE=pd.concat([base.assign(k='s'),E.assign(k='c')]).sort_values('ts')
    print('%-46s alertas/día %5.0f | gan extra %6.1f | caída cartera %6.2f | gan/caída %5.1f | racha pérdidas por alerta (trío+conj) %2d | solo conj %2d'%(nm,len(E)/6.3,g-g0,dd,g/abs(dd),mx((allE.u<0).values),mx((E.sort_values('ts').u<0).values)))
E0=x.rename(columns={'ts_ms':'ts'})[['ts','p','u','game_id','side']]; rep('V0 actual: una alerta por cada regla',E0)
# V1: por (partido, lado, minuto): una alerta con la regla de mayor peso y stake = suma
x['grp']=x.game_id.astype(str)+x.side+(x.ts_ms//60000).astype(str)
def cons(cap=None):
    rows=[]
    for _,g in x.groupby('grp'):
        r=g.loc[g.w.idxmax()]; p=g.p.sum(); p=min(p,cap) if cap else p
        rows.append((r.ts_ms,p,r.u,r.game_id,r.side))
    return pd.DataFrame(rows,columns=['ts','p','u','game_id','side'])
rep('V1 una alerta por partido-instante, stake suma',cons()); rep('V1b igual, tope 1,2 % por alerta',cons(1.2)); rep('V1c igual, tope 0,8 %',cons(0.8))
# V2: una alerta por partido-lado-INSTANTE pero solo la regla de mayor peso con stake de la suma limitada a 2 reglas
