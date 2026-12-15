"""Train the player-total model through the live class, walk-forward check, and freeze it with its ratings seed."""
import pickle, json, sys, numpy as np, pandas as pd
sys.path.insert(0, 'src')
from vectiq.signals import jugador as J
from sklearn.linear_model import LogisticRegression
F, L = pickle.load(open('/home/claude/data/otros.pkl', 'rb'))
ev = []
for g, v in F.items():
    if 'China' in (v[2] or '') or 'Super' in (v[2] or ''): continue
    ev.append((v[0], 1, g))
    if g in L: ev.append((L[g][0] + 60000, 0, g))
ev.sort()
core = J.Core(); opened = {}; rows = []
for t, typ, g in ev:
    _, q, lg, h, a = F[g]
    if typ:
        lad = J.ladders((gg, 'over' if tt in (9, 11, 13) else 'under', P, C, B) for gg, tt, P, C, B in q)
        new = core.rows(t, lad, lg or '', h, a)
        opened[g] = ({pl: lad[gr][0][0] for pl, gr in ((1, 15), (2, 62)) if lad.get(gr)}, len(rows), len(rows) + len(new))
        rows += [dict(r, g=g, t=t, fin=None) for r in new]
        continue
    if g not in opened: continue
    lines, i, j = opened.pop(g)
    sets = [((p.get('Value') or {}).get('S1', 0), (p.get('Value') or {}).get('S2', 0)) for p in L[g][1]]
    if not (sum(max(x, y) >= 11 and abs(x - y) >= 2 for x, y in sets) == len(sets) and max(sum(x > y for x, y in sets), sum(y > x for x, y in sets)) >= 4): continue
    pts = (sum(x for x, y in sets), sum(y for x, y in sets))
    for r in rows[i:j]: r['fin'] = pts[r['pl'] - 1]
    core.update(lines, pts, h, a, t)
d = pd.DataFrame(rows); d = d[d.fin.notna() & (d.fin != d.line)].copy()
X = np.array(list(d.x)); y = np.where(d.side == 'under', d.fin < d.line, d.fin > d.line).astype(int); d['y'] = y
ts = pd.to_datetime(d.t - 10*3600000, unit='ms'); d['wk'] = ts.dt.strftime('%V').astype(int); d['day'] = ts.dt.strftime('%m-%d')
def fit(m):
    mu = X[m].mean(0); sd = X[m].std(0); sd[sd == 0] = 1
    return LogisticRegression(C=.3, max_iter=2000).fit((X[m]-mu)/sd, y[m]), mu, sd
def scored(wk, tr):
    m, mu, sd = fit(tr); te = (d.wk == wk).values
    q = d[te].copy(); q['ev'] = m.predict_proba((X[te]-mu)/sd)[:, 1]*q.price - 1; return q
def thr(q, quota=60):
    best = q.groupby('g').ev.max(); return float(best.quantile(max(0, 1 - quota*q.day.nunique()/len(best))))
out = []
for wk in (48, 49, 50):
    q = scored(wk, (d.wk < wk).values); c = q[q.ev >= thr(scored(wk-1, (d.wk < wk-1).values))]
    out.append(c.sort_values(['t', 'ev'], ascending=[True, False]).drop_duplicates('g'))
p = pd.concat(out); u = np.where(p.y == 1, p.price-1, -1)
print(f'paridad walk-forward: n={len(p)} gana={p.y.mean()*100:.1f} rend={u.mean()*100:+.1f}')
m, mu, sd = fit(np.ones(len(d), bool))
spec = dict(version='J1', mu=mu.tolist(), sd=sd.tolist(), coef=m.coef_[0].tolist(), intercept=float(m.intercept_[0]), threshold=thr(scored(50, np.ones(len(d), bool))))
J.MODEL_FILE.write_text(json.dumps(spec), encoding='utf-8')
J.MODEL_FILE.with_name('jugador_seed.json').write_text(json.dumps({k: [round(v[0], 4), round(v[1], 3), int(v[2])] for k, v in core.r.items()}, ensure_ascii=False), encoding='utf-8')
print('congelado, umbral', round(spec['threshold'], 3), 'jugadores', len(core.r)//2)
