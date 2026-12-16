"""PDField paso 1: features dinamicas por jugador/pareja (solo historia previa) y prueba walk-forward del residuo final-centro."""
import pickle,numpy as np,pandas as pd,collections,math
T=pd.read_pickle('/home/claude/data/pd_T.pkl'); meta=pickle.load(open('/home/claude/data/info.pkl','rb'))
T['end']=[meta[g].get('end') or s+1.2e6 for g,s in zip(T.gid,T.start)]
T['r']=T.fin-T.centre
T['pps']=T.fin/T.sets.map(lambda s:len(s))
T['tb']=T.sets.map(lambda s:np.mean([max(a,b)>11 for a,b in s]))
T['blow']=T.sets.map(lambda s:np.mean([min(a,b)<=4 for a,b in s]))
T['margin']=T.sets.map(lambda s:sum(a-b for a,b in s))  # home - away puntos
T['wsets']=T.sets.map(lambda s:sum(a>b for a,b in s)-sum(a<b for a,b in s))
K=8.0
ph=collections.defaultdict(list)   # jugador -> [(end,r,pps,tb,blow,N)]
pair=collections.defaultdict(list)
out=[]
lm=T.groupby('league').fin.mean()
for i,row in enumerate(T.itertuples()):
    t=row.start; f={}
    for side,pl in (('h',row.home),('a',row.away)):
        H=[x for x in ph[pl] if x[0]<t]   # solo terminados antes
        n=len(H); f[side+'_n']=n
        rr=[x[1] for x in H if not np.isnan(x[1])]
        f[side+'_r']=sum(rr)/(len(rr)+K)
        f[side+'_r5']=sum(rr[-5:])/(min(len(rr),5)+3)
        f[side+'_N']=(sum(x[5] for x in H[-10:])+5.2*3)/(min(n,10)+3)-5.2
        f[side+'_tb']=(sum(x[3] for x in H[-15:])+.25*4)/(min(n,15)+4)
        f[side+'_blow']=(sum(x[4] for x in H[-15:])+.3*4)/(min(n,15)+4)
        rec=[x for x in H if t-x[0]<3.6e6*3]
        f[side+'_s3h']=len(rec)
        f[side+'_rest']=min((t-H[-1][0])/6e4,300) if H else 300
    key=tuple(sorted((row.home,row.away)))
    P=[x for x in pair[key] if x[0]<t]
    pr=[x[1] for x in P if not np.isnan(x[1])]
    f['pair_n']=len(pr); f['pair_r']=sum(pr)/(len(pr)+K)
    last=P[-1] if P else None
    f['rem']=1.0 if (last and t-last[0]<5400e3) else 0.0
    f['rem_ws']=(last[2]*(1 if last[3]==row.home else -1)) if f['rem'] else 0.0   # margen sets del anterior desde optica de hoy-home
    f['rem_tot']=(last[1] if f['rem'] and not np.isnan(last[1]) else 0.0)
    f['rem_min']=(t-last[0])/6e4 if f['rem'] else 0.0
    f['lg']=lm.get(row.league,np.nan)
    out.append(f)
    e=row.end
    for pl in (row.home,row.away):
        ph[pl].append((e,row.r,row.pps,row.tb,row.blow,row.N))
    pair[key].append((e,row.r,row.wsets,row.home))
F=pd.DataFrame(out); D=pd.concat([T.reset_index(drop=True),F],axis=1)
D['day']=((D.start/1000-11*3600)//86400).astype(int); D['wk']=D.day//7
D.to_pickle('/home/claude/data/pd_D.pkl'); print(D.shape, D.r.describe())
