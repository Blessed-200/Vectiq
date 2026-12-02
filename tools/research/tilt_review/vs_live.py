import pandas as pd, numpy as np, sys
exec(open('an8/size.py').read().split("flat=O.U.values.copy()")[0])   # reutiliza O, run, metr
G=pd.read_pickle('an8/games.pkl'); Gf=G[G.final.notna()].copy(); Gf['res']=Gf.final-Gf.c0; Gf['avail']=Gf.start+90*60_000
LAM,HALF,C,LO,HI,ZC=250.0,5.0,0.52,0.4,1.6,3.0
def fit(cut):
    g=Gf[Gf.avail<=cut]
    if len(g)<400: return None
    names=sorted(set(g.home)|set(g.away)); ix={p:i for i,p in enumerate(names)}; P=len(names)
    ia=g.home.map(ix).values; ib=g.away.map(ix).values; y=g.res.values; age=np.maximum((cut-g.start.values)/86.4e6,0); w=0.5**(age/HALF)
    mu=np.average(y,weights=w); y=y-mu; M=np.zeros((P,P)); np.add.at(M,(ia,ia),w); np.add.at(M,(ib,ib),w); np.add.at(M,(ia,ib),w); np.add.at(M,(ib,ia),w); M[np.diag_indices(P)]+=LAM
    rhs=np.zeros(P); np.add.at(rhs,ia,w*y); np.add.at(rhs,ib,w*y); th=np.linalg.solve(M,rhs); s=th[ia]+th[ib]; sd=float(np.std(s)) or 1.0
    m=np.clip(1-C*np.clip(s/sd,-ZC,ZC),LO,HI); return {p:float(th[ix[p]]) for p in names},sd,float(m.mean())
mult=pd.Series(1.0,index=O.index)
for D in sorted(O.day.unique()):
    cut=D*86_400_000+36_000_000; F=fit(cut); te=O[O.day==D]
    if F is None: continue
    th,sd,nm=F
    def mm(r):
        if r.a not in th or r.b not in th: return 1.0
        z=np.clip((th[r.a]+th[r.b])/sd,-ZC,ZC); return float(np.clip(1-C*z,LO,HI)/nm)
    mult[te.index]=[mm(r) for r in te.itertuples()]
O['mult_live']=mult; print('multiplicador vivo: media %.3f sd %.3f (min %.2f, max %.2f)'%(mult.mean(),mult.std(),mult.min(),mult.max()))
cap=O.U.values*np.where(O.groupby('gid').cumcount()>=1,.5,1.0)
live=cap*O.mult_live.values
O['rank_live']=O.mult_live
b_pnl,b_mdd,b_roi,b_d=metr(live,live)
# sustitutos: formula con probabilidad (jugadores) y sus combinaciones, siempre contra el tilt vivo y a igual capital
V={'plano con tope (sin tilt)':cap,
   'ACTUAL EN VIVO: tilt de jugadores':live,
   'Continua-lite: p con jugadores + freno':run('p_pl'),
   'Continua-lite sin freno':run('p_pl',False),
   'tilt vivo × freno de exposición':live*(run(None,True)/ (O.U.values*(.28+.72*1.0)) ),
   'tilt vivo × (p con jug. relativa al prior)':None}
# combinación multiplicativa suave: tilt vivo × m_p (m de la fórmula, sin freno)
def mfrac(pcol):
    K=(O[pcol]-O.pri)*O.price/(O.price-1); return 1+.83*np.tanh(K/.105)
V['tilt vivo × m(p con jug.)']=live*mfrac('p_pl').values
V['tilt vivo × m(p con jug.) y freno']=live*np.maximum(.28,mfrac('p_pl').values)/1.0*(run('p_pl')/np.maximum(O.U.values*np.maximum(.28,mfrac('p_pl').values),1e-9))
V={k:v for k,v in V.items() if v is not None}
print(f'\n{"variante (igual capital que el tilt EN VIVO)":50s} PnL     MDD    ROI   días mejor/{O.day.nunique()} | t')
for nm,s in V.items():
    pnl,mdd,roi,d=metr(np.asarray(s),live); dl=d-b_d; print(f'{nm:50s} {pnl:7.1f} {mdd:7.2f} {roi:6.2f}%  {int((dl>0).sum()):2d} | {dl.mean()/(dl.std()/np.sqrt(len(dl))+1e-9):+.2f}')
O.to_pickle('an8/oos2.pkl')
# permutaciones: ¿la parte de p añade algo sobre el tilt vivo?
rng=np.random.default_rng(6); s_real=np.asarray(V['tilt vivo × m(p con jug.)']); real=metr(s_real,live)[0]; pp=[]
for _ in range(500):
    X=O.copy(); X['ps']=X.groupby(['day','kind']).p_pl.transform(lambda s:rng.permutation(s.values)); K=(X.ps-X.pri)*X.price/(X.price-1); m=1+.83*np.tanh(K/.105); pp.append(metr(live*m.values,live,X)[0])
pp=np.array(pp); print(f'\ntilt vivo × m(p): PnL real {real:.1f} | con p barajada media {pp.mean():.1f} sd {pp.std():.1f}; P(azar>=real)={(pp>=real).mean():.3f}')
# calidad probabilística comparada: el tilt vivo como "predictor"
O['q_live']=pd.qcut(O.mult_live.rank(method='first'),5,labels=False); O['q_p']=pd.qcut(O.p_pl.rank(method='first'),5,labels=False)
print('\nROI por quintil del tilt vivo:',O.groupby('q_live').u.mean().round(3).to_dict()); print('ROI por quintil de p (modelo):',O.groupby('q_p').u.mean().round(3).to_dict())
print('correlación rango tilt vivo vs p modelo: %.3f'%O[['mult_live','p_pl']].corr(method='spearman').iloc[0,1])
