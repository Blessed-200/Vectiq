"""AZUL: ¿ranking por EV o por probabilidad? Política de selección (primera fila del partido que cruza el umbral).
Umbral fijado con la semana previa para un volumen/día objetivo. Se mide en W48, W49 y W50 (cada semana entrenada solo con las anteriores)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, 'src')
from sklearn.linear_model import LogisticRegression
D = '/home/claude/data/'
X = np.load(D + 'X.npy'); d = pd.read_pickle(D + 'd.pkl'); y = d.y.values
def fit(mask):
    mu = X[mask].mean(0); sd = X[mask].std(0, ddof=1); sd[sd == 0] = 1
    return LogisticRegression(C=0.3, max_iter=3000).fit((X[mask] - mu) / sd, y[mask]), mu, sd
S = {}
for wk in ['2026-W47', '2026-W48', '2026-W49', '2026-W50']:
    tr = ((d.wk < wk) & (d.wk >= '2026-W45')).values; te = (d.wk == wk).values
    m, mu, sd = fit(tr); q = d[te].copy(); q['p'] = m.predict_proba((X[te] - mu) / sd)[:, 1]; q['ev'] = q.p * q.price - 1; S[wk] = q
def first_cross(q, score, thr, extra=None):
    c = q[(q[score] >= thr) & (q.ev >= (extra if extra is not None else -9))]
    return c.sort_values(['t','ev'],ascending=[True,False]).drop_duplicates('gid')
def thr_for(q, score, per_day, extra=None):
    lo, hi = -1.0, 1.5
    for _ in range(40):
        mid = (lo + hi) / 2; n = len(first_cross(q, score, mid, extra)) / q.day.nunique()
        if n > per_day: lo = mid
        else: hi = mid
    return hi
def streak(v):
    m = c = 0
    for a in v:
        c = c + 1 if a == 0 else 0; m = max(m, c)
    return m
def show(name, pol, per_day):
    res = []
    for prev, wk in (('2026-W47', '2026-W48'), ('2026-W48', '2026-W49'), ('2026-W49', '2026-W50')):
        score, extra = pol; th = thr_for(S[prev], score, per_day, extra); p = first_cross(S[wk], score, th, extra)
        p['u'] = np.where(p.y == 1, p.price - 1, -1.0); res.append(p)
    a = pd.concat(res); w = a.groupby('wk').agg(n=('u', 'size'), hit=('y', 'mean'), roi=('u', 'mean'))
    dp = a.groupby('day').u.sum()
    print('%-30s %3d/día | acierto %.1f%% ROI %+.1f%% | semanas %s | racha perd. %d | días+ %d/%d | etapas %s' % (name, per_day, 100 * a.y.mean(), 100 * a.u.mean(), ' '.join('%.0f%%/%+.0f' % (100 * r.hit, 100 * r.roi) for r in w.itertuples()), streak(a.sort_values('t').y.values), (dp > 0).sum(), len(dp), a.k.value_counts().sort_index().to_dict()))
    return a
if __name__ == '__main__':
    for v in (135, 100, 60, 36):
        show('EV (actual)', ('ev', None), v)
        show('probabilidad p (EV>0.10)', ('p', 0.10), v)
        print()
