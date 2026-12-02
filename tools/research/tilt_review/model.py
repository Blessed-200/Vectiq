import pandas as pd, numpy as np, bisect, warnings; warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
A=pd.read_pickle('an8/alerts.pkl'); G=pd.read_pickle('an8/games.pkl')
Gf=G[G.final.notna()].copy(); Gf['res']=Gf.final-Gf.c0; Gf['avail']=Gf.start+90*60_000
mu_glob=Gf.res.mean(); print('sesgo medio final-centro',round(mu_glob,2))
hist={}
for r in Gf.sort_values('avail').itertuples():
    for p in (r.home,r.away): hist.setdefault(p,[]).append((r.avail,r.res))
for p in hist: hist[p]=(np.array([x[0] for x in hist[p]]),np.array([x[1] for x in hist[p]]))
HL=7.0; H=10.0; DAYMS=86_400_000
def pfeat(p,ts):
    if p not in hist: return 0.0,0
    t,r=hist[p]; i=np.searchsorted(t,ts,side='right')
    if i==0: return 0.0,0
    w=0.5**((ts-t[:i])/DAYMS/HL); return float((w*(r[:i]-mu_glob)).sum()/(w.sum()+H)), int(((ts-t[:i])<14*DAYMS).sum())
pa=[pfeat(a,ts) for a,ts in zip(A.a,A.ts)]; pb=[pfeat(b,ts) for b,ts in zip(A.b,A.ts)]
A['ra']=[x[0] for x in pa]; A['na']=[x[1] for x in pa]; A['rb']=[x[0] for x in pb]; A['nb']=[x[1] for x in pb]
A['rsum']=A.ra+A.rb; A['rabs']=(A.ra-A.rb).abs(); A['nmin']=np.minimum(A.na,A.nb)
cmap=G.set_index('gid').c0; tmap=G.set_index('gid').t0
A['c0']=A.gid.map(cmap); A['t0']=A.gid.map(tmap); A.loc[A.t0>A.ts,'c0']=np.nan
A['c0f']=A.c0.fillna(108.0)-108; A['hasc0']=A.c0.notna().astype(float)
A['zline']=(A.line-A.pts-108+18*A.k)/10; A['lp']=np.log(1/(A.price-1))
def design(d,players=True):
    X=pd.DataFrame(index=d.index)
    for k in range(4):
        m=(d.k==k).astype(float); X[f'k{k}']=m; X[f'z{k}']=m*d.zline; X[f'lp{k}']=m*d.lp; X[f'sab{k}']=m*d.sab/6
    X['lastm']=d.lastm/10; X['c0']=d.c0f/5; X['hasc0']=d.hasc0
    X['st0']=(d.kind=='st0').astype(float); X['st5']=(d.kind=='st5').astype(float)
    if players: X['rsum']=d.rsum/4; X['rabs']=d.rabs/4; X['nmin']=np.log1p(d.nmin)
    return X.fillna(0)
days=np.sort(A.day.unique()); first=days[0]+14
def wf(players,C=0.3):
    out=pd.Series(np.nan,index=A.index)
    for D in days[days>=first]:
        tr=A[A.day<D]; te=A[A.day==D]
        if len(te)==0: continue
        Xt=design(tr,players); mu=Xt.mean(); sd=Xt.std().replace(0,1)
        m=LogisticRegression(C=C,max_iter=500).fit((Xt-mu)/sd,tr.y)
        out[te.index]=m.predict_proba((design(te,players)-mu)/sd)[:,1]
    return out
A['p_np']=wf(False); A['p_pl']=wf(True)
# base: tasa de acierto previa por estrategia (suavizada)
pri=pd.Series(np.nan,index=A.index)
for D in days[days>=first]:
    tr=A[A.day<D]; g=tr.y.mean(); s=tr.groupby('kind').y.agg(['sum','count'])
    te=A[A.day==D]; pri[te.index]=te.kind.map({k:(s.at[k,'sum']+40*g)/(s.at[k,'count']+40) for k in s.index}).fillna(g)
A['pri']=pri
O=A[A.p_pl.notna()].copy(); O.to_pickle('an8/oos.pkl'); print('OOS alertas',len(O),'días',O.day.nunique(),'ROI plano',round(O.u.mean(),3),'acierto',round(O.y.mean(),3))
br=lambda p,y:np.mean((p-y)**2); ll=lambda p,y:-np.mean(y*np.log(np.clip(p,1e-6,1))+(1-y)*np.log(np.clip(1-p,1e-6,1)))
rng=np.random.default_rng(2)
def ci(col,base):
    G_={k:v for k,v in O.groupby('day')}; ds=list(G_); b=[]
    for _ in range(1500):
        s=pd.concat([G_[k] for k in rng.choice(ds,len(ds))]); b.append(1-br(s[col],s.y)/br(s[base],s.y))
    return np.percentile(b,[2.5,97.5])*100
print(f'\nBrier  prior por estrategia {br(O.pri,O.y):.4f} | modelo sin jugadores {br(O.p_np,O.y):.4f} | modelo con jugadores {br(O.p_pl,O.y):.4f}')
print(f'LogLoss prior {ll(O.pri,O.y):.4f} | sin jug. {ll(O.p_np,O.y):.4f} | con jug. {ll(O.p_pl,O.y):.4f}')
for nm,c,b in [('modelo sin jugadores vs prior','p_np','pri'),('modelo con jugadores vs prior','p_pl','pri'),('jugadores añaden (con vs sin)','p_pl','p_np')]:
    lo,hi=ci(c,b); print(f' BSS {nm}: {(1-br(O[c],O.y)/br(O[b],O.y))*100:+.2f}%  IC95 por días [{lo:+.2f},{hi:+.2f}]')
O['q']=pd.qcut(O.p_pl.rank(method='first'),5,labels=False)
print('\nPor quintil de p del modelo con jugadores (OOS): acierto | ROI | p medio'); print(O.groupby('q').agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean'),p=('p_pl','mean')).round(3).to_string())
for k,g in O.groupby('kind'):
    g=g.assign(q=pd.qcut(g.p_pl.rank(method='first'),3,labels=['bajo','medio','alto'])); print(k,' | '.join(f"{q}: ROI {x.u.mean()*100:+.1f}% ac {x.y.mean()*100:.1f}% (n={len(x)})" for q,x in g.groupby('q',observed=True)))
