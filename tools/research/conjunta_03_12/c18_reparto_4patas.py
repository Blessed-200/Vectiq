import numpy as np, pandas as pd, itertools
E=pd.read_pickle('E.pkl').sort_values('st').reset_index(drop=True)
LEGS=['ST3','ST5','ST0','CONJ']; E['u2']=E.u-0.03
mc_=E[E.leg=='CONJ'].u.mean(); E.loc[E.leg=='CONJ','u2']=E.u-0.32*mc_-0.03
E['pnl']=E.p*E.u2; E['blk']=(E.st//(6*3.6e6)).astype(int); E['hb']=((E.st%(6*3.6e6))//3.6e6).astype(int)
blks=sorted(E.blk.unique()); M=np.zeros((len(blks),6,4)); idx={b:i for i,b in enumerate(blks)}
for r in E.itertuples(): M[idx[r.blk],r.hb,LEGS.index(r.leg)]+=r.pnl
dayof=np.array([E[E.blk==b].day.min() for b in blks])
print('bloques',len(blks),'| ganancia prudente por pata (suma %banca):',dict(zip(LEGS,M.sum((0,1)).round(1))))
rng=np.random.default_rng(21)
def sim(Msub,N=1500,K=120):
    idx_=rng.integers(0,len(Msub),(N,K)); return Msub[idx_]            # (N,K,6,4)
def evalalloc(G,a):
    x=(G@a).reshape(G.shape[0],-1); eq=np.cumsum(x,axis=1); pk=np.maximum.accumulate(np.concatenate([np.zeros((len(x),1)),eq],1),axis=1)[:,1:]
    dd=(eq-pk).min(1); return np.median(eq[:,-1]),np.percentile(dd,5),np.median(dd)
grid=[0,.25,.5,.75,1,1.25,1.5,2]
G=sim(M); cur=evalalloc(G,np.array([1,1,1,1.]))
print('ACTUAL (1,1,1,1): ganancia 30d mediana %.0f | caída mediana %.1f | cola 5%% %.1f'%(cur[0],cur[2],cur[1]))
res=[]
for a in itertools.product(grid,repeat=4):
    if sum(a)==0: continue
    g,d5,dm=evalalloc(G,np.array(a)); res.append((a,g,d5,dm))
R=pd.DataFrame(res,columns=['a','gan','cola5','dd_med']); R['ratio']=R.gan/R.cola5.abs()
for lim in (cur[1],-14,-18,-20):
    s=R[R.cola5>=lim].sort_values('gan',ascending=False).head(3); print('\nMejores con cola ≥ %.1f:'%lim)
    for r in s.itertuples(): print('   ST3 %.2f ST5 %.2f ST0 %.2f CONJ %.2f -> gan %.0f cola %.1f (vs actual gan %.0f cola %.1f)'%(*r.a,r.gan,r.cola5,cur[0],cur[1]))
print('\nMejor ganancia/cola:',R.sort_values('ratio',ascending=False).head(3).apply(lambda r:(r.a,round(r.gan),round(r.cola5,1),round(r.ratio,1)),axis=1).tolist())
R.to_pickle('R_grid.pkl')
# validación: optimizar con la primera mitad de días, probar en la segunda
tr=dayof<=20787; te=~tr
Gtr,Gte=sim(M[tr]),sim(M[te]); cur_te=evalalloc(Gte,np.array([1,1,1,1.])); cur_tr=evalalloc(Gtr,np.array([1,1,1,1.]))
res=[(a,*evalalloc(Gtr,np.array(a))) for a in itertools.product(grid,repeat=4) if sum(a)>0]
Rt=pd.DataFrame(res,columns=['a','gan','cola5','dd_med']); lim=cur_tr[1]
best=Rt[Rt.cola5>=lim].sort_values('gan',ascending=False).iloc[0]; ev=evalalloc(Gte,np.array(best.a))
print('\nVALIDACIÓN: óptimo con días ≤27/12… (entrenamiento) = %s ; en los días restantes: gan %.0f cola %.1f | actual: gan %.0f cola %.1f'%(best.a,ev[0],ev[1],cur_te[0],cur_te[1]))
