import pandas as pd, numpy as np
sc=pd.read_pickle('an7/sc.pkl'); st=pd.read_pickle('an5/stage_all.pkl'); f=pd.read_pickle('an7/finals.pkl')
st['final']=st.gid.map(f.final)
sc['dtok']=np.where(sc.ok,sc.dt,0.0); sc['one']=sc.ok.astype(float)
sc['cdt']=sc.groupby('gid').dtok.cumsum(); sc['cn']=sc.groupby('gid').one.cumsum()
# ritmo de la fase de pelotas: media de dt por punto hasta el momento
a=sc[['gid','ts','cdt','cn']].sort_values('ts'); s=st.sort_values('ts')
x=pd.merge_asof(s,a,on='ts',by='gid',direction='backward')
x['pace']=x.cdt/x.cn; x.loc[x.cn<12,'pace']=np.nan
x=x[x.centre.notna()&(x.slope>0)&x.final.notna()].copy(); x['y']=x.final-x.centre
x=x[(x.y.abs()<60)&(x.k>=1)&(x.k<=5)&x.pace.notna()].copy()
x['lg']=x.league.str.replace('Masters. ','',regex=False)
x['absh']=x.hand.abs(); x['fav']=x.fav_win0
print('filas',len(x),'partidos',x.gid.nunique(),'pace descr',x.pace.describe().round(2).to_dict())
print('pace por liga:',x.groupby('lg').pace.mean().round(2).sort_values().to_dict())
print('corr pace~y',x[['pace','y']].corr().iloc[0,1].round(3),' pace~pts_rem',np.corrcoef(x.pace,(x.final-x.pts))[0,1].round(3))
x.to_pickle('an7/x_pace.pkl')
def design(d,cols,lgm=None):
    X=d[cols].astype(float).copy()
    for k in range(1,6): X[f'k{k}']=(d.k==k).astype(float)
    X['c']=1.0; return X
base=['centre','pts','lead','absh','fav','last_mar','mean_abs_mar','nsets','n_deuce','hour']
def fit(Xtr,ytr,lam=1.0):
    A=Xtr.values; mu=A.mean(0); sd=A.std(0); sd[sd==0]=1; A=(A-mu)/sd
    w=np.linalg.solve(A.T@A+lam*np.eye(A.shape[1]),A.T@(ytr-ytr.mean())); return mu,sd,w,ytr.mean()
def pred(m,X): mu,sd,w,b=m; return ((X.values-mu)/sd)@w+b
x=x.dropna(subset=base)
lgmean=x.groupby('lg').pace.mean(); x['pace_c']=x.pace-x.lg.map(lgmean)
days=np.sort(x.dayn.unique()); print('días',days.min(),days.max())
res=[]
# validación adelantada: reentrena cada día con todo lo anterior
for cut in range(days.min()+18,days.max()+1):
    tr=x[x.dayn<cut]; te=x[x.dayn==cut]
    if len(te)<50: continue
    m0=fit(design(tr,base),tr.y.values); m1=fit(design(tr,base+['pace_c']),tr.y.values)
    p0=pred(m0,design(te,base)); p1=pred(m1,design(te,base+['pace_c']))
    res.append((cut,len(te),np.sum((te.y-p0)**2),np.sum((te.y-p1)**2),np.sum((te.y-te.y.mean())**2),np.sum(te.y**2)))
r=pd.DataFrame(res,columns=['d','n','sse0','sse1','sst','ssy'])
print('OOS días',len(r),'filas',r.n.sum())
print('MSE modelo base %.2f | con ritmo %.2f | solo línea (y) %.2f'%(r.sse0.sum()/r.n.sum(),r.sse1.sum()/r.n.sum(),r.ssy.sum()/r.n.sum()))
dm=(r.sse0-r.sse1)/r.n; print('mejora MSE por filas media %.3f'%dm.mean(),' IC95 por días [%.3f, %.3f]'%tuple(np.percentile([dm.sample(len(dm),replace=True).mean() for _ in range(3000)],[2.5,97.5])), ' días mejora:',int((dm>0).sum()),'de',len(dm))
# por etapa (coeficiente del ritmo, ajustado) en todo el periodo
import numpy.linalg as la
for k,g in x.groupby('k'):
    X=design(g,base+['pace_c']); X=X.drop(columns=[c for c in X.columns if c.startswith('k') and X[c].std()==0])
    A=X.values; b=la.lstsq(A,g.y.values,rcond=None)[0]; res_=g.y.values-A@b; s2=res_@res_/(len(g)-A.shape[1]); cov=s2*la.inv(A.T@A)
    j=list(X.columns).index('pace_c'); print('k',k,'n',len(g),'coef ritmo %.2f pts por seg/punto  (t=%.1f)'%(b[j],b[j]/np.sqrt(cov[j,j])))
