import sys,sqlite3,pandas as pd,numpy as np
sys.path.insert(0,'/tmp/claude-0/-home-claude/7be6db57-c02e-55dc-9cc5-2acd316d0a0e/scratchpad/vq/src')
from vectiq.signals.players import Ratings
G=pd.read_pickle('G.pkl')
def fit_before(t):
    X=G[G.t<t]; rows=list(zip(X.a,X.b,X.res1,X.ts1/86.4e6)); r=Ratings(); r.fit(rows,t.timestamp()/86400.0); return r
t0=pd.Timestamp('2026-12-04 02:28'); t1=pd.Timestamp('2026-12-04 09:44')
r=fit_before(t0); W=G[(G.t>=t0)&(G.t<=t1)].copy()
mu=G[G.t<t0].res1.mean()
W['pred']=[ (r.theta.get(a,0)+r.theta.get(b,0)) for a,b in zip(W.a,W.b)]   # theta ya centrado en mu
W['pred']+=np.average(G[G.t<t0].res1,weights=0.5**((t0.timestamp()/86400-G[G.t<t0].ts1/86.4e6)/15))
print('Ratings con datos hasta 02:28; partidos de la ventana',len(W))
print('residuo real medio %.2f | predicho por jugadores %.2f | diferencia %.2f (se %.2f)'%(W.res1.mean(),W.pred.mean(),W.res1.mean()-W.pred.mean(),(W.res1-W.pred).std()/np.sqrt(len(W))))
print('correlación pred vs real dentro de la ventana: %.2f  | misma correlación en el resto: '%np.corrcoef(W.pred,W.res1)[0,1],end='')
R=G[G.t>=t0-pd.Timedelta(days=7)][G.t<t0].copy(); 
R['pred']=[(r.theta.get(a,0)+r.theta.get(b,0)) for a,b in zip(R.a,R.b)]; print('%.2f (n=%d, ojo: en muestra)'%(np.corrcoef(R.pred,R.res1)[0,1],len(R)))
# jugadores de la ventana
P=pd.concat([W[['a','res1','pred']].rename(columns={'a':'p'}),W[['b','res1','pred']].rename(columns={'b':'p'})])
g=P.groupby('p').agg(n=('res1','size'),real=('res1','mean'),pred=('pred','mean')); g['dif']=g.real-g.pred; g['theta']=[r.theta.get(p,np.nan) for p in g.index]
print('jugadores distintos en la ventana:',len(g),'| partidos por jugador medio %.1f'%g.n.mean())
print(g.sort_values('dif',ascending=False).head(12).round(1).to_string())
# ¿cuántos jugadores 'nuevos' sin rating?
print('partidos con algún jugador sin rating:',sum((a not in r.theta) or (b not in r.theta) for a,b in zip(W.a,W.b)),'de',len(W))
W.to_pickle('W_ventana.pkl')
