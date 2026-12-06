import pandas as pd, numpy as np, json, warnings; warnings.filterwarnings('ignore')
pd.set_option('display.width',220)
T=pd.read_pickle('T.pkl'); T['u']=np.where(T.y==1,T.cuota-1,-1.0)
S=T[(T.tipo=='real')&(T.dia_cuba<='2026-11-29')].copy(); S['tsm']=(S.ts*1000).astype('int64')
sc=pd.read_parquet('../zipx/results/score_changes.parquet'); sc=sc[sc.gid.isin(S.game_id.unique())].sort_values(['gid','ts'])
sc['n']=sc.sets.map(lambda s: len(json.loads(s))); sc['ip']=sc.sets.map(lambda s: sum(json.loads(s)[-1]))
print('tickets ST',len(S),'con tape',S.game_id.isin(sc.gid).mean().round(3))
G={g:x for g,x in sc.groupby('gid')}
lag=[];ipp=[];since=[];pts30=[]
for r in S.itertuples():
    x=G.get(r.game_id)
    if x is None: lag.append(np.nan);ipp.append(np.nan);since.append(np.nan);pts30.append(np.nan);continue
    a=x[x.ts<=r.tsm]
    if len(a)==0: lag.append(np.nan);ipp.append(np.nan);since.append(np.nan);pts30.append(np.nan);continue
    last=a.iloc[-1]; n=last.n; t0=a[a.n==n].ts.iloc[0]   # cuando empezó el set en curso (= terminó el anterior)
    lag.append((r.tsm-t0)/1000); ipp.append(last.ip); since.append((r.tsm-last.ts)/1000)
    b=a[a.ts>=r.tsm-30000]; pts30.append(len(b))
S['lag_set']=lag; S['ip']=ipp; S['desde_ult_punto']=since; S['cambios30']=pts30
S.to_pickle('S_tape.pkl')
def g(x): return pd.Series({'n':len(x),'acierto':round(100*x.y.mean(),1),'ROI':round(100*x.u.mean(),1)})
for e in ('ST3','ST5','ST0'):
    D=S[S.estrategia==e]; print('\n###',e,len(D))
    for f,bins in (('lag_set',[-1,5,15,30,60,90,120,200,1e9]),('ip',[-1,0,1,2,4,7,11,99]),('desde_ult_punto',[-1,3,8,15,30,60,1e9]),('cambios30',[-1,0,1,2,4,8,99])):
        v=D[f]
        if v.notna().sum()<100: continue
        print(f); print(D.groupby(pd.cut(v,bins),observed=True).apply(g).T.to_string())
