import pandas as pd, numpy as np
O=pd.read_pickle('an8/oos.pkl').sort_values('ts').reset_index(drop=True)
U={'bet':.70,'st0':.65,'st5':1.0}; O['U']=O.kind.map(U); WIN=45*60_000
def run(pcol=None,F_on=True,floor=.28,c=.83,scale=.105,df=O):
    pos=[]; st=np.zeros(len(df)); 
    ts=df.ts.values; gid=df.gid.values; pri=df.pri.values; pr=df.price.values; Uu=df.U.values; p=df[pcol].values if pcol else None
    for i in range(len(df)):
        pos=[x for x in pos if x[0]>ts[i]]        # posiciones aún abiertas
        S=sum(x[2] for x in pos if x[1]==gid[i]); T=sum(x[2] for x in pos)
        F=1/np.sqrt(1+.85*S+.07*max(0,T-3)) if F_on else 1.0
        if pcol is None: m=1.0
        else:
            K=(p[i]-pri[i])*pr[i]/(pr[i]-1); m=1+c*np.tanh(K/scale)
        st[i]=min(2.0,Uu[i]*(floor+max(0,m-floor)*F)); pos.append((ts[i]+WIN,gid[i],st[i]))
    return st
def metr(st,base,df=O):
    s=st*base.sum()/st.sum(); pnl=s*df.u.values; o=np.argsort(df.ts.values+55*60_000,kind='stable'); eq=np.cumsum(pnl[o]); mdd=(eq-np.maximum.accumulate(np.r_[0,eq])[1:]).min()
    dd=pd.Series(pnl).groupby(df.day.values).sum(); return pnl.sum(),mdd,pnl.sum()/s.sum()*100,dd
flat=O.U.values.copy()   # sin tope por partido repetido: referencia cruda
cap=O.U.values*np.where(O.groupby('gid').cumcount()>=1,.5,1.0)   # lo que hace hoy el bot (tope x0,5)
V={'actual: plano con tope por partido (×0,5)':cap,
   'solo freno de exposición (sin probabilidad)':run(None,True),
   'prior de estrategia + freno':run(None,True),
   'p modelo SIN jugadores + freno':run('p_np'),
   'p modelo CON jugadores + freno':run('p_pl'),
   'p con jugadores, SIN freno':run('p_pl',False)}
base=cap; b_pnl,b_mdd,b_roi,b_d=metr(base,base)
print(f'{"variante (igual capital que el actual)":48s} PnL     MDD    ROI    días mejor (de {O.day.nunique()}) | t diario')
for nm,s in V.items():
    pnl,mdd,roi,d=metr(s,base); dl=d-b_d; print(f'{nm:48s} {pnl:7.1f} {mdd:7.2f} {roi:6.2f}%  {int((dl>0).sum()):2d}  |  {dl.mean()/(dl.std()/np.sqrt(len(dl))+1e-9):+.2f}')
# prueba de azar para la parte de probabilidad: barajar p_pl dentro de (día, estrategia)
rng=np.random.default_rng(4); obs=metr(V['p modelo CON jugadores + freno'],base)[0]; pp=[]; mm=[]
for _ in range(300):
    X=O.copy(); X['ps']=X.groupby(['day','kind']).p_pl.transform(lambda s:rng.permutation(s.values)); s=run('ps',True,df=X); r=metr(s,base,X); pp.append(r[0]); mm.append(r[1])
pp=np.array(pp); mm=np.array(mm); print(f'\nPnL con p real {obs:.1f} frente a p barajada: media {pp.mean():.1f} sd {pp.std():.1f}; P(azar >= real) = {(pp>=obs).mean():.3f}')
print(f'MDD con p real {metr(V["p modelo CON jugadores + freno"],base)[1]:.2f} frente a barajada: media {mm.mean():.2f}')
