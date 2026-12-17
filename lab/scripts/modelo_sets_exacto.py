"""Modelo exacto de nº de sets (punto a punto con prórrogas, Bo7 por programación dinámica): ¿contradicen el mercado de ganador y el de totales?
z = logit(P_under del modelo exacto dado SOLO el ganador de la casa) - logit(P_under de la casa). ¿Predice más allá del precio? (prepartido, línea central)"""
import sys,pickle,bisect,numpy as np,pandas as pd
sys.path.insert(0,'src')
from vectiq.signals import selecta as SL
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,log_loss
D='/home/claude/data/'
S=pickle.load(open(D+'micro.pkl','rb')); d=pd.read_pickle(D+'d.pkl')
M=SL.Model.load().points
x=d[(d.side=='under')&(d.k==0)].copy(); x=x.assign(dist=(x.imp-.5).abs()).sort_values(['gid','dist']).drop_duplicates('gid'); x=x[x.dist<0.06]
rows=[]
for r in x.itertuples():
    if r.gid not in S: continue
    st=S[r.gid]; ts=[a[0] for a in st]; i=max(bisect.bisect_right(ts,r.t)-1,0); pw=st[i][1]
    if pw is None: continue
    pu=M.p_under(pw,0.0,[],r.line)
    rows.append((r.gid,r.t,r.wk,r.line,r.imp,r.y,pw,pu,r.price,r.league,r.final))
X=pd.DataFrame(rows,columns=['gid','t','wk','line','imp','y','pw','pu','price','league','final']); lg=lambda p:np.log(p/(1-p))
X['li']=lg(X.imp); X['zpp']=lg(X.pu.clip(.01,.99))-X.li; X['fav']=(X.pw-.5).abs(); X['wk_n']=X.wk.str[-2:].astype(int)
print('partidos',len(X),'| media P_under casa %.3f modelo exacto(dado ganador) %.3f realizado %.3f'%(X.imp.mean(),X.pu.mean(),X.y.mean()))
print('corr(z, y) %.3f | sd de z %.3f'%(X.zpp.corr(X.y),X.zpp.std()))
X['bin']=pd.qcut(X.zpp,5,duplicates='drop')
print(X.groupby('bin',observed=True).agg(n=('y','size'),imp=('imp','mean'),pu_modelo=('pu','mean'),real=('y','mean'),roi=('price',lambda s:0)).drop(columns='roi').round(3).to_string())
X['u']=np.where(X.y==1,X.price-1,-1.0); print('ROI por quintil de z:',X.groupby('bin',observed=True).u.mean().round(3).tolist())
print('\nfavoritismo (|pw-.5|) vs partido corto: acierto Under por tramo')
X['fb']=pd.qcut(X.fav,5,duplicates='drop'); print(X.groupby('fb',observed=True).agg(n=('y','size'),imp=('imp','mean'),pu_modelo=('pu','mean'),real=('y','mean')).round(3).to_string())
print('\nWalk-forward semanal: ¿z agrega sobre precio (+línea, liga)?')
LG=pd.get_dummies(X.league,prefix='L').astype(float)
for nm,F in (('precio',['li','line']),('precio+z',['li','line','zpp'])):
    Z=pd.concat([X[F],LG],axis=1); P=[];Y=[]
    for w in (47,48,49,50):
        tr=X.wk_n<w; te=X.wk_n==w
        if tr.sum()<2000 or te.sum()<500: continue
        m=LogisticRegression(max_iter=2000).fit(Z[tr],X.y[tr]); P+=list(m.predict_proba(Z[te])[:,1]); Y+=list(X.y[te])
    print(f'  {nm:10s} n={len(Y)} AUC {roc_auc_score(Y,P):.4f} logloss {log_loss(Y,P):.5f}')
