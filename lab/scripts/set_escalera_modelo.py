"""¿Se pueden elegir los sets 'cortos' (Under de líneas bajas con cuota alta)? Walk-forward 60/40 cronológico.
Por cada (set, línea): características de la MISMA instantánea (ganador del set, escalera propia de la casa, línea central, nº de set, liga).
Modelo logístico P(total < línea); apuesta si p·cuota-1 >= tau. Entrada 'first' (primera instantánea abierta)."""
import pickle, collections, math, sys
import numpy as np
from sklearn.linear_model import LogisticRegression
rows = pickle.load(open('/home/claude/data/set_rows.pkl', 'rb'))
LINES = (15.5, 16.5, 17.5, 18.5)
def lad(snap):
    d = collections.defaultdict(dict)
    for g, t, p, c in snap[3]:
        if g == 4 and t in (9, 10) and p is not None: d[p][t] = c
    w = {t: c for g, t, p, c in snap[3] if g == 1}
    return d, w
leagues = collections.Counter(r[3] for r in rows); top = [l for l, _ in leagues.most_common(12)]
def feats(r, snap, line):
    d, w = lad(snap)
    if line not in d or 10 not in d[line] or 9 not in d[line] or 1 not in w or 3 not in w: return None
    cu = d[line][10]; co = d[line][9]
    pu = (1 / cu) / (1 / cu + 1 / co)
    pw = (1 / w[1]) / (1 / w[1] + 1 / w[3])
    cen = min(((p, v) for p, v in d.items() if 9 in v and 10 in v), key=lambda x: abs(x[1][9] - x[1][10]))[0]
    x = [math.log(pu / (1 - pu)), abs(math.log(pw / (1 - pw))), cen - 18.5, r[2], r[2] == 1, math.log(cu)]
    x += [r[3] == l for l in top]
    return x, cu
for line in LINES:
    X = []; y = []; pr = []
    for r in rows:
        o = feats(r, r[6], line)
        if o is None: continue
        X.append(o[0]); pr.append(o[1]); y.append(1 if r[4] + r[5] < line else 0)
    X = np.array(X, float); y = np.array(y); pr = np.array(pr); n = len(y); c = int(n * .6)
    m = LogisticRegression(C=1.0, max_iter=500).fit(X[:c], y[:c])
    p = m.predict_proba(X[c:])[:, 1]; yt = y[c:]; pt = pr[c:]
    ev = p * pt - 1
    base = (np.where(yt == 1, pt - 1, -1)).mean()
    print('línea U%.1f n=%d (prueba %d) acierto %.1f%% cuota %.2f ROI plano %+.1f%%' % (line, n, len(yt), 100 * yt.mean(), pt.mean(), 100 * base))
    for tau in (0.0, 0.05, 0.10, 0.20, 0.30):
        s = ev >= tau
        if s.sum() < 100: continue
        roi = np.where(yt[s] == 1, pt[s] - 1, -1)
        print('   EV>=%.2f: n=%d acierto %.1f%% cuota %.2f ROI %+.1f%% (±%.1f)' % (tau, s.sum(), 100 * yt[s].mean(), pt[s].mean(), 100 * roi.mean(), 100 * roi.std() / math.sqrt(s.sum())))
