from b8_conjunta import *
import sys
rng=np.random.default_rng(7)
def prudent(E,is_rule,shave=0.32,pts=0.03):
    E=E.copy()
    if is_rule:
        m=E.u.mean(); E['u']=E.u-shave*max(m,0)-pts
    else: E['u']=E.u-pts
    return E
def paths(E,blk_h=6):
    E=E.copy(); E['st']=E.ts+LAG; E['b']=(E.st//(blk_h*3.6e6)).astype(int); E=E.sort_values('st')
    return [ (g.p*g.u).values for _,g in E.groupby('b')]
def mc(E,days=30,N=3000,blk_h=6):
    P=paths(E,blk_h); k=int(days*24/blk_h); dds=[];gs=[]
    for _ in range(N):
        pick=rng.integers(0,len(P),k); x=np.concatenate([P[i] for i in pick]); eq=np.cumsum(x)
        pk=np.maximum.accumulate(np.r_[0,eq])[1:]; dds.append((eq-pk).min()); gs.append(eq[-1])
    return np.percentile(dds,[50,5,1]),np.percentile(gs,[5,50,95])
base_p=prudent(base,False)
def scale(E,f): E=E.copy(); E['p']*=f; return E
res=[]
def add(name,E,f=1.0,rule=True):
    M=pd.concat([base_p,prudent(scale(E,f),True)]) if E is not None else base_p
    dd,g=mc(M); res.append((name,dd[0],dd[1],dd[2],g[0],g[1],g[2],g[1]/abs(dd[1])))
add('Trío (prudente)',None)
for nm,key in [('C1 plano c>=2','C1 c>=2 plano 0,5'),('C4 pesos c>=2','C4 c>=2 pesos(todo) 0,5'),('C6 pesos+g(c)','C6 c>=2 pesos(todo), g(c)=1,1.25,1.5'),('C3 c>=3 plano','C3 c>=3 plano 0,5')]:
    for f in (0.5,1.0):
        add(f'{nm} x{f} (base {0.5*f})',V[key],f)
print(pd.DataFrame(res,columns=['cartera','DD_mediana','DD_p95','DD_p99','gan30_p5','gan30_med','gan30_p95','gan/DDp95']).round(1).to_string(index=False))
print('\n(todo en % de la banca, 30 días, haremos bootstrap de bloques de 6 h con rebaja prudente: reglas −32 % ROI y −3 pts/apuesta; reales −3 pts)')
