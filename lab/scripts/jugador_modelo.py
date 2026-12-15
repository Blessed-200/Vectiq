import pickle,numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression
F,L=pickle.load(open('/home/claude/data/otros.pkl','rb'))
ev=[]
for g,(t,q,lg,*_n) in F.items():
    if 'China' in (lg or '') or 'Super' in (lg or ''): continue
    ev.append((t,1,g))
    if g in L: ev.append((L[g][0]+60000,0,g))
ev.sort()
names={}
# player names come from the match-total cache
info=pickle.load(open('/home/claude/data/info.pkl','rb'))
def lad(q,G,o,u):
    d={}
    for gg,tt,P,C,B in q:
        if gg==G and P is not None and not B and C and C>1: d.setdefault(P,{})[tt]=C
    return sorted((P,v[o],v[u]) for P,v in d.items() if o in v and u in v)
S={}; opened={}; rows=[]
def rat(key,t):
    s=S.get(key)
    if not s: return 0.0
    f=.5**((t-s[2])/(15*86400000)); return s[1]*f/(s[0]*f+8)
def upd(key,val,t):
    s=S.get(key); f=.5**((t-s[2])/(15*86400000)) if s else 0
    S[key]=[(s[0]*f if s else 0)+1,(s[1]*f if s else 0)+val,t]
for t,typ,g in ev:

    pass
    h,a=F[g][3],F[g][4]
    if typ==0:
        if g not in opened: continue
        sets=[((p.get('Value') or {}).get('S1',0),(p.get('Value') or {}).get('S2',0)) for p in L[g][1]]
        ok=sum(max(x,y)>=11 and abs(x-y)>=2 for x,y in sets)==len(sets) and max(sum(x>y for x,y in sets),sum(y>x for x,y in sets))>=4
        lines=opened.pop(g)
        if not ok: continue
        pts={1:sum(x for x,y in sets),2:sum(y for x,y in sets)}
        for r in lines:
            rows[r]['fin']=pts[rows[r]['pl']]
        for side,line in {(rows[r]['pl'],rows[r]['line']) for r in lines}:
            me,op=(h,a) if side==1 else (a,h); res=pts[side]-line
            upd(('anota',me),res,t); upd(('concede',op),res,t)
        continue
    _,q,lg,_h,_a=F[g]; idx=[]
    for pl,(G,o,u) in {1:(15,11,12),2:(62,13,14)}.items():
        c=lad(q,G,o,u)
        if not c: continue
        line,ov,un=c[0]
        me,op=(h,a) if pl==1 else (a,h)
        imp=(1/un)/(1/un+1/ov)
        oth=lad(q,*((62,13,14) if pl==1 else (15,11,12)))
        mt=lad(q,17,9,10)
        main=min(mt,key=lambda x:abs(x[1]-x[2]))[0] if mt else np.nan
        gap=line-(oth[0][0] if oth else line)
        for side,price,pr,sg in (('under',un,imp,1),('over',ov,1-imp,-1)):
            if not 1.5<=price<=2.7: continue
            idx.append(len(rows))
            rows.append(dict(g=g,t=t,pl=pl,line=line,side=side,price=price,fin=None,
              x=[np.log(pr/(1-pr)),sg,sg*rat(('anota',me),t),sg*rat(('concede',op),t),sg*rat(('anota',op),t),sg*rat(('concede',me),t),sg*gap,sg*(line-40),sg*((main-105) if main==main else 0),
                 *[sg*(k in (lg or '')) for k in ('Rusia','Polonia','España','Belar','Muj','Argentina')]]))
    opened[g]=idx
d=pd.DataFrame(rows); d=d[d.fin.notna()&(d.fin!=d.line)].copy()
X=np.array(list(d.x)); y=np.where(d.side=='under',d.fin<d.line,d.fin>d.line).astype(int); d['y']=y
ts=pd.to_datetime(d.t-10*3600000,unit='ms'); d['wk']=ts.dt.strftime('%V').astype(int); d['day']=ts.dt.strftime('%m-%d')
W=sorted(d.wk.unique()); print('semanas',W,'filas',len(d))
sc={}
for wk in [w for w in W if w>=47]:
    tr=(d.wk<wk).values; te=(d.wk==wk).values
    mu=X[tr].mean(0); sd=X[tr].std(0); sd[sd==0]=1
    m=LogisticRegression(C=.3,max_iter=2000).fit((X[tr]-mu)/sd,y[tr])
    q=d[te].copy(); q['ev']=m.predict_proba((X[te]-mu)/sd)[:,1]*q.price-1; sc[wk]=q
def met(p,lab):
    p=p.sort_values('t'); p['u']=np.where(p.y==1,p.price-1,-1); c=s=0
    for v in p.y: c=0 if v else c+1; s=max(s,c)
    cum=np.r_[0,p.u.cumsum()]; n=len(p)//10*10; bl=p.y.values[:n].reshape(-1,10).sum(1)
    print(f"  {lab:14s} n={len(p):5d} al_dia={len(p)/p.day.nunique():4.0f} gana={p.y.mean()*100:4.1f}% rend={p.u.mean()*100:+5.1f}% cuota={p.price.mean():.2f} racha={s} caida={(np.maximum.accumulate(cum)-cum).max():4.1f} bloques6de10={100*(bl>=6).mean():.0f}% under={100*(p.side=='under').mean():.0f}%")
for quota in (60,150):
    out=[]
    for prev,wk in zip(sorted(sc),sorted(sc)[1:]):
        best=sc[prev].groupby('g').ev.max(); thr=best.quantile(max(0,1-quota*sc[prev].day.nunique()/len(best)))
        q=sc[wk]; out.append(q[q.ev>=thr].sort_values(['t','ev'],ascending=[True,False]).drop_duplicates('g'))
    p=pd.concat(out); print(f'\nMODELO total por jugador, cupo {quota}/dia, 1 por partido')
    for wk,z in p.groupby('wk'): met(z,f'semana {wk}')
    met(p,'todo')
    p.to_pickle(f'/home/claude/data/jug_{quota}.pkl')
