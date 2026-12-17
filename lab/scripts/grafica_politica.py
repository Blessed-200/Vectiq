"""Grafica apuesta a apuesta: operacion real vs politica filtrada (tronco + sobrante con p_azul >= cuantil 70, umbral de semanas previas) + tabla comparativa y por dia. Ventana W49-W50."""
import numpy as np,pandas as pd,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as md
M=pd.read_pickle('/home/claude/data/op_scored.pkl'); B=pd.read_pickle('/home/claude/data/c1_picks.pkl'); A=pd.read_pickle('/home/claude/data/azulp_wf.pkl')
ev=M[M.semn>=1].copy(); keep=[]
for w in (1,2):
    thr=M[(M.semn<w)&M.sob&M.p_azul.notna()].p_azul.quantile(.7); x=ev[ev.semn==w]; keep.append(x[(~x.sob)|(x.p_azul>=thr)|x.p_azul.isna()])
F=pd.concat(keep).sort_values('t'); O=ev.sort_values('t'); T=ev[~ev.sob].sort_values('t')
t0=O.t.min(); Bw=B[B.t>=t0].sort_values('t'); Aw=A[A.t>=t0].sort_values('t')
for d in (Bw,Aw): d['dia']=((d.t/1000-11*3600)//86400).astype(int)
def met(nm,x):
    s=x.groupby('dia').u.sum(); eq=x.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq; tt=x.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    print(f'{nm:30s} {len(x)/len(s):4.0f}/día | acierto {100*x.y.mean():4.1f}% | ROI {100*x.u.mean():+5.1f}% | u/día {s.mean():+5.1f} | Sharpe {s.mean()/s.std():4.2f} | caída {dd.max():4.1f}u ({dd.max()/s.mean():.2f} días) | laguna máx {mx:4.1f} h | peor día {s.min():+.0f}u')
print('MISMA VENTANA (14 días, 29/11–12/12)'); met('operación completa',O); met('solo tronco',T); met('política filtrada',F); met('azul (alertas del bot)',Bw); met('AZUL-P',Aw)
cu=lambda ms:pd.to_datetime(ms,unit='ms')-pd.Timedelta(hours=5)
dias=sorted(O.dia.unique()); print('\nPOR DÍA DE APUESTAS (unidades) — fecha Cuba (día 6am→6am)')
fe=lambda d:(pd.Timestamp('1970-01-01')+pd.Timedelta(days=int(d))).strftime('%d/%m')
tab=pd.DataFrame({'operación':O.groupby('dia').u.sum(),'filtrada':F.groupby('dia').u.sum(),'azul':Bw.groupby('dia').u.sum()}); tab.index=[fe(d) for d in tab.index]; print(tab.round(1).T.to_string())
# ---------- figura ----------
RED,PUR,BLU='#d62728','#6a3d9a','#1f77b4'
fig,ax=plt.subplots(3,1,figsize=(10,15),gridspec_kw={'height_ratios':[1.1,0.8,1.3]})
for nm,x,c,lw in (('Operación real (ST0+ST3+ST5)',O,RED,1.4),('Política filtrada (tronco + mejor sobrante)',F,PUR,1.4),('Azul (alertas del bot)',Bw,BLU,1.0)):
    ax[0].plot(cu(x.t),x.u.cumsum(),color=c,lw=lw,label=nm)
ax[0].set_title('Unidades acumuladas, 1 u por apuesta (29/11 → 13/12, hora Cuba)',loc='left',fontsize=12); ax[0].legend(loc='upper left',frameon=False); ax[0].grid(alpha=.25); ax[0].set_ylabel('unidades')
ini=(pd.Timestamp('2026-12-07 06:00'),pd.Timestamp('2026-12-09 06:00')); ax[0].axvspan(*ini,color='#999',alpha=.18); ax[0].text(ini[0],ax[0].get_ylim()[1]*0.62,' 7–8/12',fontsize=9,color='#444')
for nm,x,c in (('Operación',O,RED),('Filtrada',F,PUR)):
    eq=x.u.cumsum().values; dd=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]-eq; ax[1].fill_between(cu(x.t),-dd,0,color=c,alpha=.35 if c==PUR else .25,step='post',label=nm); ax[1].plot(cu(x.t),-dd,color=c,lw=.7)
ax[1].set_title('Distancia al máximo anterior (las "lagunas"): cuanto más abajo y más ancho, peor',loc='left',fontsize=12); ax[1].grid(alpha=.25); ax[1].legend(loc='lower left',frameon=False); ax[1].set_ylabel('unidades bajo el máximo')
for a in ax[:2]: a.xaxis.set_major_formatter(md.DateFormatter('%d/%m')); a.xaxis.set_major_locator(md.DayLocator(interval=1))
# zoom bet a bet
a,b=ini; z=lambda x:x[(cu(x.t)>=a)&(cu(x.t)<b)]
Oz,Fz=z(O),z(F)
for nm,x,c in (('Operación',Oz,RED),('Filtrada',Fz,PUR)):
    ax[2].step(cu(x.t),x.u.cumsum(),where='post',color=c,lw=1.0,label=f'{nm}: {len(x)} apuestas, {x.u.sum():+.0f} u')
    g=x[x.y==1]; l=x[x.y==0]; yy=x.u.cumsum()
    ax[2].scatter(cu(g.t),yy[g.index],s=5,color='#2ca02c',zorder=3,alpha=.8) if c==PUR else None
    ax[2].scatter(cu(l.t),yy[l.index],s=5,color='#000',zorder=3,alpha=.6) if c==PUR else None
ax[2].set_title('Zoom 7–8/12 apuesta por apuesta (puntos verdes = gana, negros = pierde, sobre la curva filtrada)',loc='left',fontsize=11); ax[2].legend(loc='upper left',frameon=False); ax[2].grid(alpha=.25); ax[2].xaxis.set_major_formatter(md.DateFormatter('%d/%m %Hh')); ax[2].set_ylabel('unidades desde las 6am del 7/12')
plt.tight_layout(); out='/tmp/claude-0/-home-claude/123f203c-a021-535b-b1f0-bfed02e5abcd/scratchpad/curva_operacion_vs_filtrada.png'; plt.savefig(out,dpi=130); print('\nfigura:',out)
print('\nZOOM 7–8/12: operación',len(Oz),'apuestas',round(Oz.u.sum(),1),'u, acierto',round(100*Oz.y.mean(),1),'% | filtrada',len(Fz),'apuestas',round(Fz.u.sum(),1),'u, acierto',round(100*Fz.y.mean(),1),'%')
# racha perdedora maxima en el zoom
def rach(x):
    m=c=0
    for v in x.y.values: c=c+1 if v==0 else 0; m=max(m,c)
    return m
print('racha perdedora máxima en ventana completa: operación',rach(O),'| filtrada',rach(F),'| en el zoom: ',rach(Oz),rach(Fz))
