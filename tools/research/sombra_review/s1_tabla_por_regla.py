import sqlite3, numpy as np, pandas as pd
REF={"R1":(43.6,26.0),"R2":(42.5,49.0),"R3":(43.2,30.2),"R4":(35.8,37.0),"R5":(29.7,20.2),"R7":(28.5,29.1),"R10":(30.2,14.1),"R12":(29.5,22.3),"R13":(29.2,24.7),"R37":(29.9,23.1)}
b=pd.read_sql("select * from bets",sqlite3.connect('led6/sombra.sqlite'))
b['u']=np.where(b.result=='W',b.price-1,np.where(b.result=='L',-1.0,np.where(b.result=='V',0.0,np.nan)))
b['blk']=(b.ts_ms//1000)//(6*3600); b['day']=((b.ts_ms/1000-10*3600)//86400).astype(int)
b['d']=pd.to_datetime(b.day*86400+10*3600,unit='s').dt.strftime('%m-%d')
rng=np.random.default_rng(0)
def ci(x,blk,B=2000):
    g=x.groupby(blk.values).agg(['sum','count']); s=g['sum'].values;c=g['count'].values
    r=[s[i].sum()/c[i].sum() for i in (rng.integers(0,len(s),len(s)) for _ in range(B))]; return np.percentile(r,[2.5,97.5])*100
print('días de sombra:',sorted(b.d.unique()), ' desde',pd.to_datetime(b.ts_ms.min(),unit='ms'),'hasta',pd.to_datetime(b.ts_ms.max(),unit='ms'))
rows=[]
for r,g in b.groupby('rule'):
    s=g[g.result.isin(['W','L'])]; v=(g.result=='V').sum()
    lo,hi=ci(s.u,s.blk); wc=g.u.fillna(0).copy(); wc[g.result=='V']=-1.0   # peor caso: los void son derrota
    ref=REF[r]
    rows.append((r,len(g),len(s),v,(s.result=='W').mean()*100,s.price.mean(),s.u.mean()*100,lo,hi,wc.sum()/len(g)*100,(s.side=='over').mean()*100,ref[0],ref[1],ref[0]/2,s.u.sum()))
T=pd.DataFrame(rows,columns=['regla','n','liq','void','hit%','precio','ROI%','IC_lo','IC_hi','ROI_void=pérdida','%over','ROI_conf','ROI_ciego','mitad_conf','profit_u'])
print(T.round(1).to_string(index=False))
print('\n--- ROI % por día de apuestas (n)')
P=b[b.result.isin(['W','L'])].pivot_table(index='rule',columns='d',values='u',aggfunc=['mean','size'])
m=P['mean']*100; n=P['size']
out=pd.DataFrame({d:[f'{m.loc[r,d]:+.0f} ({int(n.loc[r,d])})' if pd.notna(m.loc[r,d]) else '-' for r in m.index] for d in m.columns},index=m.index); print(out.to_string())
print('\n--- Under vs Over')
x=b[b.result.isin(['W','L'])].groupby(['rule','side']).u.agg(['size','mean']); x['mean']*=100; print(x.round(1).unstack().to_string())
b.to_pickle('an6/sombra.pkl')
