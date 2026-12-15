"""Blue (match total) + player totals as ONE bankroll; favourite/underdog; ST signals filtered by the blue model."""
import pickle, sys, gc, numpy as np, pandas as pd
sys.path.insert(0, 'src'); sys.path.insert(0, 'lab/scripts')
D = '/home/claude/data/'
F, L = pickle.load(open(D + 'otros.pkl', 'rb'))
win = {}
for g, v in F.items():
    o = {tt: C for gg, tt, P, C, B in v[1] if gg == 1 and C and C > 1 and not B}
    if 1 in o and 3 in o: win[g] = (1/o[1])/(1/o[1] + 1/o[3])      # prob. home wins
del F, L; gc.collect()
T0 = pd.Timestamp('2026-11-27 11:00').value//10**6; T1 = pd.Timestamp('2026-12-13 22:06').value//10**6
def prep(x, g='g'):
    x = x.rename(columns={g: 'gid'}); x = x[(x.t >= T0) & (x.t <= T1)].copy()
    x['u'] = np.where(x.y == 1, x.price - 1, -1.0); x['dia'] = (x.t - 11*3600000)//86400000; return x
A = prep(pd.read_pickle(D + 'c1_picks.pkl'), 'gid'); J = prep(pd.read_pickle(D + 'jug_60.pkl'))
def met(x, lab, w=None):
    x = x.sort_values('t', kind='stable'); u = x.u if w is None else x.u*x[w]; st = c = 0
    for v in x.y: c = 0 if v else c+1; st = max(st, c)
    cum = np.r_[0, u.cumsum()]; d = u.groupby(x.dia).sum(); n = len(x)//10*10; b = x.y.values[:n].reshape(-1, 10).sum(1)
    risk = len(x) if w is None else x[w].sum()
    print(f'  {lab:34s} n/d={len(x)/x.dia.nunique():4.0f} gana={x.y.mean()*100:4.1f} rend={u.sum()/risk*100:+5.1f} u/d={u.sum()/x.dia.nunique():+5.1f} racha={st:2d} caida={(np.maximum.accumulate(cum)-cum).max():4.1f} 6de10={100*(b>=6).mean():.0f}% dias+={int((d>0).sum())}/{len(d)} peor_dia={d.min():+.1f}')
both = set(A.gid) & set(J.gid)
C = pd.concat([A.assign(s='azul'), J.assign(s='jug')]).sort_values('t', kind='stable')
C['w'] = np.where(C.gid.isin(both), 0.5, 1.0)
print('1) UNA SOLA BANCA (27/11-13/12)')
met(A, 'azul sola'); met(J, 'jugador solo (cupo 60)'); met(C, 'las dos, 1 unidad cada una'); met(C, 'las dos, partido repetido a media', 'w')
met(C.drop_duplicates('gid'), 'una por partido (la primera)')
a, j = A.drop_duplicates('gid').set_index('gid'), J.drop_duplicates('gid').set_index('gid'); g = list(both)
ya, yj = a.loc[g].y.values, j.loc[g].y.values
print(f'\n2) DESCORRELACION: partidos en comun {len(g)} ({100*len(g)/len(J):.0f}% de jugador, {100*len(g)/len(A):.0f}% de azul)')
print(f'  mismo partido: correlacion {np.corrcoef(ya, yj)[0,1]:.2f} · pierden las dos {100*np.mean((ya==0)&(yj==0)):.0f}% · si azul pierde, jugador pierde {100*np.mean(yj[ya==0]==0):.0f}% (normal {100*(1-J.y.mean()):.0f}%)')
for lab, k in (('por dia', 'dia'), ('por bloque de 3h', 'h3')):
    z = pd.concat([x[~x.gid.isin(both)].assign(h3=lambda q: q.t//10800000).groupby(k).u.mean() for x in (A, J)], axis=1).dropna()
    print(f'  partidos distintos, rendimiento {lab}: correlacion {z.corr().iloc[0,1]:+.2f}')
print('\n3) INCERTIDUMBRE (remuestreo por dias, 4000 veces): rendimiento por 100 (rango 90%)')
rng = np.random.default_rng(0)
for lab, x in (('azul', A), ('jugador', J), ('las dos', C)):
    q = x.groupby('dia').u.agg(['sum', 'size']).values; i = rng.integers(0, len(q), (4000, len(q)))
    r = q[i, 0].sum(1)/q[i, 1].sum(1)*100; print(f'  {lab:8s} {np.percentile(r, 5):+.1f} a {np.percentile(r, 95):+.1f}')
print('\n4) FAVORITO contra NO FAVORITO (cuota de ganador antes de empezar)')
J['ph'] = J.gid.map(win); J['pf'] = np.where(J.pl == 1, J.ph, 1 - J.ph)
J['quien'] = pd.cut(J.pf, [0, .4, .6, 1], labels=['no favorito', 'parejo', 'favorito'])
print(J.dropna(subset=['pf']).groupby('quien', observed=False).agg(n=('u', 'size'), gana=('y', 'mean'), rend=('u', 'mean')).round(3).to_string())
A['ph'] = A.gid.map(win); A['des'] = pd.cut((A.ph - .5).abs(), [-1, .1, .2, 1], labels=['parejo', 'algo desigual', 'muy desigual'])
print('  azul segun desnivel del partido'); print(A.dropna(subset=['ph']).groupby('des', observed=False).agg(n=('u', 'size'), gana=('y', 'mean'), rend=('u', 'mean')).round(3).to_string())
print('\n5) TUS ST (señales ejecutables) pasadas por el filtro de la azul (entrenada solo con semanas previas)')
import c1_modelo as M
R = prep(pd.read_pickle(D + 'lab.pkl').query('elig').drop(columns=['u', 'p', 'wk', 'day', 'w', 'ts', 'pl']).assign(y=lambda z: (z.final < z.line).astype(int)))
base = list(range(M.X.shape[1])); R['p'] = np.nan
ts = pd.to_datetime(R.t - 10*3600000, unit='ms'); R['wk'] = ts.dt.strftime('%G-W%V')
for wk in ('2026-W48', '2026-W49', '2026-W50'):
    m, mu, sd = M.fit(((M.d.wk < wk) & (M.d.wk >= '2026-W45')).values, base, M.d.y.values)
    te = ((M.d.wk == wk) & (M.d.side == 'under')).values
    q = M.d[te][['gid', 'line', 't']].copy(); q['p'] = m.predict_proba((M.X[te]-mu)/sd)[:, 1]
    z = R[R.wk == wk][['gid', 'line', 't']].reset_index()
    j = pd.merge_asof(z.sort_values('t'), q.sort_values('t').rename(columns={'t': 'tm'}), left_on='t', right_on='tm', by=['gid', 'line'])
    R.loc[j['index'].values, 'p'] = j.p.values
R['ev'] = R.p*R.price - 1
print(f'  señales con precio del modelo para comparar: {R.p.notna().mean()*100:.0f}%')
for per, m in (('27/11-06/12', R.wk < '2026-W50'), ('07/12-13/12', R.wk == '2026-W50')):
    print(' ', per)
    for rule in ('st0', 'st3', 'st5', None):
        x = R[m & ((R.rule == rule) if rule else True)]
        met(x.drop_duplicates('gid') if rule is None else x, f'{rule or "las tres, 1 por partido"} tal cual')
        y = x[x.ev >= 0.139]
        if rule is None: y = y.drop_duplicates('gid')
        if len(y) > 20: met(y, f'{rule or "las tres, 1 por partido"} + filtro azul')
