"""Calibracion de la azul en las apuestas que realmente elige (no en todo el universo): fiabilidad por tramos, pendiente/intercepto, ECE, descomposicion de Brier, recalibracion walk-forward."""
import numpy as np,pandas as pd,statsmodels.api as sm
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import log_loss,brier_score_loss,roc_auc_score
P=pd.read_pickle('/home/claude/data/c1_picks.pkl'); P['lp']=np.log(P.p/(1-P.p)); P['yy']=P.y.astype(float)
def ece(p,y,k=10):
    q=pd.qcut(p,k,duplicates='drop'); g=pd.DataFrame({'p':p,'y':y,'q':q}).groupby('q',observed=True).agg(n=('y','size'),p=('p','mean'),y=('y','mean'))
    return (g.n*abs(g.p-g.y)).sum()/g.n.sum(),g
e,g=ece(P.p.values,P.yy.values); print('== Fiabilidad (10 tramos de igual tamaño, todas las alertas W48-W50) ==')
g['err_est']=1.96*np.sqrt(g.y*(1-g.y)/g.n); print(g.round(3).rename(columns={'p':'dice','y':'acierta','err_est':'±95%'}).to_string())
print(f'ECE (error medio de calibración) = {100*e:.2f} pp | ruido esperado si estuviera perfecta ≈ {100*np.sqrt(2/np.pi)*np.sqrt((g.y*(1-g.y)/g.n)).mean():.2f} pp')
r=sm.GLM(P.yy,sm.add_constant(P[['lp']]),family=sm.families.Binomial()).fit(cov_type='cluster',cov_kwds={'groups':P.day})
print('pendiente (ideal 1):',round(r.params['lp'],3),'±',round(1.96*r.bse['lp'],3),'| intercepto (ideal 0):',round(r.params['const'],3),'±',round(1.96*r.bse['const'],3))
# por semana
for w,x in P.groupby('wk'):
    rr=sm.GLM(x.yy,sm.add_constant(x[['lp']]),family=sm.families.Binomial()).fit(); print(w,len(x),'dice',round(x.p.mean()*100,1),'acierta',round(x.yy.mean()*100,1),'pendiente',round(rr.params['lp'],2))
# subgrupos: sobre/infra confianza
def sub(col,minn=150):
    out=[]
    for k,x in P.groupby(col):
        if len(x)>=minn: out.append((k,len(x),100*x.p.mean(),100*x.yy.mean(),100*(x.yy.mean()-x.p.mean()),196*np.sqrt(x.yy.mean()*(1-x.yy.mean())/len(x))))
    print(pd.DataFrame(out,columns=[col,'n','dice','acierta','diferencia','±95%']).round(1).to_string(index=False))
print('\n== Por etapa (k), lado y liga =='); sub('k'); sub('side'); sub('league')
# Brier: fiabilidad - resolucion + incertidumbre
bs=brier_score_loss(P.yy,P.p); unc=P.yy.mean()*(1-P.yy.mean())
q=pd.qcut(P.p,10,duplicates='drop'); gg=P.groupby(q,observed=True).agg(n=('yy','size'),p=('p','mean'),y=('yy','mean'))
rel=(gg.n*(gg.p-gg.y)**2).sum()/len(P); res=(gg.n*(gg.y-P.yy.mean())**2).sum()/len(P)
print(f'\nBrier {bs:.4f} = fiabilidad {rel:.4f} (menor mejor) − resolución {res:.4f} (mayor mejor) + incertidumbre {unc:.4f}; skill vs. base {100*(1-bs/unc):.2f}% | AUC {roc_auc_score(P.yy,P.p):.3f}')
# recalibracion walk-forward (Platt e isotonica) con semanas previas
ws=sorted(P.wk.unique()); rows=[]
for w in ws[1:]:
    tr=P[P.wk<w]; te=P[P.wk==w]
    m=sm.GLM(tr.yy,sm.add_constant(tr[['lp']]),family=sm.families.Binomial()).fit(); pp=m.predict(sm.add_constant(te[['lp']],has_constant='add'))
    iso=IsotonicRegression(out_of_bounds='clip',y_min=.3,y_max=.8).fit(tr.p,tr.yy); pi=iso.predict(te.p)
    rows.append((w,len(te),log_loss(te.yy,te.p),log_loss(te.yy,pp),log_loss(te.yy,np.clip(pi,.01,.99)),ece(te.p.values,te.yy.values)[0]*100,ece(pp.values,te.yy.values)[0]*100))
print('\nRecalibrar con semanas previas (log loss: original / Platt / isotónica | ECE original / Platt)'); print(pd.DataFrame(rows,columns=['sem','n','LL','LL_platt','LL_iso','ECE','ECE_platt']).round(4).to_string(index=False))
# cuantas alertas hacen falta para verificar un 62 % con margen +-2pp
for m_ in (1,2,3): print(f'margen ±{m_} pp a p=0.6 → alertas necesarias en ese tramo: {int(np.ceil((1.96**2*0.6*0.4)/(m_/100)**2)):,}')
