import pickle,numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
G,meta,F=pickle.load(open('/home/claude/data/games.pkl','rb'))
m=pd.read_pickle('/home/claude/data/market.pkl'); c0=m[m.k==0].drop_duplicates('g').set_index('g').centre.to_dict()
ended=sorted((G[g][-1][0],g) for g in G if F[g] and g in c0)
snaps=[]
for g,seq in G.items():
    if not F[g] or g not in c0 or 'China' in meta[g][0]: continue
    seen=set()
    for t,kind,live,sets,sw,L in seq:
        if kind!='i' or not L: continue
        comp=[s for s in sets if max(s)>=11 and abs(s[0]-s[1])>=2]; k=len(comp); ip=sum(sets[-1]) if len(sets)>k else 0
        if k in seen or k>3 or ip>4 or (k>0 and not live): continue
        lad=[x for x in L if not x[3] and x[1]>1 and x[2]>1]
        if len(lad)<2: continue
        seen.add(k); snaps.append((t,g,k,comp,lad))
snaps.sort(key=lambda x:x[0])
S={};W={};T={};i=0;H=15*86400000;rows=[]
def rating(p,t):
    if p not in S: return 0.0
    d=0.5**((t-T[p])/H); return S[p]*d/(W[p]*d+12)
def pp(p,t):
    d=0.5**((t-T[p])/H) if p in S else 0
    return (S.get(p,0)*d, W.get(p,0)*d)
for t,g,k,comp,lad in snaps:
    while i<len(ended) and ended[i][0]<t-60000:
        te,x=ended[i]; i+=1; res=F[x]-c0[x]
        for p in (meta[x][2],meta[x][3]):
            s,w=pp(p,te); S[p]=s+res; W[p]=w+1; T[p]=te
    pl=rating(meta[g][2],t)+rating(meta[g][3],t)
    pts=sum(a+b for a,b in comp); sa=sum(a>b for a,b in comp); margin=np.mean([abs(a-b) for a,b in comp]) if comp else 0
    ps=np.mean([a+b for a,b in comp]) if comp else 0; lg=meta[g][0]
    for ln,o,u,_ in lad:
        imp=(1/u)/(1/u+1/o)
        for side,price,pr,y in (('under',u,imp,F[g]<ln),('over',o,1-imp,F[g]>ln)):
            if F[g]==ln or not 1.5<=price<=2.7: continue
            sign=1 if side=='under' else -1
            rows.append((t,g,k,side,ln,price,int(y),pr,np.log(pr/(1-pr)),sign*(ln-c0[g]),sign*(ln-pts),sign*pl,sign*abs(sa-(k-sa)),sign*margin,sign*ps,sign,
                         sign*('Rusia' in lg),sign*('Polonia' in lg),sign*('España' in lg),sign*('Belar' in lg),sign*('Muj' in lg)))
cols=['t','g','k','side','line','price','y','imp','logit','d0','rest','pl','lead','margin','ptsset','sign','ru','po','es','be','muj']
d=pd.DataFrame(rows,columns=cols)
for kk in range(4):
    for c in ['d0','rest','pl','lead','margin','ptsset','sign']: d[f'{c}_{kk}']=d[c]*(d.k==kk)
d['wk']=pd.to_datetime(d.t-10*3600000,unit='ms').dt.strftime('%G-W%V'); d['day']=pd.to_datetime(d.t-10*3600000,unit='ms').dt.strftime('%m-%d')
feat=['logit','ru','po','es','be','muj','k']+[f'{c}_{kk}' for kk in range(4) for c in ['d0','rest','pl','lead','margin','ptsset','sign']]
out={}
for name,mk in [('logistico',lambda:LogisticRegression(C=0.3,max_iter=3000)),('boosting',lambda:HistGradientBoostingClassifier(max_depth=3,learning_rate=0.03,max_iter=250,min_samples_leaf=800,random_state=0))]:
    picks=[]
    for wk in ['2026-W47','2026-W48','2026-W49','2026-W50']:
        tr=d[(d.wk<wk)&(d.wk>='2026-W45')]; te=d[d.wk==wk].copy()
        X=tr[feat].copy(); mu=X.mean(); sd=X.std().replace(0,1)
        mod=mk().fit((X-mu)/sd,tr.y); te['p']=mod.predict_proba((te[feat]-mu)/sd)[:,1]; te['ev']=te.p*te.price-1
        out.setdefault(name,{})[wk]=te
    # threshold for week w = value giving ~150 matches/day in week w-1 (past only)
    for prev,wk in zip(['2026-W47','2026-W48','2026-W49'],['2026-W48','2026-W49','2026-W50']):
        a=out[name][prev]; best=a.groupby('g').ev.max(); thr=best.quantile(max(0,1-150*a.day.nunique()/len(best)))
        te=out[name][wk]; q=te[te.ev>=thr].sort_values(['t','ev'],ascending=[True,False]).drop_duplicates('g')
        picks.append(q.assign(thr=thr))
    p=pd.concat(picks); p['u']=np.where(p.y==1,p.price-1,-1.); p['w']=p.y
    p.to_pickle(f'/home/claude/data/h3_{name}.pkl')
    ab=p.t//21600000; q=p.groupby(ab).u.sum(); c=st=0
    for v in p.sort_values('t').w: c=0 if v else c+1; st=max(st,c)
    print('\n##',name,'ROI',round(p.u.mean(),3),'acierto',round(p.w.mean(),3),'por dia',round(len(p)/p.day.nunique()),'u/dia',round(p.u.sum()/p.day.nunique(),1),'peor racha',st,'score6h',round(q.mean()/q.std(),2))
    print(p.groupby('wk').agg(n=('u','size'),roi=('u','mean'),hit=('w','mean'),price=('price','mean'),over=('side',lambda s:(s=='over').mean())).round(3).to_string())
