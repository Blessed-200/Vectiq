import numpy as np, pandas as pd
pd.set_option('display.width',250)
S=pd.read_pickle('S.pkl'); x=S[~S.es_real]
rows=[]
for r,g in x.groupby('rule'):
    for nm,h in (('c=1',g[g.c==1]),('c>=2',g[g.c>=2]),('c>=3',g[g.c>=3])):
        rows.append((r,nm,len(h),h.u.mean()*100,h[h.fase.str.startswith('A')].u.mean()*100,len(h[h.fase.str.startswith('B')]),h[h.fase.str.startswith('B')].u.mean()*100))
T=pd.DataFrame(rows,columns=['regla','nivel','n','ROI','ROI_A','nB','ROI_B'])
print(T.pivot(index='regla',columns='nivel',values=['n','ROI','ROI_B']).round(1).to_string())
# prueba de permutación: ¿difieren las reglas entre sí a igual c>=2? (ANOVA por permutación de etiqueta de regla, bloques=partido)
h=x[x.c>=2].copy(); obs=h.groupby('rule').u.mean().var()
rng=np.random.default_rng(1); perm=[]
for _ in range(2000):
    h['rp']=rng.permutation(h.rule.values); perm.append(h.groupby('rp').u.mean().var())
print('\nVarianza del ROI entre reglas (c>=2): obs %.4f, p de permutación %.3f'%(obs,(np.array(perm)>=obs).mean()))
h=x[x.c==1].copy(); obs=h.groupby('rule').u.mean().var(); perm=[]
for _ in range(2000):
    h['rp']=rng.permutation(h.rule.values); perm.append(h.groupby('rp').u.mean().var())
print('Idem c==1: obs %.4f, p %.3f'%(obs,(np.array(perm)>=obs).mean()))
