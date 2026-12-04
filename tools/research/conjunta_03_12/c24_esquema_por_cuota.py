import sqlite3, pandas as pd, numpy as np
a=pd.read_sql("select game_id,kind,ts_ms as ats from alerts",sqlite3.connect('st3.sqlite'))
km={'bet':'ST3','st5':'ST5','st0':'ST0'}; a=a[a.kind.isin(km)].copy(); a['leg']=a.kind.map(km)
fr=[]
for n,leg in [('st3','ST3'),('st5','ST5'),('st0','ST0')]:
    b=pd.read_sql("select game_id,price,result from bets",sqlite3.connect(n+'.sqlite')); b['leg']=leg; fr.append(b)
B=pd.concat(fr).merge(a[['game_id','leg','ats']],on=['game_id','leg']); B=B[B.result.isin(['W','L'])].copy()
B['u']=np.where(B.result=='W',B.price-1,-1.0); B['day']=((B.ats/1000-10*3600)//86400).astype(int); B=B.sort_values('ats').reset_index(drop=True)
B.to_pickle('B_hist.pkl')
bins=[1,1.6,1.8,1.9,2.0,2.1,2.2,9]
B['pb']=pd.cut(B.price,bins)
print(B.groupby(['leg','pb'],observed=True).agg(n=('u','size'),wr=('u',lambda x:(x>0).mean()),roi=('u','mean')).round(3).to_string())
# esquemas de stake dentro de cada pata (misma exposición media)
def mdd(x):
    c=np.cumsum(x); pk=np.maximum.accumulate(np.concatenate([[0],c]))[1:]; return (c-pk).min()
base={'ST3':.7,'ST5':1.0,'ST0':.65}
def scheme(df,kind):
    p=df.price.values; 
    if kind=='plano': w=np.ones(len(df))
    elif kind=='ganancia_igual': w=1/(p-1)            # más stake a cuota baja: gana lo mismo
    elif kind=='cuota_alta': w=(p-1)
    elif kind=='kelly_plano': w=1/(p-1)**0   
    return w/w.mean()
rows=[]
for leg in ['ST3','ST5','ST0']:
    d=B[B.leg==leg]
    for k in ['plano','ganancia_igual','cuota_alta']:
        w=scheme(d,k)*base[leg]; pnl=w*d.u.values
        # bootstrap por días: ganancia y caída máx en trozos de 5 días
        days=sorted(d.day.unique()); rng=np.random.default_rng(3); res=[]
        for _ in range(1500):
            ch=rng.choice(days,8); seq=np.concatenate([pnl[d.day.values==x] for x in ch]); res.append((seq.sum(),mdd(seq)))
        res=np.array(res); rows.append((leg,k,pnl.sum(),mdd(pnl),np.median(res[:,0]),np.percentile(res[:,1],5)))
print(pd.DataFrame(rows,columns=['pata','esquema','gan_total_%banca','caida_max','mediana_gan_8d','cola5_caida_8d']).round(1).to_string())
