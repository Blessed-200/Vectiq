import pandas as pd, numpy as np
exec(open('an8/grid.py').read().split("base=score(cap)")[0])
st=pd.read_pickle('an5/stage_all.pkl'); k1=st[(st.k==1)&st.centre.notna()&(st.centre>60)&(st.centre<140)][['gid','centre']].drop_duplicates('gid').rename(columns={'centre':'c1'})
Gf=Gf.merge(k1,on='gid',how='left'); Gf['res']=np.where(Gf.c1.notna(),Gf.final-Gf.c1,Gf.final-Gf.c0)      # definición del bot
def daily(HALF,C):
    z,sds=zs(HALF,250); s=cap*mult(z,C,sds); s=s*cap.sum()/s.sum(); return pd.Series(s*O.u.values).groupby(O.day.values).sum()
d5=daily(5,.52); rng=np.random.default_rng(0)
for H in [15]:
    dh=daily(H,.52); df=dh-d5; b=[df.sample(len(df),replace=True,random_state=int(rng.integers(1e9))).sum() for _ in range(4000)]
    print(f'memoria {H:2d} d vs 5 d (C=.52, igual capital): extra {df.sum():+.1f} u  IC95 días [{np.percentile(b,2.5):+.1f},{np.percentile(b,97.5):+.1f}]  días mejor {int((df>0).sum())}/{len(df)}  t={df.mean()/(df.std()/np.sqrt(len(df))):+.2f}')
