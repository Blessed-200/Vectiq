"""Barrido de corte de puntaje (sin nombres de estrategia): apuesta toda alerta con puntaje >= corte (corte fijado con semanas previas). W49-W50."""
import numpy as np,pandas as pd
M=pd.read_pickle('/home/claude/data/op_scored3.pkl'); M=M[M.p_azul.notna()&M.p_sel.notna()]; ev=M[M.semn>=1]  # mismo conjunto de apuestas para ambos puntajes
def rep(nm,x):
    x=x.sort_values('t'); s=x.groupby('dia').u.sum(); eq=x.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    tt=x.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    print(f'{nm:34s} {len(x)/len(s):4.0f}/d {100*x.y.mean():4.1f}% ROI {100*x.u.mean():+5.1f} u/d {s.mean():+5.1f} Sh {s.mean()/s.std():4.2f} caída {dd.max()/s.mean():.2f}d laguna {mx:4.1f}h peor {s.min():+.0f}')
for col in ('p_azul','p_sel'):
    print('\n',col,'(solo apuestas con puntaje; corte = cuantil de las semanas previas a cada semana)')
    for qn in (0,.1,.2,.3,.4,.5,.6,.7):
        keep=[]
        for w in (1,2):
            prev=M[(M.semn<w)&M[col].notna()][col]; thr=prev.quantile(qn) if qn>0 else -1; x=ev[(ev.semn==w)&ev[col].notna()]; keep.append(x[x[col]>=thr])
        rep(f' corte cuantil {int(qn*100):2d}',pd.concat(keep))
