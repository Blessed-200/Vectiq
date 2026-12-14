import pickle, sys, numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
B, BL = pickle.load(open('/home/claude/data/bets.pkl', 'rb')); T = pd.concat([B, BL])
def one(x): return x.sort_values('t', kind='stable').drop_duplicates('gid')
a, v = one(T[T.curve == 'azul']), one(T[T.curve == 'verde'])
m = a[['gid','side']].merge(v[['gid','side']], on=['gid','side'])
doble = pd.concat([a[a.gid.isin(m.gid)], v[v.gid.isin(m.gid)]]).sort_values('t').drop_duplicates('gid', keep='last')
S = [('Lo de hoy', T[T.curve == 'roja'], '#b0443a'), ('Azul (tu bot nuevo)', a, '#2b5c9e'), ('Verde (reglas R)', v, '#2f7d4f'), ('DOBLE: azul y verde coinciden', doble, '#8a5cb0')]
cut = pd.Timestamp('2026-12-13 17:06')
fig, ax = plt.subplots(3, 1, figsize=(8, 11))
for n, x, c in S:
    x = x.sort_values('t')
    ax[0].plot(x.cuba, x.u.cumsum(), color=c, lw=1.3, label=n)
    ax[1].plot(x.cuba, x.u.expanding().mean()*100, color=c, lw=1.3, label=n)
    q = x[x.cuba >= cut]; ax[2].plot(q.cuba, q.u.cumsum(), color=c, lw=1.3, label=f'{n}: {len(q)}')
ax[0].set_title('27 nov - 14 dic · unidades ganadas (1 por apuesta)', fontsize=10); ax[1].set_title('Lo mismo por cada 100 apostadas (compara calidad, no volumen)', fontsize=10)
ax[1].set_ylim(0, 40); ax[2].set_title('Solo datos que NINGÚN modelo vio (13 dic 5pm - 14 dic 10am, Cuba)', fontsize=10)
for p in ax: p.grid(alpha=.3); p.legend(fontsize=8); p.tick_params(labelsize=7)
ax[0].axvline(cut, color='k', ls='--', lw=.8)
plt.tight_layout(); plt.savefig('/home/claude/data/vectiq_comparacion.png', dpi=150)
for n, x, c in S:
    q = x[x.cuba >= cut]; print(n, len(x), round(x.u.mean()*100,1), '| ciego', len(q), round(q.u.sum(),1))
