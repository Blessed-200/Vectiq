"""Contraparte: si los sets largos persisten, ¿el OVER tras sets altos rinde? (misma muestra y universo; cuota Over reconstruida)."""
import sys, math
import numpy as np
src = open('desglose_sets.py').read().split("LINES = (15.5")[0]
exec(src)
def overroi(sub, l):
    v = []
    for u in sub:
        if l not in u['imp']: continue
        imp = u['imp'][l]; cu = u['cu'][l]; co = 1 / ((1 / cu) * (1 - imp) / imp)
        v.append(co - 1 if u['tot'] > l else -1)
    return (len(v), np.mean(v), np.std(v) / math.sqrt(len(v))) if len(v) > 150 else None
for name, f in (('todos los sets 2..7 (ref)', lambda u: u['k'] >= 2),
                ('sets previos todos >=22 (>=2 previos), set k>=3', lambda u: u['k'] >= 3 and all(t >= 22 for t in u['prev_tot'])),
                ('sets 1 y 2 >=22 -> sets 4..7', lambda u: u['k'] >= 4 and u['prev_tot'][0] >= 22 and u['prev_tot'][1] >= 22),
                ('sets 1 y 2 >=20 -> sets 4..7', lambda u: u['k'] >= 4 and u['prev_tot'][0] >= 20 and u['prev_tot'][1] >= 20),
                ('media previos >=21 (>=3 previos)', lambda u: len(u['prev_tot']) >= 3 and np.mean(u['prev_tot']) >= 21),
                ('media previos <=17 (>=3 previos)', lambda u: len(u['prev_tot']) >= 3 and np.mean(u['prev_tot']) <= 17)):
    sub = [u for u in U if f(u)]
    out = []
    for l in (17.5, 18.5, 19.5, 20.5):
        r = overroi(sub, l); out.append('O%.1f %s' % (l, ('n=%d ROI %+.1f%%±%.1f' % (r[0], 100 * r[1], 100 * r[2])) if r else '-'))
    print('%-48s n=%5d | %s' % (name, len(sub), ' | '.join(out)))
