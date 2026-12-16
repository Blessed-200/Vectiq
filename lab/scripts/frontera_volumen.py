"""Frontera volumen-calidad: para cada volumen objetivo (umbral fijado con la semana previa), ROI, acierto y estabilidad de sesion (60 min, 3 h), caida maxima relativa."""
import sys,numpy as np,pandas as pd
sys.path.insert(0,'lab/scripts'); sys.path.insert(0,'src')
import azul_politica as ap
def sess(d,L):
    t=d.t.values/6e4; u=d.u.values; r=[]
    for s in np.arange(t.min(),t.max()-L,10):
        m=(t>=s)&(t<s+L)
        if m.any(): r.append(u[m].sum())
    r=np.array(r); return (r>0).mean(),np.percentile(r,10)
def mdd(d):
    eq=d.sort_values('t').u.cumsum().values; return (np.maximum.accumulate(eq)-eq).max()
print('politica        vol/día  acierto   ROI   u/día | P(+)60min P(+)3h p10(3h) | caída máx (en días de ganancia)')
for pol,name in ((('p',0.0),'p-primero EV>0'),(('p',0.139),'p-primero EV>=.139'),(('ev',None),'EV (azul)')):
    for v in (60,100,135,200,300,450):
        res=[]
        for prev,wk in (('2026-W47','2026-W48'),('2026-W48','2026-W49'),('2026-W49','2026-W50')):
            score,extra=pol; th=ap.thr_for(ap.S[prev],score,v,extra); p=ap.first_cross(ap.S[wk],score,th,extra); res.append(p)
        a=pd.concat(res); a['u']=np.where(a.y==1,a.price-1,-1.0); nd=a.day.nunique()
        s1,_=sess(a,60); s3,p10=sess(a,180); ud=a.u.sum()/nd
        print(f'{name:19s}{len(a)/nd:6.0f}  {100*a.y.mean():6.1f}% {100*a.u.mean():+6.1f}% {ud:+6.1f} | {100*s1:5.0f}%   {100*s3:5.0f}%  {p10:+6.1f}u | {mdd(a):5.1f}u ({mdd(a)/ud:.2f})')
