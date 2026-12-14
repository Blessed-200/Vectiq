"""Entry timing, filters vs random removal, concurrency, second entries, Under drift."""
import pickle, sys, gc, numpy as np, pandas as pd
sys.path.insert(0, 'src'); sys.path.insert(0, 'lab/scripts')
import c1_modelo as C
from exp import summ, ctrl
gc.collect()
X0, d0 = C.X, C.d
base = list(range(X0.shape[1]))
for lab, mask in [('sin apostar antes del set 1', (d0.k >= 1)), ('solo antes de empezar', (d0.k == 0))]:
    C.X, C.d = X0[mask.values], d0[mask.values].reset_index(drop=True)
    summ(C.walk(base), lab); gc.collect()
C.X, C.d = X0, d0
p = pd.read_pickle('/home/claude/data/c1_picks.pkl').sort_values('t').reset_index(drop=True)
info = pickle.load(open('/home/claude/data/info.pkl', 'rb'))
F = {g: v['fin'] for g, v in info.items()}; end = {g: v['end'] for g, v in info.items()}; p['end'] = p.gid.map(end)
print('\nB) filtros sobre la azul (decididos antes de saber el resultado)')
def comp(s): return [tuple(map(int, x.split('-'))) for x in s.split(';')] if s else []
last = [comp(s)[-1] if s else None for s in p.sets]
openn = np.array([((p.t < t) & (p.end > t)).sum() for t in p.t])
opl = np.array([((p.t < r.t) & (p.end > r.t) & ((p.home == r.home) | (p.away == r.home) | (p.home == r.away) | (p.away == r.away))).sum() for r in p.itertuples()])
day = ((p.t - 11*3600000) // 86400000)
lost_today = np.array([(((p.end < r.t) & (day == day[r.Index]) & (p.y == 0)) & (p.home.isin([r.home, r.away]) | p.away.isin([r.home, r.away]))).sum() for r in p.itertuples()])
filt = {
 'no apostar antes de empezar (k0)': p.k > 0,
 'no tras set aplastado (dif>=6)': pd.Series([x is None or abs(x[0]-x[1]) < 6 for x in last]),
 'sin España': ~p.league.str.contains('España'),
 'sin Argentina': ~p.league.str.contains('Argentina'),
 'sin mujeres': ~p.league.str.contains('Mujeres'),
 'sin jugadores "Diego"': ~(p.home.str.startswith('Diego') | p.away.str.startswith('Diego')),
 'maximo 6 abiertas a la vez': pd.Series(openn < 6),
 'maximo 12 abiertas a la vez': pd.Series(openn < 12),
 'no repetir jugador con apuesta abierta': pd.Series(opl == 0),
 'no jugador que ya me hizo perder hoy': pd.Series(lost_today == 0),
 'solo cuota <=2.20': p.price <= 2.20,
 'sin Overs': p.side == 'under',
}
for lab, keep in filt.items():
    ctrl(p, keep.astype(bool).reset_index(drop=True), lab)
print('\nC) apuestas simultaneas: ¿se pierden juntas?')
b = p.assign(block=(p.t // 1800000))
obs = b.groupby('block').u.sum().var(); rng = np.random.default_rng(1)
sh = [b.assign(u=rng.permutation(b.u.values)).groupby('block').u.sum().var() for _ in range(500)]
print(f'   varianza por media hora real {obs:.2f} vs barajada {np.mean(sh):.2f} (p={np.mean(np.array(sh) >= obs):.2f})')
y = p.y.values; print(f'   gana tras ganar {y[1:][y[:-1]==1].mean()*100:.1f}% · tras perder {y[1:][y[:-1]==0].mean()*100:.1f}%')
print('\nD) salvavidas: segunda apuesta en el mismo partido cuando la primera va mal')
tr = ((C.d.wk >= '2026-W45') & (C.d.wk < '2026-W50')).values
def scored(wk):
    t = ((C.d.wk < wk) & (C.d.wk >= '2026-W45')).values
    m, mu, sd = C.fit(t, base, C.d.y.values); te = (C.d.wk == wk).values
    q = C.d[te].copy(); q['p'] = m.predict_proba((C.X[te]-mu)/sd)[:, 1]; return q
res = []
for wk in ['2026-W48', '2026-W49', '2026-W50']:
    q = scored(wk); pk = p[p.wk == wk]
    j = q.merge(pk[['gid', 'k', 'side', 'line', 'y', 'p']].rename(columns={'k': 'k1', 'side': 's1', 'line': 'l1', 'y': 'y1', 'p': 'p1'}), on='gid')
    j = j[j.k > j.k1]
    same = j[(j.side == j.s1) & (j.line == j.l1)][['gid', 'k', 'p']].rename(columns={'p': 'pnow'})
    j = j.merge(same, on=['gid', 'k'], how='left'); j['ev'] = j.p*j.price - 1
    for name, m in [('over tras un under que va mal', (j.s1 == 'under') & (j.side == 'over')),
                    ('under mas alto cuando el primero va mal', (j.s1 == 'under') & (j.side == 'under') & (j.line > j.l1))]:
        for bad, bm in [('mal', (j.pnow.fillna(0) < 0.35) & (j.line != j.l1)), ('mal y con valor', (j.pnow.fillna(0) < 0.35) & (j.ev >= 0.10))]:
            z = j[m & bm].sort_values(['gid', 'k', 'ev'], ascending=[True, True, False]).drop_duplicates('gid')
            res.append(z.assign(name=f'{name} ({bad})', wk=wk))
r = pd.concat(res); r['u'] = np.where(r.y == 1, r.price-1, -1)
for n, z in r.groupby('name'):
    print(f'   {n:52s} n={len(z):4d} gana={z.y.mean()*100:4.1f}% rend={z.u.mean()*100:+5.1f}% | ' + ' '.join(f'{w[-3:]} {a.u.mean()*100:+.1f}' for w, a in z.groupby('wk')))
print('\nE) ¿se anota mas frente a la linea que antes? (total real - centro de la casa antes de empezar, puntos)')
m = pd.read_pickle('/home/claude/data/market.pkl'); m = m[(m.k == 0) & ~m.league.str.contains('China|Super')].drop_duplicates('g')
m['fin'] = m.g.map(F); m = m[m.fin.notna()]; m['res'] = m.fin - m.centre
ts = pd.to_datetime(m.t - 10*3600000, unit='ms'); m['wk'] = ts.dt.strftime('%V'); m['mes'] = ts.dt.strftime('%m')
for k in ('mes', 'wk'):
    g = m.groupby(k).res.agg(['size', 'mean', 'sem']); print(g.round(2).T.to_string())
