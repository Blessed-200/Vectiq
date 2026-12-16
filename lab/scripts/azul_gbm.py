"""¿Un modelo no lineal (gradient boosting) sobre las mismas 35 variables da más puntería (mismo método de selección p-primero)?"""
import sys; sys.path.insert(0,'lab/scripts')
import numpy as np, pandas as pd
import azul_politica as A
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, log_loss
X, d, y = A.X, A.d, A.y
G = {}
for wk in ['2026-W47', '2026-W48', '2026-W49', '2026-W50']:
    tr = ((d.wk < wk) & (d.wk >= '2026-W45')).values; te = (d.wk == wk).values
    m = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=250, l2_regularization=5.0, min_samples_leaf=400, random_state=0).fit(X[tr], y[tr])
    q = d[te].copy(); q['p'] = m.predict_proba(X[te])[:, 1]; q['ev'] = q.p * q.price - 1; G[wk] = q
    L = A.S[wk]; print(wk, 'AUC lineal %.4f GBM %.4f | logloss lineal %.4f GBM %.4f' % (roc_auc_score(y[te], L.p), roc_auc_score(y[te], q.p), log_loss(y[te], L.p), log_loss(y[te], q.p)), flush=True)
def run(S, per_day, evmin=.139):
    res = []
    for prev, wk in (('2026-W47', '2026-W48'), ('2026-W48', '2026-W49'), ('2026-W49', '2026-W50')):
        def fc(q, thr): return q[(q.p >= thr) & (q.ev >= evmin)].sort_values('t').drop_duplicates('gid')
        lo, hi = 0.3, 0.9; q = S[prev]
        for _ in range(30):
            mid = (lo + hi) / 2
            if len(fc(q, mid)) / q.day.nunique() > per_day: lo = mid
            else: hi = mid
        p = fc(S[wk], hi); p['u'] = np.where(p.y == 1, p.price - 1, -1.0); res.append(p)
    a = pd.concat(res); w = a.groupby('wk').agg(hit=('y', 'mean'), roi=('u', 'mean'))
    return a, w
for v in (150, 120, 100):
    for nm, S in (('lineal', A.S), ('GBM', G)):
        a, w = run(S, v); print('%-7s %3d/día (%.0f): acierto %.1f%% ROI %+.1f%% u/día %+.1f | semanas %s %s | racha %d' % (nm, v, len(a) / a.day.nunique(), 100 * a.y.mean(), 100 * a.u.mean(), a.u.sum() / a.day.nunique(), ' '.join('%.0f%%' % (100 * h) for h in w.hit), ' '.join('%+.0f%%' % (100 * r) for r in w.roi), A.streak(a.sort_values('t').y.values)))
