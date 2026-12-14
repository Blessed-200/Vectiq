import numpy as np,pandas as pd,sqlite3
e=pd.read_pickle('/home/claude/data/lab.pkl'); e=e[e.wk>='2026-W48']
def M(x,all_b):
    s=x.groupby(x.t//(6*3600000)).u.sum().reindex(all_b,fill_value=0)
    x=x.sort_values('t'); c=st=0
    for w in x.w: c=0 if w else c+1; st=max(st,c)
    cum=np.cumsum(x.u.values); dd=(np.maximum.accumulate(np.r_[0,cum])[1:]-cum).max()
    return dict(n=len(x),roi=x.u.mean(),hit=x.w.mean(),pos6h=(s>0).mean(),score=s.mean()/s.std(),maxL=st,dd=dd,u_day=x.u.sum()/x.day.nunique())
print('## H1')
for wk in ['2026-W48','2026-W49','2026-W50']:
    x=e[e.wk==wk].sort_values('t'); ab=np.sort((x.t//(6*3600000)).unique())
    print(wk); print(pd.DataFrame({'todas':M(x,ab),'max2':M(x.groupby('g').head(2),ab),'max1':M(x.groupby('g').head(1),ab)}).T.round(3).to_string())
x=e.copy(); n=x.groupby('g').size(); print('alertas por partido',n.value_counts().sort_index().to_dict())
both=x[x.g.map(n)>=2].groupby('g').w.agg(['mean','size']); print('partidos con 2+: todas pierden',round((both['mean']==0).mean(),3),'todas ganan',round((both['mean']==1).mean(),3))
L='/home/claude/data/ledger/sombra.sqlite'; d=sqlite3.connect(L)
b=pd.read_sql("select * from bets where result in('W','L')",d); b=b[b.ts_ms>=pd.Timestamp('2026-11-27 09:50').value//10**6]
b['wk']=pd.to_datetime(b.ts_ms-36000000,unit='ms').dt.strftime('%G-W%V'); b['u']=np.where(b.result=='W',b.price-1,-1.)
ref=e[e.t>=b.ts_ms.min()]
print('\n## H2 sombra ciega desde 27/11 | referencia ROI',round(ref.u.mean(),3),'acierto',round(ref.w.mean(),3))
t=b.groupby('rule').agg(n=('u','size'),roi=('u','mean'),hit=('result',lambda r:(r=='W').mean()),price=('price','mean'),over=('side',lambda s:(s=='over').mean()))
t=t.join(b.pivot_table(index='rule',columns='wk',values='u',aggfunc='mean')); print(t.round(3).to_string())
c=pd.read_sql("select c.status,c.rule,c.c,b.result,b.price,b.ts_ms from conj c join bets b on b.id=c.bet_id where b.result in('W','L')",d)
c['u']=np.where(c.result=='W',c.price-1,-1.); c['wk']=pd.to_datetime(c.ts_ms-36000000,unit='ms').dt.strftime('%G-W%V')
print('\nCONJUNTA por estado'); print(c.groupby('status').u.agg(['size','mean']).round(3)); s=c[c.status=='sent']; print(s.groupby('wk').u.agg(['size','mean','sum']).round(3))
