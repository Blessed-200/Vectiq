"""Igual que set_escalera_modelo.py pero con la ÚLTIMA instantánea abierta del set k (justo antes de empezar, mercado cerrado en juego)
y con lo ocurrido en los sets anteriores del mismo partido (marcadores y su duración) como características. Walk-forward 60/40."""
import pickle, collections, math
import numpy as np
from sklearn.linear_model import LogisticRegression
rows = pickle.load(open('/home/claude/data/set_rows.pkl', 'rb'))
byg = collections.defaultdict(dict)
for r in rows: byg[r[1]][r[2]] = r
# ¿la última instantánea del set k llega después de terminar el k-1?
d = []
for g, s in byg.items():
    for k in s:
        if k - 1 in s: d.append((s[k][7][0] - s[k - 1][7][0]) / 1000)
d = np.array(d); print('t_last(k)-t_last(k-1): mediana %.0f s, p10 %.0f, p90 %.0f, <0: %.1f%%' % (np.median(d), np.percentile(d, 10), np.percentile(d, 90), 100 * (d < 0).mean()))
LINES = (15.5, 16.5, 17.5, 18.5)
leagues = collections.Counter(r[3] for r in rows); top = [l for l, _ in leagues.most_common(12)]
def lad(snap):
    d = collections.defaultdict(dict)
    for g, t, p, c in snap[3]:
        if g == 4 and t in (9, 10) and p is not None: d[p][t] = c
    w = {t: c for g, t, p, c in snap[3] if g == 1}
    return d, w
def feats(r, line):
    d, w = lad(r[7]); k = r[2]
    if line not in d or 10 not in d[line] or 9 not in d[line] or 1 not in w or 3 not in w: return None
    cu, co = d[line][10], d[line][9]
    pu = (1 / cu) / (1 / cu + 1 / co); pw = (1 / w[1]) / (1 / w[1] + 1 / w[3])
    cen = min(((p, v) for p, v in d.items() if 9 in v and 10 in v), key=lambda x: abs(x[1][9] - x[1][10]))[0]
    prev = [byg[r[1]][j] for j in range(1, k) if j in byg[r[1]]]
    if k > 1 and len(prev) < k - 1: return None
    tots = [p[4] + p[5] for p in prev]; mar = [abs(p[4] - p[5]) for p in prev]
    x = [math.log(pu / (1 - pu)), abs(math.log(pw / (1 - pw))), cen - 18.5, k, math.log(cu),
         np.mean(tots) - 18.8 if tots else 0, np.mean(mar) - 5 if mar else 0, (tots[-1] - 18.8) if tots else 0, (mar[-1] - 5) if mar else 0,
         sum(1 for t in tots if t <= 16), len(tots)]
    x += [r[3] == l for l in top]
    return x, cu
for line in LINES:
    X = []; y = []; pr = []
    for r in rows:
        o = feats(r, line)
        if o is None: continue
        X.append(o[0]); pr.append(o[1]); y.append(1 if r[4] + r[5] < line else 0)
    X = np.array(X, float); y = np.array(y); pr = np.array(pr); n = len(y); c = int(n * .6)
    mu, sd = X[:c].mean(0), X[:c].std(0) + 1e-9
    m = LogisticRegression(C=1.0, max_iter=1000).fit((X[:c] - mu) / sd, y[:c])
    p = m.predict_proba((X[c:] - mu) / sd)[:, 1]; yt = y[c:]; pt = pr[c:]; ev = p * pt - 1
    base = np.where(yt == 1, pt - 1, -1).mean()
    print('línea U%.1f n=%d (prueba %d) acierto %.1f%% cuota %.2f ROI plano %+.1f%%' % (line, n, len(yt), 100 * yt.mean(), pt.mean(), 100 * base))
    for tau in (0.0, 0.05, 0.10, 0.20, 0.30):
        s = ev >= tau
        if s.sum() < 100: continue
        roi = np.where(yt[s] == 1, pt[s] - 1, -1)
        print('   EV>=%.2f: n=%d acierto %.1f%% cuota %.2f ROI %+.1f%% (±%.1f)' % (tau, s.sum(), 100 * yt[s].mean(), pt[s].mean(), 100 * roi.mean(), 100 * roi.std() / math.sqrt(s.sum())))
