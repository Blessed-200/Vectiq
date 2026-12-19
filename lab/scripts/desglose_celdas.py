"""Escaneo de celdas (liga x línea x lado) con ROI y z, 60/40 cronológico, contando TODAS las pruebas. Sets sin empezar."""
import sys, math, collections
import numpy as np
src = open('desglose_sets.py').read().split("LINES = (15.5")[0]
exec(src)
U.sort(key=lambda u: u['t'])
res = []
byl = collections.defaultdict(list)
for u in U: byl[u['lg']].append(u)
def pnl(sub, line, side):
    out = []
    for u in sub:
        if line not in u['imp']: continue
        imp = u['imp'][line]; cu = u['cu'][line]
        co = 1 / (1 - imp) / (1 / (1 / cu / 1) * 0 + 1) if False else None
        out.append((u, imp, cu))
    return out
# necesitamos la cuota Over: reconstruimos desde imp y cu: imp = (1/cu)/((1/cu)+(1/co)) -> 1/co = (1/cu)*(1-imp)/imp
def val(u, line, side):
    imp = u['imp'][line]; cu = u['cu'][line]; co = 1 / ((1 / cu) * (1 - imp) / imp)
    if side == 'U': return cu - 1 if u['tot'] < line else -1
    return co - 1 if u['tot'] > line else -1
tests = 0
for lg, sub in byl.items():
    if len(sub) < 1500: continue
    for line in (15.5, 16.5, 17.5, 18.5, 19.5):
        for side in ('U', 'O'):
            x = np.array([val(u, line, side) for u in sub if line in u['imp']])
            if len(x) < 800: continue
            c = int(len(x) * .6); tests += 1
            m1, m2, mt = x[:c].mean(), x[c:].mean(), x.mean(); se = x.std() / math.sqrt(len(x))
            res.append((mt / se, lg, line, side, len(x), m1, m2, mt, se))
res.sort(reverse=True)
print('pruebas contadas:', tests, '| máximo z esperado por azar ≈ %.1f' % math.sqrt(2 * math.log(tests)))
for z, lg, line, side, n, m1, m2, mt, se in res[:8]:
    print('z=%+.1f %-24s %s%.1f n=%5d  ROI 1ª parte %+5.1f%%  2ª parte %+5.1f%%  total %+5.1f%% ±%.1f' % (z, lg[:24], side, line, n, 100 * m1, 100 * m2, 100 * mt, 100 * se))
print('... y las peores 3 (sanidad: deben rondar -margen):')
for z, lg, line, side, n, m1, m2, mt, se in res[-3:]:
    print('z=%+.1f %-24s %s%.1f n=%5d  total %+5.1f%%' % (z, lg[:24], side, line, n, 100 * mt))
print('ROI medio de TODAS las celdas: %+.1f%%' % (100 * np.mean([r[7] for r in res])))
