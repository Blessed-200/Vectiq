import pickle,numpy as np,pandas as pd,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
G,meta,F=pickle.load(open('/home/claude/data/games.pkl','rb'))
def later(g,t,line,side,dl):
    cur=None
    for v in G[g]:
        if v[1]!='i' or not v[5]: continue
        if v[0]<=t+dl*1000: cur=v
        else: break
    if cur:
        for ln,o,u,blk in cur[5]:
            if ln==line: return np.nan if blk else (u if side=='under' else o)
    return np.nan
h=pd.read_pickle('/home/claude/data/h3_logistico.pkl')
h['p30']=[later(g,t,l,s,30) for g,t,l,s in zip(h.g,h.t,h.line,h.side)]
h['u30']=np.where(h.p30.isna(),np.nan,np.where(h.y==1,h.p30-1,-1.))
R=pd.read_pickle('/home/claude/data/R.pkl').drop_duplicates('game_id').rename(columns={'ts_ms':'t','game_id':'g'})
e=pd.read_pickle('/home/claude/data/lab.pkl'); t0=R.t.min(); e=e[e.t>=t0]; h=h[h.t>=t0]
both=pd.concat([R.assign(src='R'),h.assign(src='M')]).sort_values('t').drop_duplicates('g')
print('modelo desde 27/11: retencion 30s',round(h.p30.notna().mean(),3),'roi instante',round(h.u.mean(),3),'roi30',round(h.u30.mean(),3),'sem50',round(h[h.day>='12-07'].u30.mean(),3))
print('partidos del modelo tambien en R',round(h.g.isin(R.g).mean(),2))
k=h.groupby('k').agg(n=('u','size'),roi=('u','mean')); print(k.round(3).to_dict())
def M(x):
    x=x.sort_values('t'); ab=np.arange(x.t.min()//21600000,x.t.max()//21600000+1); q=x.groupby(x.t//21600000).u.sum().reindex(ab,fill_value=0)
    c=st=0
    for v in x.w: c=0 if v else c+1; st=max(st,c)
    cum=np.cumsum(x.u.values); dd=(np.maximum.accumulate(np.r_[0,cum])[1:]-cum).max()
    a=x.w.values; n=len(a)//10; bl=a[:n*10].reshape(n,10).sum(1)
    return dict(dia=len(x)/x.day.nunique(),acierto=a.mean(),roi=x.u.mean(),u_dia=x.u.sum()/x.day.nunique(),b6=(bl>=6).mean(),racha=st,caida=dd,u_por_caida=x.u.sum()/dd,pos6h=(q>0).mean())
for lab,lo,hi in [('27/11-13/12','00','99'),('7-13 dic','12-07','99')]:
    f=lambda x:x[(x.day>=lo)&(x.day<=hi)]
    print('\n',lab); print(pd.DataFrame({'actual':M(f(e)),'R 1xpartido':M(f(R)),'modelo':M(f(h)),'R+modelo 1xpartido':M(f(both))}).T.round(3).to_string())
fig,ax=plt.subplots(2,1,figsize=(8,9))
for a,(lab,lo) in zip(ax,[('Del 27 nov al 13 dic','00'),('Del 7 al 13 dic (la semana mala)','12-07')]):
    for n,x,c in [('Lo que se envia hoy (3 estrategias)',e,'#b0443a'),('Reglas R en sombra, 1 por partido',R,'#2f7d4f'),('Modelo nuevo, 1 por partido',h,'#2b5c9e')]:
        x=x[x.day>=lo].sort_values('t'); a.plot(pd.to_datetime(x.t-10*3600000,unit='ms'),x.u.cumsum(),label=f'{n}: {len(x)} apuestas',color=c,lw=1.4)
    a.set_title(lab+' · 1 unidad por apuesta, precio al momento de la señal',fontsize=10); a.set_ylabel('unidades acumuladas'); a.grid(alpha=.3); a.legend(fontsize=8); a.tick_params(axis='x',labelsize=8)
plt.tight_layout(); plt.savefig('curvas_vectiq.png',dpi=160)
