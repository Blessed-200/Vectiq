"""MINERÍA DE BOLSILLOS (TT Masters, mercado total por set): ¿hay combinaciones de situación donde la probabilidad REAL supera
la que paga la casa? Universo (solo sets aún sin empezar, 0 puntos jugados): cada (set, línea x.5 de 15,5 a 20,5, lado) con la última instantánea abierta (justo antes de empezar el set).
Modelos comparados fuera de muestra (corte cronológico 50/20/30): (A) mercado crudo, (B) mercado recalibrado (solo precio, línea, lado),
(C) GBM con todo: escalera completa de la casa, ganador del set, nº de set, marcadores y márgenes de sets previos, marcador de sets, liga, hora.
Métrica: log-loss y ROI de apostar donde p_calibrada*cuota-1 >= tau, con IC. Calibración isotónica en el tramo 50-70 %."""
import pickle, collections, math, sys
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import log_loss, roc_auc_score
rows = pickle.load(open('/home/claude/data/set_rows.pkl', 'rb'))
import pandas as pd
pl = {}
_g = pickle.load(open('/home/claude/data/games.pkl', 'rb'))[1]
for gid, v in _g.items(): pl[gid] = (v[2], v[3])
_d = pickle.load(open('/home/claude/data/d.pkl', 'rb'))[['gid', 'home', 'away']].drop_duplicates('gid')
for gid, h, a in zip(_d.gid, _d.home, _d.away): pl.setdefault(gid, (h, a))
print('partidos con jugadores', sum(1 for r in rows if r[1] in pl), 'de', len(set(r[1] for r in rows)), file=sys.stderr)
byg = collections.defaultdict(dict)
for r in rows: byg[r[1]][r[2]] = r
LN = [15.5, 16.5, 17.5, 18.5, 19.5, 20.5]
leagues = collections.Counter(r[3] for r in rows); top = {l: i for i, (l, _) in enumerate(leagues.most_common(14))}
def lg(p): p = min(max(p, 1e-4), 1 - 1e-4); return math.log(p / (1 - p))
mstart = {g: min(v[7][0] for v in sets.values()) for g, sets in byg.items()}
order = sorted(byg, key=lambda g: mstart[g])
acc = collections.defaultdict(lambda: [0, 0.0, 0.0])      # jugador -> n sets, suma desviación (total - línea central), suma 'corto' (<=16)
def cen_line(r):
    d = collections.defaultdict(dict)
    for g, t, p, c in r[7][3]:
        if g == 4 and t in (9, 10) and p is not None: d[p][t] = c
    pr = [(p, v) for p, v in d.items() if 9 in v and 10 in v]
    return min(pr, key=lambda x: abs(x[1][9] - x[1][10]))[0] if pr else None
PF = {}      # (gid, k) -> features de jugadores calculadas con partidos ANTERIORES
for g in order:
    if g in pl:
        a, b = pl[g]
        for k, r in byg[g].items():
            fa, fb = acc[a], acc[b]
            def sh(x): return (x[1] / (x[0] + 20.0)) if x[0] >= 0 else 0.0     # desviación media encogida
            PF[(g, k)] = [sh(fa) + sh(fb), (fa[2] + 3) / (fa[0] + 20) + (fb[2] + 3) / (fb[0] + 20), fa[0] + fb[0], sh(fa) - sh(fb)]
        for k, r in byg[g].items():
            cl = cen_line(r)
            if cl is None: continue
            tot = r[4] + r[5]
            for p in (a, b):
                acc[p][0] += 1; acc[p][1] += tot - cl; acc[p][2] += (tot <= 16)
S = []   # set-level
for r in rows:
    d = collections.defaultdict(dict); w = {}
    for g, t, p, c in r[7][3]:
        if g == 4 and t in (9, 10) and p is not None: d[p][t] = c
        if g == 1: w[t] = c
    if 1 not in w or 3 not in w: continue
    lad = [lg((1 / d[l][10]) / (1 / d[l][10] + 1 / d[l][9])) if l in d and 9 in d[l] and 10 in d[l] else np.nan for l in LN]
    price = [(d[l].get(10, np.nan), d[l].get(9, np.nan)) if l in d else (np.nan, np.nan) for l in LN]
    k = r[2]; prev = [byg[r[1]][j] for j in range(1, k) if j in byg[r[1]]]
    if len(prev) < k - 1: continue
    tots = [p[4] + p[5] for p in prev]; mar = [abs(p[4] - p[5]) for p in prev]
    pw = (1 / w[1]) / (1 / w[1] + 1 / w[3])
    h1 = sum(1 for p in prev if p[4] > p[5]); h2 = len(prev) - h1
    fav_home = pw > .5; fav_won = sum(1 for p in prev if (p[4] > p[5]) == fav_home)
    inpl = r[7][1] - sum(tots)
    if inpl > 0: continue                    # SOLO instantáneas con el set sin empezar (ejecutables sin información de juego)
    pfe = PF.get((r[1], k))
    if pfe is None: continue
    hour = (r[7][0] // 3600000) % 24
    base = [lg(pw), abs(lg(pw)), k, np.mean(tots) if tots else np.nan, np.mean(mar) if mar else np.nan, tots[-1] if tots else np.nan,
            mar[-1] if mar else np.nan, sum(1 for t in tots if t <= 16), h1 - h2 if fav_home else h2 - h1, fav_won - (len(prev) - fav_won),
            top.get(r[3], 14), hour] + pfe + lad
    S.append((r[7][0], base, price, r[4] + r[5]))
S.sort(key=lambda x: x[0]); n = len(S); print('sets', n, file=sys.stderr)
import os
T0 = float(os.environ.get('T0', '0.7')); T1 = float(os.environ.get('T1', '1.0'))
c1, c2, c3 = int(n * (T0 - .2)), int(n * T0), int(n * T1)
X = []; y = []; pm = []; px = []; ln = []; sd = []; setidx = []
for i, (t, base, price, tot) in enumerate(S):
    for j, l in enumerate(LN):
        for side in (0, 1):             # 0 = under, 1 = over
            cu, co = price[j]
            c = cu if side == 0 else co
            if not (c == c) or not (cu == cu and co == co): continue
            imp = (1 / c) / (1 / cu + 1 / co)
            win = (tot < l) if side == 0 else (tot > l)
            X.append(base + [l, side, c, lg(imp), l - (base[12 + 3] if False else 18.5)]); y.append(int(win)); pm.append(imp); px.append(c); ln.append(l); sd.append(side); setidx.append(i)
X = np.array(X, float); y = np.array(y); pm = np.array(pm); px = np.array(px); ln = np.array(ln); sd = np.array(sd); setidx = np.array(setidx)
tr = setidx < c1; va = (setidx >= c1) & (setidx < c2); te = (setidx >= c2) & (setidx < c3)
print('filas', len(y), 'train', tr.sum(), 'valid', va.sum(), 'test', te.sum(), file=sys.stderr)
def report(name, p):
    # calibración isotónica en validación (monótona), luego prueba
    iso = IsotonicRegression(out_of_bounds='clip', y_min=1e-4, y_max=1 - 1e-4).fit(p[va], y[va]); q = iso.predict(p[te])
    ll = log_loss(y[te], np.clip(q, 1e-4, 1 - 1e-4)); auc = roc_auc_score(y[te], q)
    print('%-34s log-loss %.5f  AUC %.4f' % (name, ll, auc))
    ev = q * px[te] - 1; yt = y[te]; pt = px[te]
    for tau in (0.0, 0.05, 0.10, 0.20):
        s = ev >= tau
        if s.sum() < 200: continue
        pnl = np.where(yt[s] == 1, pt[s] - 1, -1.0)
        print('    EV>=%.2f  apuestas %6d  acierto %5.1f%%  cuota %.2f  ROI %+6.1f%%  (±%.1f)' % (tau, s.sum(), 100 * yt[s].mean(), pt[s].mean(), 100 * pnl.mean(), 100 * pnl.std() / math.sqrt(s.sum())))
    return q
print('prueba: %d filas; ROI de apostar TODO (plano): %+.1f%%' % (te.sum(), 100 * np.where(y[te] == 1, px[te] - 1, -1.0).mean()))
print('(A) mercado crudo: log-loss %.5f' % log_loss(y[te], np.clip(pm[te], 1e-4, 1 - 1e-4)))
report('(B) mercado recalibrado', pm)
# (B2) recalibración con precio+línea+lado (GBM pequeño)
mB = HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.08).fit(X[tr][:, [-5, -4, -3, -2]], y[tr])
pB = mB.predict_proba(X[:, [-5, -4, -3, -2]])[:, 1]
report('(B2) precio+línea+lado (GBM)', pB)
mC = HistGradientBoostingClassifier(max_depth=5, max_iter=300, learning_rate=0.06, l2_regularization=5.0, min_samples_leaf=400).fit(X[tr], y[tr])
pC = mC.predict_proba(X)[:, 1]
qC = report('(C) GBM con todo (minería)', pC)
# bolsillos: por línea/lado en la prueba con EV>=5 %
ev = qC * px[te] - 1; s = ev >= 0.05; yt = y[te]
print('--- (C) EV>=5 %% por línea / lado ---')
for l in LN:
    for side in (0, 1):
        m = s & (ln[te] == l) & (sd[te] == side)
        if m.sum() < 150: continue
        pnl = np.where(yt[m] == 1, px[te][m] - 1, -1.0)
        print('  %s%.1f  n=%5d  acierto %5.1f%% (modelo %5.1f%%)  cuota %.2f  ROI %+6.1f%% (±%.1f)' % ('U' if side == 0 else 'O', l, m.sum(), 100 * yt[m].mean(), 100 * qC[m].mean(), px[te][m].mean(), 100 * pnl.mean(), 100 * pnl.std() / math.sqrt(m.sum())))
pickle.dump((te, qC, y[te], px[te], ln[te], sd[te], setidx[te]), open('/home/claude/data/mineria_jug_test_%s.pkl' % os.environ.get('T0', '0.7'), 'wb'))
