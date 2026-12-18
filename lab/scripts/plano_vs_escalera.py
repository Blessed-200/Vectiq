"""¿Escalera o plano? Mismo dinero medio por apuesta. Ventanas de 7 apuestas, días, y escaleras suavizadas."""
import numpy as np,pandas as pd
H=pd.read_pickle('/home/claude/data/herr_bets22.pkl').sort_values('t').reset_index(drop=True)
r=np.where(H.y==1,H.price-1,-1.0); H['r']=r
def stats(s):
    m=s/s.mean(); u=m*H.r.values; d=pd.Series(u).groupby(H.dia.values).sum(); eq=np.cumsum(u); dd=(np.maximum.accumulate(np.concatenate([[0],eq]))[1:]-eq).max()
    return m,u,d,dict(roi=100*u.sum()/m.sum(),ud=d.mean(),sh=d.mean()/d.std(),dd=dd,worst=d.min())
flat=np.ones(len(H)); mf,uf,df_,sf=stats(flat)
print('Escaleras suavizadas (mult = 1 + s·(escalera−1)); misma apuesta media; 22 días, %d apuestas'%len(H))
print(f"{'fuerza s':>9} {'tramos A+/C':>12} | ROI | u/día | Sharpe día | caída máx u | peor día || ventanas de 7 apuestas peor que plano | días peores que plano | diferencia diaria (t)")
for sfac in (0,0.25,0.5,1.0,1.5):
    mult=np.clip(1+sfac*(H.mult.values-1),0.05,None); m,u,d,st=stats(mult)
    W=7; k=len(H)//W; a=u[:k*W].reshape(k,W).sum(1); b=uf[:k*W].reshape(k,W).sum(1)
    diff=d-df_; t=diff.mean()/(diff.std()/np.sqrt(len(diff))) if sfac>0 else 0
    print(f"{sfac:9.2f} {m.max()/max(m.min(),1e-9):6.1f}x/1 | {st['roi']:+5.1f}% {st['ud']:5.1f} {st['sh']:8.2f} {st['dd']:10.1f} {st['worst']:+9.1f} || {100*(a<b).mean() if sfac>0 else 0:8.0f}% {100*(a<b-1e-9).mean() if sfac>0 else 0:0.0f}% | {100*(d<df_).mean() if sfac>0 else 0:5.0f}% | {diff.mean():+5.1f} ({t:+.1f})")
print('\nTu escenario exacto con la escalera completa: en ventanas de 7 apuestas')
mult=H.mult.values; m,u,d,st=stats(mult); k=len(H)//7; a=u[:k*7].reshape(k,7).sum(1); b=uf[:k*7].reshape(k,7).sum(1)
print(' ventanas',k,'| escalera mejor %.0f%% | escalera peor %.0f%% | pierde con escalera y GANA con plano: %.1f%% | gana con escalera y pierde con plano: %.1f%%'%(100*(a>b).mean(),100*(a<b).mean(),100*((a<0)&(b>0)).mean(),100*((a>0)&(b<0)).mean()))
print(' promedio cuando la escalera es peor: %.2f u menos | cuando es mejor: %.2f u más'%((b-a)[a<b].mean(),(a-b)[a>b].mean()))
hi=H[H.p>=0.58]; lo=H[(H.p<0.54)]
print('\nQué tan seguro es el nivel alto: A+/A (p≥58%%): n=%d acierto %.1f%% ROI %+.1f%% | C/B bajo (p<54%%): n=%d acierto %.1f%% ROI %+.1f%%'%(len(hi),100*hi.y.mean(),100*hi.r.mean(),len(lo),100*lo.y.mean(),100*lo.r.mean()))
se=np.sqrt(hi.r.var()/len(hi)+lo.r.var()/len(lo)); print(' diferencia de ROI %.1f pp, error ±%.1f pp (z=%.1f)'%(100*(hi.r.mean()-lo.r.mean()),100*se,(hi.r.mean()-lo.r.mean())/se))
