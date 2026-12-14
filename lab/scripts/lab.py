import pickle,numpy as np,pandas as pd
G,meta,F=pickle.load(open('/home/claude/data/games.pkl','rb'))
r=pd.read_pickle('/home/claude/data/replay.pkl'); m=pd.read_pickle('/home/claude/data/market.pkl')
c0=m[m.k==0].drop_duplicates('g').set_index('g').centre.to_dict()
# as-of player residual (points vs pre-match centre), half-life 15 d, only matches that ENDED before the alert
ended=sorted((G[g][-1][0],g) for g in G if F[g] and g in c0)
e=r[r.elig&r.final.notna()&(r.final!=r.line)].sort_values('t').reset_index(drop=True)
S={};W={};T={};i=0;pl=[];PR=12.0;H=15*86400000
def get(p,t):
    if p not in S: return 0.0,0.0
    d=0.5**((t-T[p])/H); return S[p]*d,W[p]*d
for row in e.itertuples():
    while i<len(ended) and ended[i][0]<row.t-60000:
        t,g=ended[i]; i+=1
        if g not in meta: continue
        res=F[g]-c0[g]
        for p in (meta[g][2],meta[g][3]):
            s,w=get(p,t); S[p]=s+res; W[p]=w+1; T[p]=t
    v=0
    for p in (row.home,row.away):
        s,w=get(p,row.t); v+=s/(w+PR)
    pl.append(v)
e['pl']=pl
e['ts']=pd.to_datetime(e.t-10*3600000,unit='ms'); e['day']=e.ts.dt.strftime('%m-%d'); e['wk']=e.ts.dt.strftime('%G-W%V')
e['w']=(e.final<e.line).astype(int); e['u']=np.where(e.w==1,e.price-1,-1.0)
end={g:G[g][-1][0] for g in G}; e['tend']=e.g.map(end)
e=e[e.wk>='2026-W44'].reset_index(drop=True)
# threshold from the previous 7 days only
def thr(q):
    out=np.full(len(e),np.nan); days=sorted(e.day.unique())
    for k,d in enumerate(days):
        past=e[e.day.isin(days[max(0,k-7):k])].pl
        if len(past)>200: out[e.day==d]=past.quantile(q)
    return out
for q in (0.4,0.6,0.8): e[f'th{int(q*10)}']=thr(q)
e.to_pickle('/home/claude/data/lab.pkl')
def metrics(x):
    if len(x)<50: return {}
    x=x.sort_values('t'); u=x.u.values; w=x.w.values; t=x.t.values
    days=x.day.nunique()
    streak=cur=0
    for v in w: cur=0 if v else cur+1; streak=max(streak,cur)
    b=len(w)//10; blocks=w[:b*10].reshape(b,10).sum(1)
    cum=np.cumsum(u); peak=np.maximum.accumulate(np.r_[0,cum])[1:]
    uw=0; tp=t[0]
    for ti,cv,pk in zip(t,cum,peak):
        if cv>=pk: tp=ti
        uw=max(uw,(ti-tp)/3600000)
    win=x.groupby((x.t//(3*3600000))).u.agg(['size','sum']); win=win[win['size']>=5]
    return dict(per_day=len(x)/days,hit=w.mean(),be=(1/x.price).mean(),roi=u.mean(),u_day=u.sum()/days,max_L=streak,b6=(blocks>=6).mean(),b_neg=(blocks<=3).mean(),win3h=(win['sum']>0).mean(),dd=(peak-cum).max(),uw_h=uw)
def one(x): return x.sort_values('t').drop_duplicates('g')
V={'actual (todas)':e,
   'una por partido':one(e),
   'sin España':e[~e.league.str.contains('España')],
   'jugadores 80%':e[e.pl<=e.th8],
   'jugadores 60%':e[e.pl<=e.th6],
   'jugadores 40%':e[e.pl<=e.th4],
   '1xpartido+jug60':one(e[e.pl<=e.th6]),
   'solo ST5':e[e.rule=='st5'],
   'ST5+jug60':e[(e.rule=='st5')&(e.pl<=e.th6)]}
for name,lo,hi in [('BUENOS TIEMPOS 2-29 nov','2026-W45','2026-W48'),('30 nov-6 dic','2026-W49','2026-W49'),('7-13 dic','2026-W50','2026-W50')]:
    print('\n##',name)
    print(pd.DataFrame({k:metrics(v[(v.wk>=lo)&(v.wk<=hi)]) for k,v in V.items()}).T.round(2).to_string())
# does the previous result tell anything? (only results already settled when the alert fires)
x=e.sort_values('t'); done=x.sort_values('tend'); te=done.tend.values; wr=done.w.values
idx=np.searchsorted(te,x.t.values)
last=np.array([wr[i-1] if i>0 else np.nan for i in idx]); l10=np.array([wr[i-10:i].sum() if i>=10 else np.nan for i in idx])
print('\n## memoria de resultados: ROI de la SIGUIENTE alerta')
for n,mask in [('última liquidada perdida',last==0),('última ganada',last==1),('<=3 de las últimas 10',l10<=3),('4-6',(l10>=4)&(l10<=6)),('>=7 de las últimas 10',l10>=7)]:
    s=x[mask]; print(f'{n:28s} n={len(s):6d} acierto {s.w.mean():.3f} roi {s.u.mean():+.3f}')
h=e.groupby(e.t//(6*3600000)).u.mean(); print('correlación ROI bloque 6h con el siguiente:',round(h.autocorr(),3))
print('\n## acierto y ROI por quintil de jugadores (semanas 45-50)')
y=e[e.wk>='2026-W45']; y=y.assign(q=pd.qcut(y.pl,5,labels=False))
print(y.pivot_table(index='q',columns=y.wk.where(y.wk>='2026-W49','45-48'),values=['w','u'],aggfunc='mean').round(3).to_string())
