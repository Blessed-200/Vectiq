import pandas as pd, numpy as np, itertools
B=pd.read_pickle('B_hist.pkl'); L=['ST3','ST5','ST0']; base=np.array([.7,1.0,.65])
B['pnl']=(B.u-0.03)*0   # se calcula abajo por pata
B['blk']=(B.ats//(6*3.6e6)).astype(int); B['hb']=((B.ats%(6*3.6e6))//3.6e6).astype(int)
blks=sorted(B.blk.unique()); ix={b:i for i,b in enumerate(blks)}
M=np.zeros((len(blks),6,3))
for r in B.itertuples(): M[ix[r.blk],r.hb,L.index(r.leg)]+=(r.u-0.03)*base[L.index(r.leg)]   # recorte prudente -3 pts por apuesta
half=len(blks)//2; print('bloques',len(blks),'ganancia por pata (%banca, con recorte):',dict(zip(L,M.sum((0,1)).round(0))))
rng=np.random.default_rng(5)
def ev(Ms,a,N=800,K=120):
    idx=rng.integers(0,len(Ms),(N,K)); x=(Ms[idx]@a).reshape(N,-1); eq=np.cumsum(x,1); pk=np.maximum.accumulate(np.concatenate([np.zeros((N,1)),eq],1),1)[:,1:]
    dd=(eq-pk).min(1); return np.median(eq[:,-1]),np.percentile(dd,5)
grid=[.5,.75,1,1.25,1.5]; combos=[a for a in itertools.product(grid,repeat=3)]
def run(Ms,seed):
    global rng; rng=np.random.default_rng(seed); cur=ev(Ms,np.ones(3)); out=[(a,*ev(Ms,np.array(a))) for a in combos]
    return cur,pd.DataFrame(out,columns=['a','gan','cola'])
for name,Ms in [('TODO 31 días',M),('1ª mitad',M[:half]),('2ª mitad',M[half:])]:
    cur,R=run(Ms,7); ok=R[R.cola>=cur[1]-0.01].sort_values('gan',ascending=False).head(3)
    print('\n',name,'| ACTUAL gan %.0f cola %.1f'%cur)
    for r in ok.itertuples(): print('   mejor con la misma cola: ST3 %.2f ST5 %.2f ST0 %.2f -> gan %.0f cola %.1f (%+.1f%% ganancia)'%(*r.a,r.gan,r.cola,(r.gan/cur[0]-1)*100))
# validación cruzada: óptimo en 1ª mitad -> evaluar en 2ª y al revés
for tr,te,nm in [(M[:half],M[half:],'opt 1ª→prueba 2ª'),(M[half:],M[:half],'opt 2ª→prueba 1ª')]:
    cur,R=run(tr,11); best=R[R.cola>=cur[1]-0.01].sort_values('gan',ascending=False).iloc[0]; rng=np.random.default_rng(13)
    c2=ev(te,np.ones(3)); b2=ev(te,np.array(best.a)); print('\n',nm,': óptimo',best.a,'| fuera de muestra: actual gan %.0f cola %.1f ; óptimo gan %.0f cola %.1f'%(*c2,*b2))
