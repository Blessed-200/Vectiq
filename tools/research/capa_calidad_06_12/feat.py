import pandas as pd, numpy as np, bisect, re, datetime as dt
D='../lab_out2/'
T=pd.read_csv(D+'vectiq_boletos_COMPLETO.csv'); P=pd.read_csv(D+'vectiq_partidos_COMPLETO.csv')
T=T[T.res.isin(['W','L'])].copy(); T['y']=(T.res=='W').astype(int)
E=pd.Timestamp('1970-01-01',tz='UTC'); T['ts']=(pd.to_datetime(T.ts_utc,utc=True)-E).dt.total_seconds()
T['liga_n']=T.liga.str.replace('Russia','Rusia').str.replace('Belarús','Belarus').str.replace('Poland','Polonia').str.replace('Spain','España').str.replace('Argentina','Argentina')
T['pais']=T.liga_n.str.replace('Masters. ','',regex=False).str.replace(r'\. (Mujeres|Women)','',regex=True).str.strip()
T['fem']=T.liga.str.contains('Mujeres|Women').astype(int)
# fuerza de jugadores conocida antes del boleto: residuo (final-centro_k0) de sus partidos ya terminados (inicio+45min)
P=P.dropna(subset=['total_final','centro_k0']).copy(); P['res0']=P.total_final-P.centro_k0
P['known']=(pd.to_datetime(P.inicio_utc,utc=True)-E).dt.total_seconds()+45*60
hist={}
for r in P.itertuples():
    for p in (r.jugador_a,r.jugador_b): hist.setdefault(p,[]).append((r.known,r.res0))
for p in hist: hist[p].sort()
keys={p:[k for k,_ in v] for p,v in hist.items()}
def pl(p,ts,n=25):
    if p not in hist: return 0.0,0
    i=bisect.bisect_left(keys[p],ts); v=[x for _,x in hist[p][max(0,i-n):i]]
    return (sum(v)/(len(v)+5), len(v))
f=[pl(a,t) for a,t in zip(T.jugador_a,T.ts)]; g=[pl(b,t) for b,t in zip(T.jugador_b,T.ts)]
T['pl_min']=[min(x[0],y[0]) for x,y in zip(f,g)]; T['pl_mean']=[(x[0]+y[0])/2 for x,y in zip(f,g)]; T['pl_n']=[min(x[1],y[1]) for x,y in zip(f,g)]
def sets(s):
    v=[tuple(map(int,x.split('-'))) for x in s.split(';')] if isinstance(s,str) and s else []
    pts=sum(a+b for a,b in v); last=v[-1] if v else (0,0)
    return pts,abs(last[0]-last[1]),sum(last),max([abs(a-b) for a,b in v],default=0)
S=[sets(s) for s in T.sets_previos]; T['pts']=[s[0] for s in S]; T['m_last']=[s[1] for s in S]; T['p_last']=[s[2] for s in S]; T['m_max']=[s[3] for s in S]
T['ns']=T.n_sets_previos.fillna(0).astype(int)
T['centro_now']=np.where(T.ns==0,T.centro_k0,np.where(T.ns==1,T.centro_k1,T.centro_k2))
sg=np.where(T.lado=='under',1,-1); T['x_centro']=(T.linea-T.centro_now)*sg
T['mov1']=np.where(T.ns>=1,T.centro_k1-T.centro_k0,0.0); T['mov2']=np.where(T.ns>=2,T.centro_k2-T.centro_k1,0.0)
T['rem']=T.linea-T.pts; T['rem_ps']=np.where(T.ns>0,T.rem/np.maximum(1,(7-T.ns)),np.nan)
T['pace']=np.where(T.ns>0,T.pts/np.maximum(1,T.ns),np.nan)
h=T.hora_cuba.str.split(':',expand=True).astype(int); T['hora']=h[0]+h[1]/60
T['under']=(T.lado=='under').astype(int)
# concurrencia previa (otras estrategias con boleto anterior mismo partido y lado)
T=T.sort_values('ts').reset_index(drop=True)
seen={}; conc=[]
for r in T.itertuples():
    k=(r.game_id,r.lado); s=seen.setdefault(k,set()); conc.append(len(s-{r.estrategia})); s.add(r.estrategia)
T['conc_prev']=conc
T['dia']=pd.to_datetime(T.dia_cuba)
T.to_pickle('T.pkl'); print(len(T),T.dia_cuba.min(),T.dia_cuba.max()); print(T.pais.value_counts().head(8).to_dict()); print(T[['pl_min','x_centro','mov1','conc_prev','rem']].describe().round(2).T)
