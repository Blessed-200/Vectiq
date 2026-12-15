"""Freeze SELECTA using the live module's own feature code; check it matches the research bench and report walk-forward."""
import pickle, sys, json, numpy as np, pandas as pd
sys.path.insert(0, 'src'); sys.path.insert(0, 'lab/scripts')
from vectiq.signals import selecta as SL
exec(open('lab/scripts/micro_modelo.py').read().split("\nVAR = {")[0])     # same data, same signals
def vec(rows):
    out = np.zeros((len(rows), NM), dtype=np.float32)
    for n, (g, t, side, line) in enumerate(zip(rows.gid.values, rows.t.values, rows.side.values, rows.line.values)):
        if g not in S: continue
        conv = lambda x: (x[1], x[2], x[3], x[4], x[5])
        day = (t - 11*3600000)//86400000; played = 0; rest = []; form = []
        for nm in names.get(g, ()):
            prev = [h for h in hist.get(nm, []) if h[0] < t and h[2] != g and (h[0]-11*3600000)//86400000 == day]
            played += len(prev); form += [h[1] for h in prev if h[1] is not None]
            if prev: rest.append((t-prev[-1][0])/60000)
        out[n] = SL.vector(side, line, t, conv(at(g, t)), conv(at(g, t-60000)), conv(S[g][0]), played, min(rest) if rest else 600, sum(form)/(len(form)+2))
    return out
V, NV = vec(d), vec(nd)
print('paridad de señales con el banco:', f'{np.mean(np.isclose(V, Mx, atol=1e-4))*100:.2f}%')
Z, NZ = np.hstack([A, V]), np.hstack([NA, NV])
tr = ((d.wk < '2026-W50') & (d.wk >= '2026-W47')).values
def lg(mask, X_, y_):
    mu = X_[mask].mean(0); sd = X_[mask].std(0); sd[sd == 0] = 1
    m = LogisticRegression(C=0.1, max_iter=2000).fit((X_[mask]-mu)/sd, y_[mask]); return m, mu, sd
m, mu, sd = lg(tr, Z, y)
q = d[d.wk == '2026-W50'][['gid', 't', 'day', 'price']].copy(); q['p'] = m.predict_proba((Z[(d.wk == '2026-W50').values]-mu)/sd)[:, 1]
best = (q.p*q.price-1).groupby(q.gid).max(); thr = float(best.quantile(max(0, 1-50*q.day.nunique()/len(best))))
allZ = np.vstack([Z, NZ]); ally = np.concatenate([y, nd.y.values]); mask = np.concatenate([(d.wk >= '2026-W47').values, np.ones(len(nd), bool)])
m, mu, sd = lg(mask, allZ, ally)
PAR, theta = pickle.load(open(D + 'pp_par.pkl', 'rb')); sig, x = PAR[51]
SL.MODEL_FILE.write_text(json.dumps(dict(version='S1', pp=dict(sigma=float(sig), b_house=float(x[0]), b_hist=float(x[1]), tau=float(np.exp(x[2]))),
    mu=mu.tolist(), sd=sd.tolist(), coef=m.coef_[0].tolist(), intercept=float(m.intercept_[0]), threshold=thr)), encoding='utf-8')
SL.MODEL_FILE.with_name('selecta_seed.json').write_text(json.dumps({k: round(float(v), 4) for k, v in theta.items()}, ensure_ascii=False), encoding='utf-8')
M = SL.Model.load(); 
PM = M.points
print('congelado, umbral', round(thr, 3), 'jugadores', len(theta))
