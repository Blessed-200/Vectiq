import pandas as pd, numpy as np
sc=pd.read_pickle('an7/sc.pkl')
sc['set']=sc.ns
d=sc[(sc.scorer>0)&(sc.dtp==1)&(sc.dns==0)].copy()          # solo transiciones limpias de 1 punto dentro de un set
d=d.sort_values(['gid','ts']); g=d.groupby(['gid','set'])
d['prev']=g.scorer.shift(1); d['prev_ts']=g.ts.shift(1)
d=d[d.prev.notna()&((d.ts-d.prev_ts)<=60000)]              # sin huecos de la cinta
d['same']=(d.scorer==d.prev).astype(float)
# esperado bajo barajado dentro de cada set: P(same)= (n1(n1-1)+n2(n2-1))/(n(n-1)) con n1,n2 puntos de cada lado del set
sets=d.groupby(['gid','set']).agg(n=('same','size'),obs=('same','sum'),s1=('scorer',lambda s:(s==1).sum()))
sets['n_pts']=sets.n+1   # puntos en el set con anterior (aprox)
# usamos los conteos de puntos por lado a partir de la secuencia completa del set
full=sc[(sc.scorer>0)].groupby(['gid','set']).scorer.agg(n1=lambda s:(s==1).sum(),n2=lambda s:(s==2).sum())
sets=sets.join(full); sets=sets[(sets.n1+sets.n2)>=8]
N=sets.n1+sets.n2; exp_p=(sets.n1*(sets.n1-1)+sets.n2*(sets.n2-1))/(N*(N-1))
obs_rate=sets.obs.sum()/sets.n.sum(); exp_rate=(exp_p*sets.n).sum()/sets.n.sum()
# varianza bajo el barajado para el IC (aprox. binomial)
var=(exp_p*(1-exp_p)*sets.n).sum(); z=(sets.obs.sum()-(exp_p*sets.n).sum())/np.sqrt(var)
print('sets',len(sets),'pares consecutivos',int(sets.n.sum()))
print('P(mismo anotador que el punto anterior): observado %.4f | esperado si los puntos se barajan %.4f | z=%.1f'%(obs_rate,exp_rate,z))
# por tamaño de ventaja: separar rachas largas
d['k_run']=0
# efecto del servicio: ¿el que saca gana más? server 1/2 identifica quien sacó en el cambio previo -> aproximación
print('servidor == anotador (server col):',(d.server==d.scorer).mean().round(4))
# varianza del total del set: real vs puntos independientes con p por partido estimado en los OTROS sets
fin=sc[sc.scorer>0].groupby(['gid','set']).agg(n1=('scorer',lambda s:(s==1).sum()),n2=('scorer',lambda s:(s==2).sum()))
fin['tot']=fin.n1+fin.n2; fin=fin[(fin.tot>=15)&(fin.tot<=40)]   # sets completos aprox
gp=fin.groupby('gid'); fin['P1']=gp.n1.transform('sum'); fin['P2']=gp.n2.transform('sum'); fin['ns']=gp.n1.transform('size')
fin=fin[fin.ns>=4]
fin['p_other']=(fin.P1-fin.n1)/((fin.P1-fin.n1)+(fin.P2-fin.n2))
rng=np.random.default_rng(7)
def sim_set(p):
    a=b=0
    while True:
        if rng.random()<p: a+=1
        else: b+=1
        if (a>=11 or b>=11) and abs(a-b)>=2: return a+b
sub=fin.sample(min(6000,len(fin)),random_state=3)
simt=np.array([sim_set(p) for p in sub.p_other.values])
print('Total por set  real: media %.2f sd %.2f P(≥23)=%.3f | iid con p de otros sets: media %.2f sd %.2f P(≥23)=%.3f'%(sub.tot.mean(),sub.tot.std(),(sub.tot>=23).mean(),simt.mean(),simt.std(),(simt>=23).mean()))
