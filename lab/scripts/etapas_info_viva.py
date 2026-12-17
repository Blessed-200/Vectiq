"""¿Cuánta información extra (más allá del precio de la casa) hay en el marcador de los sets ya jugados, por etapa? Walk-forward por semana."""
import pandas as pd,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier as HGB
from sklearn.metrics import roc_auc_score,log_loss
d=pd.read_pickle('/home/claude/data/d.pkl'); d=d[(d.side=='under')&(d.pl<=0)].sort_values('t').drop_duplicates(['gid','k','line']).copy()
def parse(s): return [tuple(map(int,x.split('-'))) for x in s.split(';')] if s else []
S=[parse(s) for s in d.sets]
d['tot']=[sum(a+b for a,b in x) for x in S]; d['n']=[len(x) for x in S]
d['marg_last']=[abs(x[-1][0]-x[-1][1]) if x else 0 for x in S]; d['pts_last']=[sum(x[-1]) if x else 0 for x in S]
d['marg_tot']=[sum(abs(a-b) for a,b in x) for x in S]; d['marg_prom']=d.marg_tot/d.n.clip(lower=1)
d['ritmo']=np.where(d.n>0,d.tot/d.n.clip(lower=1),0)           # puntos por set jugados
d['pasos']=d.line-d.tot                                           # puntos que quedan por debajo de la línea
d['pasos_set']=np.where(d.n<4,d.pasos/(7-d.n).clip(lower=1),0)
d['li']=np.log(d.imp/(1-d.imp)); d['wk_n']=d.wk.str[-2:].astype(int)
F0=['li','line']; F1=F0+['tot','marg_last','pts_last','marg_tot','marg_prom','ritmo','pasos','pasos_set']
print('Rendimiento FUERA de muestra por etapa (entrena semanas<w, prueba w=W48..W50). ΔlogLoss<0 = mejora vs precio solo')
for k in (0,1,2,3):
    x=d[d.k==k]; out=[]
    for name,F in (('solo precio',F0),('+ marcador de sets',F1)):
        P=[];Y=[];PR=[];I=[]
        for w in (48,49,50):
            tr=x[x.wk_n<w]; te=x[x.wk_n==w]
            if len(tr)<3000 or len(te)<500: continue
            m=HGB(max_iter=150,learning_rate=0.05,max_leaf_nodes=8,min_samples_leaf=400,l2_regularization=5,random_state=0).fit(tr[F],tr.y)
            p=m.predict_proba(te[F])[:,1]; P+=list(p); Y+=list(te.y); PR+=list(te.price); I+=list(te.imp)
        P=np.array(P);Y=np.array(Y);PR=np.array(PR);I=np.array(I)
        ev=P*PR-1; top=ev>=np.quantile(ev,.8); roi=np.where(Y[top]==1,PR[top]-1,-1).mean()
        out.append(f'{name:20s} n={len(Y):6d} AUC {roc_auc_score(Y,P):.3f} logloss {log_loss(Y,P):.4f} (precio puro {log_loss(Y,I):.4f}) | mejor 20% por EV: acierto {100*Y[top].mean():.1f}% ROI {100*roi:+.1f}%')
    print(f'k={k}:'); [print('  ',o) for o in out]
