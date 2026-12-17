"""¿Los jugadores explican el error de nivel de la casa (final - línea central)? Fiabilidad split-half + prueba causal fuera de muestra."""
import pandas as pd,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,log_loss
d=pd.read_pickle('/home/claude/data/d.pkl'); x=d[(d.side=='under')&(d.k==0)&(d.pl<=0)]
x=x.assign(dist=(x.imp-.5).abs()).sort_values(['gid','dist']).drop_duplicates('gid'); x=x[x.dist<0.05].sort_values('t').copy()
x['r']=x.final-x.line; x['yy']=(x.r<0).astype(int)
print('partidos',len(x),'jugadores',len(set(x.home)|set(x.away)))
# 1) split-half por jugador: media de r en sus partidos pares vs impares (orden cronológico alternado)
L=pd.concat([x[['home','r','t']].rename(columns={'home':'p'}),x[['away','r','t']].rename(columns={'away':'p'})]).sort_values('t')
L['i']=L.groupby('p').cumcount(); c=L.groupby('p').size(); L=L[L.p.map(c)>=60]
a=L[L.i%2==0].groupby('p').r.mean(); b=L[L.i%2==1].groupby('p').r.mean(); j=pd.concat([a,b],axis=1).dropna(); j.columns=['a','b']
print('jugadores con ≥60 partidos:',len(j),'| correlación split-half de su desvío medio: %.3f'%j.a.corr(j.b),'| sd entre jugadores de su media %.2f (ruido esperado ≈ %.2f)'%(j.a.std(),21.3/np.sqrt(30)))
# 2) causal: media móvil previa del desvío r de cada jugador (encogida) -> predice r del partido siguiente?
def prior(df,col,k=10):
    out=np.zeros(len(df)); st={}; 
    for n,(h,a_,r) in enumerate(zip(df.home,df.away,df.r)):
        s=lambda p:(st[p][0]/(st[p][1]+k),st[p][1]) if p in st else (0.0,0)
        out[n]=s(h)[0]+s(a_)[0]
        for p in (h,a_):
            t=st.get(p,(0.0,0)); st[p]=(t[0]+r,t[1]+1)
    return out
x['pj']=prior(x,'r'); x['pj2']=prior(x,'r',k=30)
x['li']=np.log(x.imp/(1-x.imp)); x['wk_n']=x.wk.str[-2:].astype(int); x['lg']=x.league.astype('category').cat.codes
print('corr(r, prior jugadores) fuera de muestra (causal): k=10: %.3f  k=30: %.3f'%(x.r.corr(x.pj),x.r.corr(x.pj2)))
for w in (48,49,50):
    tr=x[x.wk_n<w]; te=x[x.wk_n==w]
    base=['li','line']; ext=base+['pj2']
    res=[]
    for F in (base,ext):
        m=LogisticRegression(max_iter=500).fit(tr[F],tr.yy); p=m.predict_proba(te[F])[:,1]; res.append((roc_auc_score(te.yy,p),log_loss(te.yy,p),m.coef_[0][-1]))
    print(f'W{w} n={len(te)}: AUC base {res[0][0]:.4f} +jugadores {res[1][0]:.4f} | logloss {res[0][1]:.4f} -> {res[1][1]:.4f} | coef {res[1][2]:+.3f}')
# 3) cuántos partidos tienen estimación fiable
print('partidos con ambos jugadores ≥20 previos: %.2f'%((x.pj!=0).mean()))

print('\n== ¿Es información NUEVA? controlando liga, hora y línea; y ROI ==')
x['h']=((x.t/3.6e6-5)%24); x['sn']=np.sin(x.h*np.pi/12); x['cs']=np.cos(x.h*np.pi/12)
LG=pd.get_dummies(x.league,prefix='L').astype(float); X2=pd.concat([x[['li','line','sn','cs','pj2']],LG],axis=1)
cols0=[c for c in X2.columns if c!='pj2']
for w in (48,49,50):
    tr=X2[x.wk_n<w]; te=X2[x.wk_n==w]; ytr=x.yy[x.wk_n<w]; yte=x.yy[x.wk_n==w]; pr=x.price[x.wk_n==w]
    o=[]
    for F in (cols0,cols0+['pj2']):
        m=LogisticRegression(max_iter=1000,C=1.0).fit(tr[F],ytr); p=m.predict_proba(te[F])[:,1]; ev=p*pr-1; top=ev>=np.quantile(ev,.7)
        o.append((roc_auc_score(yte,p),log_loss(yte,p),yte[top].mean(),(np.where(yte[top]==1,pr[top]-1,-1)).mean(),m.coef_[0][F.index('pj2')] if 'pj2' in F else 0))
    print(f'W{w}: sin jugadores AUC {o[0][0]:.4f} ll {o[0][1]:.4f} top30%: {100*o[0][2]:.1f}% ROI {100*o[0][3]:+.1f} | con jugadores AUC {o[1][0]:.4f} ll {o[1][1]:.4f} top30%: {100*o[1][2]:.1f}% ROI {100*o[1][3]:+.1f} (coef {o[1][4]:+.3f})')
print('sd de pj2 (puntos):',round(x.pj2.std(),2),'| efecto de ±1 sd sobre prob Under ≈',round(100*0.032*x.pj2.std()*0.25,2),'pp')
# el desvío de jugador ¿es "ritmo" (rápido/lento) o "fuerza"? separar por favorito: |imp ganador| no disponible -> usar acierto contra jugador en sets

print('\n== Significancia (errores agrupados por día) y ajuste fino del estimador ==')
import statsmodels.api as sm
def prior2(df,k,decay):
    out=np.zeros(len(df)); st={}
    for n,(h,a_,r) in enumerate(zip(df.home,df.away,df.r)):
        s=lambda p:(st[p][0]/(st[p][1]+k)) if p in st else 0.0
        out[n]=s(h)+s(a_)
        for p in (h,a_):
            t=st.get(p,(0.0,0.0)); st[p]=(t[0]*decay+r,t[1]*decay+1)
    return out
base=pd.concat([x[['li','line','sn','cs']],LG],axis=1); base=sm.add_constant(base.drop(columns=[LG.columns[0]]))
for k in (10,20,40):
    for dec in (1.0,0.97,0.93):
        pj=prior2(x,k,dec); X=base.assign(pj=pj); m=sm.GLM(x.yy,X,family=sm.families.Binomial()).fit(cov_type='cluster',cov_kwds={'groups':x.day})
        print(f'k={k:2d} memoria={dec}: coef {m.params["pj"]:+.4f} z={m.tvalues["pj"]:+.1f}  logL {m.llf:.1f}')

print('\n== ¿Suma sobre el puntaje de la operación? (apuestas reales W48-W50, errores por día) ==')
x['pj_k40']=prior2(x,40,1.0); PJ=dict(zip(x.gid,x.pj_k40)); Mo=pd.read_pickle('/home/claude/data/op_scored3.pkl'); Mo['pj']=Mo.gid.map(PJ)
print('apuestas con pj: %.2f'%Mo.pj.notna().mean())
lg=lambda p:np.log(p/(1-p))
for col in ('p_azul','p_sel'):
    b=Mo[Mo[col].notna()&Mo.pj.notna()&(Mo.semn>=1)].copy(); b['s']=lg(b[col])-lg(b[col]).mean()
    X=sm.add_constant(b[['s','pj']]); m=sm.GLM(b.y,X,family=sm.families.Binomial()).fit(cov_type='cluster',cov_kwds={'groups':b.dia})
    print(f'{col}: n={len(b)} coef puntaje {m.params["s"]:.2f} (z {m.tvalues["s"]:.1f}) | coef jugadores {m.params["pj"]:+.4f} (z {m.tvalues["pj"]:+.1f})   [pj negativo = más Over de lo esperado → bajar]')
    b['q']=pd.qcut(-b.pj,5,labels=False,duplicates='drop')   # q alto = jugadores "bajos" (Under)
    print(b.groupby('q').agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean'),pj=('pj','mean')).round(3).to_string())
