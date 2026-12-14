import numpy as np,pandas as pd,sqlite3,pickle
G,meta,F=pickle.load(open('/home/claude/data/games.pkl','rb'))
d=sqlite3.connect('/home/claude/data/ledger/sombra.sqlite')
b=pd.read_sql("select * from bets",d); b=b[b.ts_ms>=pd.Timestamp('2026-11-27 09:50').value//10**6].sort_values('ts_ms')
s=b[b.result.isin(['W','L'])].copy()
s['tf']=s.game_id.map(F.get)
ch=s[s.tf.notna()]; bad=((np.where(ch.side=='under',ch.tf<ch.line,ch.tf>ch.line))!=(ch.result=='W'))&(ch.tf!=ch.line)
print('liquidadas',len(s),'con final en cinta',len(ch),'resultado contradictorio',int(bad.sum()),'| abiertas/otras',b.result.fillna('abierta').value_counts().to_dict())
items={}
def later(g,t,line,side,dl):
    cur=None; found=False
    for v in G.get(g,[]):
        if v[1]!='i' or not v[5]: continue
        if v[0]<=t+dl*1000: cur=v; found=True
        else: break
    if not found: return np.nan
    for ln,o,u,blk in cur[5]:
        if ln==line: return np.nan if blk else (u if side=='under' else o)
    return np.nan
for dl in (15,30,60): s[f'p{dl}']=[later(g,t,l,sd,dl) for g,t,l,sd in zip(s.game_id,s.ts_ms,s.line,s.side)]
s['w']=(s.result=='W').astype(int); s['u']=np.where(s.w==1,s.price-1,-1.)
for dl in (15,30,60): s[f'u{dl}']=np.where(s[f'p{dl}'].isna(),np.nan,np.where(s.w==1,s[f'p{dl}']-1,-1.))
s['day']=pd.to_datetime(s.ts_ms-36000000,unit='ms').dt.strftime('%m-%d'); s['wk']=pd.to_datetime(s.ts_ms-36000000,unit='ms').dt.strftime('%G-W%V')
print('\nretención y ROI con retraso, todas las filas R')
print(' al instante',round(s.u.mean(),3),*[f"| {dl}s: sigue {s[f'p{dl}'].notna().mean():.0%} roi {s[f'u{dl}'].mean():.3f}" for dl in (15,30,60)])
e=pd.read_pickle('/home/claude/data/lab.pkl'); e=e[e.t>=s.ts_ms.min()]
def M(x,t,u,w):
    x=x.sort_values(t); ab=np.arange(x[t].min()//21600000,x[t].max()//21600000+1)
    q=x.groupby(x[t]//21600000)[u].sum().reindex(ab,fill_value=0)
    c=st=0
    for v in x[w]: c=0 if v else c+1; st=max(st,c)
    cum=np.cumsum(x[u].values); dd=(np.maximum.accumulate(np.r_[0,cum])[1:]-cum).max()
    a=x[w].values; k=len(a)//10; bl=a[:k*10].reshape(k,10).sum(1)
    return dict(per_day=len(x)/x.day.nunique(),hit=a.mean(),roi=x[u].mean(),u_day=x[u].sum()/x.day.nunique(),b6=(bl>=6).mean(),maxL=st,dd=dd,pos6h=(q>0).mean(),score=q.mean()/q.std())
p=s.drop_duplicates('game_id')
tab={'actual (3 estrategias)':M(e,'t','u','w'),'10 R, 1 por partido':M(p,'ts_ms','u','w'),
     'idem, línea aún ahí a 30s':M(p[p.p30.notna()],'ts_ms','u30','w'),'idem a 60s':M(p[p.p60.notna()],'ts_ms','u60','w')}
print('\n',pd.DataFrame(tab).T.round(3).to_string())
print('\npor semana  (roi, acierto, n)')
for n,x in [('actual',e),('R 1xpartido',p)]:
    print(n,x.groupby('wk').agg(n=('u','size'),roi=('u','mean'),hit=('w','mean'),u=('u','sum')).round(3).to_dict('index'))
print('R 30s por semana', p.groupby('wk').u30.mean().round(3).to_dict())
rng=np.random.default_rng(0); g=p[p.p30.notna()].groupby('day').u30.agg(['sum','size']).values; i=rng.integers(0,len(g),(4000,len(g))); bs=g[i,0].sum(1)/g[i,1].sum(1); print('IC95 ROI cartera R a 30s',np.percentile(bs,[2.5,97.5]).round(3))
print('\npor día', pd.DataFrame({'actual_u':e.groupby('day').u.sum(),'R_u':p.groupby('day').u.sum(),'R_hit':p.groupby('day').w.mean()}).round(2).to_string())
print('lado',p.side.value_counts().to_dict(),'etapa k',p.k.value_counts().to_dict(),'partidos también en ST:',round(p.game_id.isin(e.g).mean(),2))
s.to_pickle('/home/claude/data/R.pkl')
