"""Valor de informacion incremental con reglas de puntuacion propias (log loss, Brier, AUC) sobre las alertas azul + potencia + ley de sesiones."""
import numpy as np,pandas as pd,statsmodels.api as sm
from scipy.stats import norm
from sklearn.metrics import roc_auc_score,log_loss,brier_score_loss
P=pd.read_pickle('/home/claude/data/pd_P.pkl').sort_values('t'); P['lp']=np.log(P.p/(1-P.p))
# coeficiente de z ajustado SOLO con semanas previas (walk-forward), aplicado a la semana siguiente
out=[]
for w in sorted(P.wk.unique())[1:]:
    tr=P[P.wk<w]; te=P[P.wk==w]
    b=sm.GLM(tr.yy,sm.add_constant(tr[['z']]),family=sm.families.Binomial(),offset=tr.lp).fit().params
    q=1/(1+np.exp(-(te.lp+b['const']+b['z']*te.z)))
    out.append((w,len(te),b['z'],log_loss(te.yy,te.p),log_loss(te.yy,q),brier_score_loss(te.yy,te.p),brier_score_loss(te.yy,q),roc_auc_score(te.yy,te.p),roc_auc_score(te.yy,q)))
R=pd.DataFrame(out,columns=['sem','n','coef_z','LL_p','LL_p+z','Br_p','Br_p+z','AUC_p','AUC_p+z']); print(R.round(4).to_string(index=False))
print('dLogLoss medio (negativo=mejora):',(R['LL_p+z']-R.LL_p).mean().round(5),'| dBrier',(R['Br_p+z']-R.Br_p).mean().round(5))
# potencia: SE del coeficiente con n alertas (cluster por dia) ~0.44 con n=2423
se0,n0=0.44,len(P)
for efecto in (0.58,1.0):
    n=n0*(se0/(efecto/2.8))**2; print(f'alertas necesarias para detectar coef {efecto} con 80% potencia: {n:,.0f} (~{n/135:.0f} dias de azul)')
# ley de sesion: P(sesion>0)=Phi(ROI*sqrt(n)/sigma)
u=pd.read_pickle('/home/claude/data/c1_picks.pkl').u; sig=u.std(); roi=u.mean(); print('sigma por apuesta',round(sig,3),'ROI',round(roi,3))
print('apuestas/hora | P(sesion de 60 min > 0) por ROI')
for nph in (3,6,10,20,40):
    print(nph,[f'{100*norm.cdf(r*np.sqrt(nph)/sig):.0f}%' for r in (.10,.19,.25,.35)])
print('apuestas necesarias en la sesion para P(+)=80%/90% (ROI 0.19):',[int(np.ceil((norm.ppf(q)*sig/roi)**2)) for q in (.8,.9)])
