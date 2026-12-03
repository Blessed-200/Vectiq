import pandas as pd, numpy as np
A=pd.read_pickle('an8/alerts.pkl'); O=pd.read_pickle('an8/oos3.pkl').sort_values('ts').reset_index(drop=True)
m=pd.read_parquet('zipx/results/matches.parquet').set_index('gid')
def prep(d):
    d=d.copy(); d['hr']=(((d.ts/3.6e6)%24)-5)%24; d['hb']=pd.cut(d.hr,[-1,6,12,18,24],labels=['0-6','6-12','12-18','18-24']).astype(str)
    d['lg']=d.gid.map(m.league).fillna('NA').str.replace('Masters. ','',regex=False); d['lgb']=d.lg.where(d.lg.isin(['Rusia','Polonia','Belarús','España']),'otras'); d['kb']=d.k.clip(upper=3); return d
A=prep(A); O=prep(O)
cap=lambda d:d.U.values*np.where(d.groupby('gid').cumcount()>=1,.5,1.0)
def eb_mult(df,cols,M0=250.0,c=1.0,lo=.5,hi=1.5):
    """multiplicador por celda: ROI posterior de la celda (encogido hacia el de su estrategia) frente al de su estrategia, solo con días anteriores"""
    mult=pd.Series(1.0,index=df.index)
    for D in sorted(df.day.unique()):
        tr=A[A.day<D]; te=df[df.day==D]
        if len(tr)<500: continue
        gk=tr.groupby('kind').u.mean(); cell=tr.groupby(['kind']+cols).u.agg(['sum','count']).reset_index()
        cell['prior']=cell.kind.map(gk); cell['post']=(cell['sum']+M0*cell.prior)/(cell['count']+M0)
        key=te[['kind']+cols].merge(cell[['kind']+cols+['post','prior']],on=['kind']+cols,how='left'); d=(key.post-key.prior).fillna(0).values
        # escala: roi medio ≈ 0.13; un exceso de +0.10 de ROI pide ×(1+c)
        mult[te.index]=np.clip(1+c*d/0.10,lo,hi)
    return mult
live=cap(O)*O.mlive.values
def metr(st,base,df=O):
    s=st*base.sum()/st.sum(); pnl=s*df.u.values; o=np.argsort(df.ts.values+55*60_000,kind='stable'); eq=np.cumsum(pnl[o]); mdd=(eq-np.maximum.accumulate(np.r_[0,eq])[1:]).min()
    d=pd.Series(pnl).groupby(df.day.values).sum(); return pnl.sum(),mdd,d
b0=metr(live,live)
print(f'tilt vivo (referencia): PnL {b0[0]:.1f}  MDD {b0[1]:.2f}   OOS alertas {len(O)}  días {O.day.nunique()}')
for nm,cols in [('estrategia × etapa',['kb']),('estrategia × franja horaria',['hb']),('estrategia × liga',['lgb']),('estrategia × etapa × franja',['kb','hb']),('estrategia × etapa × liga',['kb','lgb']),('estrategia × etapa × franja × liga',['kb','hb','lgb'])]:
    for M0 in [150,500]:
        mu_=eb_mult(O,cols,M0); r=metr(live*mu_.values,live); dl=r[2]-b0[2]
        print(f' {nm:36s} M0={M0:3d} PnL {r[0]:7.1f} ({r[0]-b0[0]:+6.1f})  MDD {r[1]:6.2f}  días mejor {int((dl>0).sum())}/{len(dl)}  t={dl.mean()/(dl.std()/np.sqrt(len(dl))+1e-9):+.2f}  mult sd {mu_.std():.3f}')
