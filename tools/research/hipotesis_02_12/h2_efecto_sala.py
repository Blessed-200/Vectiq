import pandas as pd, numpy as np
G=pd.read_pickle('an8/games.pkl'); m=pd.read_parquet('zipx/results/matches.parquet').set_index('gid')
G['league']=G.gid.map(m.league); G=G[G.final.notna()&G.league.notna()].copy(); G['y']=G.final-G.c0; G=G[G.y.abs()<60]
G['lg']=G.league.str.replace('Masters. ','',regex=False); G['t']=G.start; G['day']=((G.t-36e6)//86.4e6).astype(int)
G=G.sort_values('t').reset_index(drop=True)
mu=G.y.mean(); print('partidos',len(G),'sesgo medio',round(mu,2),'sd',round(G.y.std(),2))
# media de los N partidos anteriores YA TERMINADOS (inicio+90 min <= inicio actual) de la misma liga dentro de 3 h
out=[]
for lg,g in G.groupby('lg'):
    g=g.sort_values('t'); t=g.t.values; y=g.y.values; av=t+90*60_000
    for i in range(len(g)):
        j=np.where((av<=t[i])&(t[i]-t<=3*3600e3))[0]
        out.append((g.index[i],len(j),y[j[-10:]].mean() if len(j)>=5 else np.nan, y[j].mean() if len(j)>=5 else np.nan))
O=pd.DataFrame(out,columns=['ix','n','m10','m3h']).set_index('ix'); G=G.join(O)
E=G.dropna(subset=['m10']).copy(); E['yc']=E.y-mu; E['mc']=E.m10-mu
b=np.polyfit(E.mc,E.yc,1)[0]; r=E[['mc','yc']].corr().iloc[0,1]
rng=np.random.default_rng(1); days=E.day.unique(); Gd={k:v for k,v in E.groupby('day')}; bs=[]
for _ in range(1500):
    s=pd.concat([Gd[k] for k in rng.choice(days,len(days))]); bs.append(np.polyfit(s.mc,s.yc,1)[0])
print(f'\nEFECTO SALA: partidos con ≥5 previos terminados en 3 h: {len(E)}; corr {r:+.3f}; pendiente {b:+.3f} pts por pt de media previa  IC95 días [{np.percentile(bs,2.5):+.3f},{np.percentile(bs,97.5):+.3f}]')
print('sd de la media previa (10 partidos): %.2f (ruido puro esperado %.2f)'%(E.m10.std(),G.y.std()/np.sqrt(10)))
E['q']=pd.qcut(E.m10.rank(method='first'),5,labels=False); print('Total real - centro por quintil de la media previa:'); print(E.groupby('q').agg(n=('y','size'),prev=('m10','mean'),y=('y','mean')).round(2).to_string())
# placebo: misma media pero de OTRA liga a la misma hora
P=[]
for ix,r_ in E.iterrows():
    o=G[(G.lg!=r_.lg)&(G.start+90*60_000<=r_.t)&(r_.t-G.t<=3*3600e3)]; P.append(o.y.iloc[-10:].mean() if len(o)>=5 else np.nan)
E['placebo']=P; Q=E.dropna(subset=['placebo']); print('placebo (media de otra liga): corr %+.3f con n=%d'%(Q[['placebo','yc']].assign(pc=Q.placebo-mu).corr().iloc[1,2] if False else np.corrcoef(Q.placebo-mu,Q.yc)[0,1],len(Q)))
