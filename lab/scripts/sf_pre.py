"""FÚTBOL CORTO · modelo prepartido del TOTAL de goles con dispersión propia (COM-Poisson, ν>1 = más estrecho que Poisson).
Por liga: μ = a + b*línea_central + c*(q_central-0.5); ν libre. Ajuste en el 60 % cronológico, prueba en el 40 % restante.
Se evalúan TODAS las líneas medias (x.5) del cuadro final prepartido, ambos lados; una apuesta por partido (la de mayor EV si EV>umbral)."""
import sys, re, math, collections, datetime
import numpy as np
sys.path.insert(0, 'lab/scripts'); from sf_base import load
res, M = load()
K = np.arange(0, 61); LG = np.array([math.lgamma(k + 1) for k in K])
_C = {}
def pmf(mu, nu):
    key = (round(mu * 20) / 20, round(nu, 2))
    if key not in _C: _C[key] = _pmf(key[0], key[1])
    return _C[key]
def _pmf(mu, nu):
    # COM-Poisson con media aproximada mu: busca lam por bisección sobre log-lam
    lo, hi = -8.0, 8.0
    for _ in range(40):
        mid = (lo + hi) / 2; lw = K * mid - nu * LG; w = np.exp(lw - lw.max()); p = w / w.sum()
        if (p * K).sum() < mu: lo = mid
        else: hi = mid
    return p
def fin(sc):
    m = re.match(r'\s*(\d+):(\d+)', sc or ''); return (int(m[1]) + int(m[2])) if m else None
def pre_ladder(v):
    S = v['S']; last = None
    for s in v['snaps']:
        if S and s[0] / 1000 >= S: break
        if any(x[0] == 17 and not x[4] for x in s[5]): last = s
    return last
rows = []
for i, r in res.items():
    if i not in M: continue
    T = fin(r[3]); v = M[i]; s = pre_ladder(v)
    if T is None or s is None: continue
    d = collections.defaultdict(dict)
    for G, t, p, c, b in s[5]:
        if G == 17 and p is not None and t in (9, 10): d[p][t] = c
    pr = sorted((p, v9[9], v9[10]) for p, v9 in d.items() if 9 in v9 and 10 in v9)
    if len(pr) < 2: continue
    cen = min(pr, key=lambda x: abs(x[1] - x[2])); q = (1 / cen[1]) / (1 / cen[1] + 1 / cen[2])
    rows.append((v['S'], r[0], T, cen[0], q, pr))
rows.sort(key=lambda x: x[0]); print('partidos con total y cuadro prepartido', len(rows))
def nll(par, X, T):
    a, b, c, lnu = par; nu = math.exp(lnu); t = 0
    for (_, _, tot, p, q, _), in [(x,) for x in X]:
        mu = max(.3, a + b * p + c * (q - .5)); pm = pmf(mu, nu); t -= math.log(max(pm[min(tot, 60)], 1e-12))
    return t
byl = collections.defaultdict(list)
for r in rows: byl[r[1]].append(r)
NUS = [0.7, 0.85, 1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.5]; ALS = [-0.6, -0.4, -0.2, 0.0, 0.2, 0.4]
for le, L in sorted(byl.items(), key=lambda kv: -len(kv[1])):
    if len(L) < 250 or 'Subsoccer' in le: continue
    n = len(L); cut = int(n * .6); tr, te = L[:cut], L[cut:]
    def ll(al, nu, X): return sum(math.log(max(pmf(max(.3, x[3] + al), nu)[min(x[2], 60)], 1e-12)) for x in X)
    best = max(((ll(al, nu, tr), al, nu) for al in ALS for nu in NUS))
    _, al, nu = best; ll1 = max(ll(al_, 1.0, tr) for al_ in ALS)
    print('%-24s N=%d (%d train/%d test) ν=%.2f desvío medio de la línea %+.1f goles | logver. mejora vs Poisson (train) %+.1f, (test) %+.1f' % (le, n, len(tr), len(te), nu, al, best[0] - ll1, ll(al, nu, te) - max(ll(al_, 1.0, te) for al_ in ALS)))
    def bets(X, thr, nuu, ala):
        B = []
        for (S, _, tot, p, q, pr) in X:
            pm = pmf(max(.3, p + ala), nuu); cdf = np.cumsum(pm); best_ = None
            for line, co, cu in pr:
                if abs(line - round(line)) < 1e-9: continue
                k = int(math.floor(line)); pu = cdf[k]; po = 1 - pu
                for side, pw, cc in (('O', po, co), ('U', pu, cu)):
                    ev = pw * cc - 1
                    if best_ is None or ev > best_[0]: best_ = (ev, side, line, cc, (tot > line) if side == 'O' else (tot < line))
            if best_ and best_[0] > thr: B.append((S,) + best_)
        return B
    for nuu, ala, name in ((nu, al, 'modelo ν propia'), (1.0, al, 'Poisson ν=1')):
        for thr in (0.04, 0.08, 0.12):
            B = bets(te, thr, nuu, ala)
            if len(B) < 15: continue
            roi = np.mean([(x[4] - 1) if x[5] else -1 for x in B]); wr = np.mean([x[5] for x in B])
            print('    %-16s umbral %.2f: %3d ap. prueba, acierto %.0f%%, ROI %+.1f%%, Under %.0f%%' % (name, thr, len(B), 100 * wr, 100 * roi, 100 * np.mean([x[2] == 'U' for x in B])))
