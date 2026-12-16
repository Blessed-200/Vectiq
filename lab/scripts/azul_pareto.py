import sys; sys.path.insert(0,'lab/scripts')
import numpy as np, pandas as pd
import azul_politica as A
def run(score, pmin, evmin, per_day):
    res = []
    for prev, wk in (('2026-W47', '2026-W48'), ('2026-W48', '2026-W49'), ('2026-W49', '2026-W50')):
        def fc(q, thr):
            c = q[(q[score] >= thr) & (q.p >= pmin) & (q.ev >= evmin)]
            return c.sort_values(['t','ev'],ascending=[True,False]).drop_duplicates('gid')
        lo, hi = -1.0, 1.5; q = A.S[prev]
        for _ in range(36):
            mid = (lo + hi) / 2
            if len(fc(q, mid)) / q.day.nunique() > per_day: lo = mid
            else: hi = mid
        p = fc(A.S[wk], hi); p['u'] = np.where(p.y == 1, p.price - 1, -1.0); res.append(p)
    a = pd.concat(res); w = a.groupby('wk').agg(hit=('y', 'mean'), roi=('u', 'mean'), n=('u', 'size')); dp = a.groupby('day').u.sum()
    return a, w, dp
print('política | n/día real | acierto | ROI | u/día | semanas acierto | racha perd | días+')
for score, pmin, evmin, nm in (('ev', 0, 0, 'EV puro'), ('ev', .54, 0, 'EV con p≥.54'), ('ev', .56, 0, 'EV con p≥.56'), ('ev', .58, 0, 'EV con p≥.58'), ('p', 0, .10, 'p puro (EV≥.10)'), ('p', 0, .05, 'p puro (EV≥.05)'), ('p', 0, .14, 'p (EV≥.14)')):
    for v in (135, 100):
        a, w, dp = run(score, pmin, evmin, v)
        print('%-18s %3d | %5.0f | %.1f%% | %+.1f%% | %+.1f | %s | %d | %d/%d' % (nm, v, len(a) / a.day.nunique(), 100 * a.y.mean(), 100 * a.u.mean(), a.u.sum() / a.day.nunique(), ' '.join('%.0f%%' % (100 * h) for h in w.hit), A.streak(a.sort_values('t').y.values), (dp > 0).sum(), len(dp)))
print('\n--- candidata: cruzar por probabilidad p, con el mismo suelo de EV que la azul actual (0.139) ---')
import azul_politica as A
for v in (150, 135, 120, 100):
    a, w, dp = run('p', 0, .139, v)
    blk = [a.sort_values('t').y.values[i:i + 20].mean() for i in range(0, len(a) - 19, 20)]
    print('%3d/día objetivo (%.0f reales): acierto %.1f%% ROI %+.1f%% u/día %+.1f | semanas acierto %s ROI %s | racha perd %d | peor bloque de 20: %.0f%% | días+ %d/%d | etapas %s' % (v, len(a) / a.day.nunique(), 100 * a.y.mean(), 100 * a.u.mean(), a.u.sum() / a.day.nunique(), ' '.join('%.0f%%' % (100 * h) for h in w.hit), ' '.join('%+.0f%%' % (100 * r) for r in w.roi), A.streak(a.sort_values('t').y.values), 100 * min(blk), (dp > 0).sum(), len(dp), a.k.value_counts().sort_index().to_dict()))
a, w, dp = run('ev', 0, 0, 150); print('referencia azul actual 150/día: acierto %.1f%% ROI %+.1f%% | semanas %s ROI %s' % (100 * a.y.mean(), 100 * a.u.mean(), ' '.join('%.0f%%' % (100 * h) for h in w.hit), ' '.join('%+.0f%%' % (100 * r) for r in w.roi)))
