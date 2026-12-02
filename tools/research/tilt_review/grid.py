import pandas as pd, numpy as np, itertools
O=pd.read_pickle('an8/oos3.pkl').sort_values('ts').reset_index(drop=True)
G=pd.read_pickle('an8/games.pkl'); Gf=G[G.final.notna()].copy(); Gf['res']=Gf.final-Gf.c0; Gf['avail']=Gf.start+90*60_000
LO,HI,ZC=0.4,1.6,3.0
cap=O.U.values*np.where(O.groupby('gid').cumcount()>=1,.5,1.0)
def zs(HALF,LAM):
    z=np.zeros(len(O)); sds={}
    for D in sorted(O.day.unique()):
        cut=D*86_400_000+36_000_000; g=Gf[Gf.avail<=cut]
        names=sorted(set(g.home)|set(g.away)); ix={p:i for i,p in enumerate(names)}; P=len(names)
        ia=g.home.map(ix).values; ib=g.away.map(ix).values; y=g.res.values; age=np.maximum((cut-g.start.values)/86.4e6,0); w=0.5**(age/HALF)
        y=y-np.average(y,weights=w); M=np.zeros((P,P)); np.add.at(M,(ia,ia),w); np.add.at(M,(ib,ib),w); np.add.at(M,(ia,ib),w); np.add.at(M,(ib,ia),w); M[np.diag_indices(P)]+=LAM
        rhs=np.zeros(P); np.add.at(rhs,ia,w*y); np.add.at(rhs,ib,w*y); th=np.linalg.solve(M,rhs); s_tr=th[ia]+th[ib]; sd=float(np.std(s_tr)) or 1.0
        te=O[O.day==D]; 
        for i,r in zip(te.index,te.itertuples()):
            z[i]=np.clip((th[ix[r.a]]+th[ix[r.b]])/sd,-ZC,ZC) if (r.a in ix and r.b in ix) else 0.0
        sds[D]=(s_tr/sd)
    return z,sds
def mult(z,C,sds):
    m=np.clip(1-C*z,LO,HI); allz=np.concatenate([np.clip(v,-ZC,ZC) for v in sds.values()]); nm=np.clip(1-C*allz,LO,HI).mean(); return m/nm
def score(st):
    s=st*cap.sum()/st.sum(); pnl=s*O.u.values; d=pd.Series(pnl).groupby(O.day.values).sum(); o=np.argsort(O.ts.values+55*60_000,kind='stable'); eq=np.cumsum(pnl[o]); mdd=(eq-np.maximum.accumulate(np.r_[0,eq])[1:]).min()
    days=np.sort(O.day.unique()); h=days[len(days)//2]; return pnl.sum(),mdd,pnl[(O.day<h).values].sum(),pnl[(O.day>=h).values].sum(),d.mean()/d.std()
base=score(cap); print('plano con tope: PnL %.1f MDD %.2f'%(base[0],base[1]))
rows=[]
for HALF,LAM in itertools.product([3,5,10,20,45],[100,250,600,1500]):
    z,sds=zs(HALF,LAM)
    for C in [0.3,0.52,0.8]:
        s=score(cap*mult(z,C,sds)); rows.append(dict(half=HALF,lam=LAM,C=C,PnL=s[0],MDD=s[1],mitad1=s[2],mitad2=s[3],sharpe=s[4],PnL_MDD=s[0]/abs(s[1])))
R=pd.DataFrame(rows); R.to_pickle('an8/grid.pkl'); pd.set_option('display.width',200)
print(R.pivot_table(index=['half','lam'],columns='C',values='PnL').round(0).to_string())
cur=R[(R.half==5)&(R.lam==250)&(R.C==0.52)].iloc[0]; print('\nactual (5,250,0.52):',cur.round(2).to_dict())
print('\nmejores 8 por PnL:'); print(R.sort_values('PnL',ascending=False).head(8).round(2).to_string(index=False))
print('\nmejores 5 por PnL/MDD:'); print(R.sort_values('PnL_MDD',ascending=False).head(5).round(2).to_string(index=False))
