"""WIDE etapa C1: criba ciega del TOTAL central por liga (función elegida por calibración de AMBOS lados, no por beneficio).
Descubrimiento = 60 % cronológico, validación = 40 %. BH sobre todas las pruebas (liga x lado)."""
import pickle, collections, math, sys
OUT = '/home/claude/data/wide_x'
rows = pickle.load(open(OUT + '/maestra.pkl', 'rb'))
def central(lad):
    d = collections.defaultdict(dict)
    for k, v in lad.items():
        g, t, p = k
        if g in (17, 4) and t in (9, 10) and p is not None: d[(g, p)][t] = v
    pr = [(p, v[9], v[10]) for (g, p), v in d.items() if 9 in v and 10 in v]
    return min(pr, key=lambda x: abs(x[1] - x[2])) if pr else None
by = collections.defaultdict(list)
for i, sp, ch, m, (a, b, subs) in rows:
    c = central(m['last'])
    if not c: continue
    p, co, cu = c
    fs = {'principal': a + b}
    if subs: fs['parciales'] = sum(x + y for x, y in subs)
    by[(sp, ch)].append((m['S'], p, co, cu, fs))
def ev(tot, p, co, cu):
    if tot > p: return co - 1, -1
    if tot < p: return -1, cu - 1
    return 0, 0
tests = []
for key, L in by.items():
    if len(L) < 300: continue
    L.sort(key=lambda x: x[0])
    # función: la mejor calibrada (frecuencia real vs probabilidad justa)
    best = None
    for fn in L[0][4].keys():
        if any(fn not in r[4] for r in L): continue
        # calibración sin margen: frecuencia real de Over vs probabilidad justa (empates excluidos). Gana la función más calibrada.
        w = f = k = 0
        for r in L:
            if r[4][fn] == r[1]: continue
            q = (1 / r[2]) / (1 / r[2] + 1 / r[3]); w += r[4][fn] > r[1]; f += q; k += 1
        sc = abs(w / k - f / k) if k else 9
        if best is None or sc < best[0]: best = (sc, fn)
    if best is None: continue
    fn = best[1]; n = len(L); cut = int(n * .6)
    for side in (0, 1):
        x = [ev(r[4][fn], r[1], r[2], r[3])[side] for r in L]
        def z(v):
            if len(v) < 30: return 0, 0
            mu = sum(v) / len(v); sd = (sum((q - mu) ** 2 for q in v) / (len(v) - 1)) ** .5
            return mu, mu / (sd / len(v) ** .5) if sd else 0
        m1, z1 = z(x[:cut]); m2, z2 = z(x[cut:]); mt, zt = z(x)
        tests.append((key, fn, 'over' if side == 0 else 'under', n, m1, z1, m2, z2, mt, zt))
tests.sort(key=lambda t: -t[5])
print('pruebas', len(tests))
# BH sobre descubrimiento
from math import erfc, sqrt
pv = sorted([(erfc(t[5] / sqrt(2)) / 2, t) for t in tests], key=lambda x: x[0])
m = len(pv); surv = [t for k, (p, t) in enumerate(pv, 1) if p <= 0.10 * k / m]
print('sobreviven BH(10%) en descubrimiento:', len(surv))
print('mejores 15 por z de descubrimiento (liga, fn, lado, N, ROI desc, z, ROI valid, z valid, ROI total):')
for t in tests[:15]: print('%s | %s | %s | N=%d | desc %+.3f z=%.1f | valid %+.3f z=%.1f | total %+.3f z=%.1f' % t)
print('nulo esperado del máximo z con %d pruebas ≈ %.1f' % (len(tests), math.sqrt(2 * math.log(len(tests)))))
pickle.dump(tests, open(OUT + '/criba_total.pkl', 'wb'))
