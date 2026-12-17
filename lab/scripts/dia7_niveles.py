"""(A) 7/12 por bloques de 2h Cuba: mercado (partidos bajo el centro) vs operacion vs filtrada; (B) pico y hueco medidos contra la tendencia (en sigmas);
(C) niveles del puntaje dentro de la politica filtrada; (D) el puntaje azul en el 7/12; (E) apuestas sin puntaje."""
import numpy as np,pandas as pd
M=pd.read_pickle('/home/claude/data/op_scored.pkl'); D=pd.read_pickle('/home/claude/data/pd_D.pkl')
D=D[D.centre.notna()].copy(); D['bajo']=(D.fin<D.centre).astype(int)
ev=M[M.semn>=1].copy(); keep=[]
for w in (1,2):
    thr=M[(M.semn<w)&M.sob&M.p_azul.notna()].p_azul.quantile(.7); x=ev[ev.semn==w]; keep.append(x[(~x.sob)|(x.p_azul>=thr)|x.p_azul.isna()])
F=pd.concat(keep).sort_values('t'); O=ev.sort_values('t')
cu=lambda ms:pd.to_datetime(ms,unit='ms')-pd.Timedelta(hours=5)
d7=lambda x:x[(cu(x.t)>=pd.Timestamp('2026-12-07 06:00'))&(cu(x.t)<pd.Timestamp('2026-12-08 06:00'))].copy()
O7,F7,D7=d7(O),d7(F),D[(cu(D.start)>=pd.Timestamp('2026-12-07 06:00'))&(cu(D.start)<pd.Timestamp('2026-12-08 06:00'))].copy()
for x in (O7,F7): x['blk']=cu(x.t).dt.hour//2*2
D7['blk']=cu(D7.start).dt.hour//2*2
print('== (A) 7/12 (día 6am→6am Cuba), bloques de 2 h: partidos, % bajo el centro (mercado), unidades operación / filtrada ==')
tab=pd.DataFrame({'partidos':D7.groupby('blk').size(),'%bajo':100*D7.groupby('blk').bajo.mean(),'op_u':O7.groupby('blk').u.sum(),'op_acierto':100*O7.groupby('blk').y.mean(),'fil_u':F7.groupby('blk').u.sum()})
tab=tab.reindex([6,8,10,12,14,16,18,20,22,0,2,4]); print(tab.round(1).T.to_string())
print('\n== (B) Pico y hueco vs tendencia (operación, ventana 29/11–12/12): equity − (u medio × nº de apuestas), en sigmas de caminata aleatoria ==')
mu=O.u.mean(); sd=O.u.std(); eq=O.u.cumsum().values; n=np.arange(1,len(O)+1); res=(eq-mu*n)/(sd*np.sqrt(n))
t=cu(O.t).values; i7=np.where(t>=np.datetime64('2026-12-07T10:18'))[0][0]
print(f'al arrancar la laguna (07/12 10:18): desviación respecto a la tendencia {eq[i7]-mu*n[i7]:+.0f}u ({res[i7]:+.1f}σ); mínimo posterior {(eq-mu*n)[i7:i7+14000].min():+.0f}u; máximo de desviación en toda la ventana {(eq-mu*n).max():+.0f}u')
print('rango habitual de la desviación (percentiles 5–95):',np.percentile(eq-mu*n,[5,95]).round(0))
print('\n== (C) Niveles del puntaje azul DENTRO de la política filtrada (apuestas con puntaje) ==')
Fs=F[F.p_azul.notna()].copy(); Fs['nivel']=pd.cut(Fs.p_azul,[0,.50,.54,.58,.60,1],labels=['<0,50','0,50–0,54','0,54–0,58 (B)','0,58–0,60 (A)','≥0,60 (A+)'])
g=Fs.groupby('nivel',observed=True).agg(apuestas=('y','size'),acierto=('y','mean'),roi=('u','mean'),cuota=('price','mean')); g['por_día']=g.apuestas/14; print(g.round(3).to_string())
print('\n== (D) 7/12: acierto/ROI de la operación por nivel del puntaje azul ==')
O7s=O7[O7.p_azul.notna()].copy(); O7s['nivel']=pd.cut(O7s.p_azul,[0,.50,.54,.58,1],labels=['<0,50','0,50–0,54','0,54–0,58','≥0,58'])
print(O7s.groupby('nivel',observed=True).agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).round(3).to_string())
print('\n== (E) apuestas SIN puntaje azul (no hubo fila equivalente: otra línea/instante) ==')
print(M.groupby('st').apply(lambda x:pd.Series({'apuestas':len(x),'sin_puntaje_%':100*x.p_azul.isna().mean()})).round(1).to_string())
