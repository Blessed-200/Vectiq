"""WIDE etapa C2: criba ciega de ganador, hándicap y totales por jugador/equipo por liga (cuota previa 'last', línea central).
Función de marcador (principal|parciales) elegida por calibración de la frecuencia real vs probabilidad justa. 60/40 cronológico, BH.
Convención hándicap: local gana si a+P7 > b ; visitante gana si b+P8 > a (None = 0)."""
import pickle, collections, math, sys
from math import erfc, sqrt
OUT = '/home/claude/data/wide_x'
rows = pickle.load(open(OUT + '/maestra.pkl', 'rb'))
def pairs(lad, kinds):
    """devuelve lista de (p, c_lado0, c_lado1) pares con misma línea"""
    out = []
    for (ga, gb, ta, tb, neg) in kinds:
        d = collections.defaultdict(dict)
        for (g, t, p), c in lad.items():
            if g in (ga, gb) and t in (ta, tb):
                key = (p if p is not None else 0.0)
                if neg and t == tb: key = -key
                d[key][t] = c
        out += [(k, v[ta], v[tb]) for k, v in d.items() if ta in v and tb in v]
    return out
KINDS = {  # nombre: (kinds, quién puntúa)
    'hcp': ([(2, 3, 7, 8, True)], 'hcp'),
    'tt_local': ([(15, 5, 11, 12, False)], 'a'),
    'tt_visit': ([(62, 6, 13, 14, False)], 'b'),
}
def central(pr): return min(pr, key=lambda x: abs(x[1] - x[2])) if pr else None
def outcome(kind, fn, a, b, p, c0, c1):
    """devuelve (win0, win1, push) donde 0 = over/local, 1 = under/visitante"""
    if kind == 'hcp':
        v = a + p - b
        return (1, 0, 0) if v > 0 else ((0, 1, 0) if v < 0 else (0, 0, 1))
    x = a if kind == 'tt_local' else b
    return (1, 0, 0) if x > p else ((0, 1, 0) if x < p else (0, 0, 1))
by = collections.defaultdict(list)
pool = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
for i, sp, ch, m, (a, b, subs) in rows:
    # ganador (G1)
    L = m['last']; g1 = {t: c for (g, t, p), c in L.items() if g == 1}
    if 1 in g1 and 3 in g1:
        w = 1 if a > b else (3 if b > a else 2)
        by[(sp, ch, 'win')].append((m['S'], g1, w))
    for kind, (ks, who) in KINDS.items():
        c = central(pairs(L, ks))
        if not c: continue
        p, c0, c1 = c
        fs = {'principal': (a, b)}
        if subs: fs['parciales'] = (sum(x for x, y in subs), sum(y for x, y in subs))
        by[(sp, ch, kind)].append((m['S'], p, c0, c1, fs))
def z(v):
    if len(v) < 30: return 0, 0
    mu = sum(v) / len(v); sd = (sum((q - mu) ** 2 for q in v) / (len(v) - 1)) ** .5
    return mu, (mu / (sd / len(v) ** .5) if sd else 0)
tests = []; pooled = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
for key, L in by.items():
    if len(L) < 300: continue
    L.sort(key=lambda x: x[0]); n = len(L); cut = int(n * .6); sp, ch, kind = key
    if kind == 'win':
        for t, name in ((1, 'local'), (2, 'empate'), (3, 'visit')):
            if any(t not in r[1] for r in L): continue
            x = [(r[1][t] - 1) if r[2] == t else -1 for r in L]
            m1, z1 = z(x[:cut]); m2, z2 = z(x[cut:]); mt, zt = z(x)
            tests.append((sp, ch, kind, 'principal', name, n, m1, z1, m2, z2, mt, zt))
            pooled[(kind, name)][0] += len(x); pooled[(kind, name)][1] += sum(x)
        continue
    best = None
    for fn in L[0][4]:
        if any(fn not in r[4] for r in L): continue
        w = f = k = 0
        for r in L:
            _, _, p, c0, c1, fs = (r[0], 0, r[1], r[2], r[3], r[4])
            ww = outcome(kind, fn, fs[fn][0], fs[fn][1], p, c0, c1)
            if ww[2]: continue
            q = (1 / c0) / (1 / c0 + 1 / c1); w += ww[0]; f += q; k += 1
        sc = abs(w / k - f / k) if k else 9
        if best is None or sc < best[0]: best = (sc, fn)
    if best is None: continue
    fn = best[1]
    for side in (0, 1):
        x = []
        for r in L:
            ww = outcome(kind, fn, r[4][fn][0], r[4][fn][1], r[1], r[2], r[3])
            c = r[2] if side == 0 else r[3]
            x.append(0 if ww[2] else (c - 1 if ww[side] else -1))
        m1, z1 = z(x[:cut]); m2, z2 = z(x[cut:]); mt, zt = z(x)
        nm = ('local/over', 'visit/under')[side]
        tests.append((sp, ch, kind, fn, nm, n, m1, z1, m2, z2, mt, zt))
        pooled[(kind, nm)][0] += len(x); pooled[(kind, nm)][1] += sum(x)
        pooled[(kind, 'calib_' + fn)][0] += 1; pooled[(kind, 'calib_' + fn)][1] += best[0]
print('SANIDAD (ROI medio por mercado/lado, todas las ligas; esperado ≈ -margen 4–8 %):')
for k, v in sorted(pooled.items()):
    if not str(k[1]).startswith('calib'): print(' ', k, 'N=%d ROI %+.3f' % (v[0], v[1] / v[0]))
tests.sort(key=lambda t: -t[7])
print('pruebas', len(tests))
pv = sorted([(erfc(t[7] / sqrt(2)) / 2, t) for t in tests], key=lambda x: x[0]); m = len(pv)
surv = [t for k, (p, t) in enumerate(pv, 1) if p <= 0.10 * k / m]
print('sobreviven BH(10 %) en descubrimiento:', len(surv))
print('top 20 (deporte, liga, mercado, fn, lado, N, desc, z, valid, z, total, z):')
for t in tests[:20]: print('%s | %s | %s | %s | %s | N=%d | %+.3f z=%.1f | %+.3f z=%.1f | %+.3f z=%.1f' % t)
print('nulo esperado del máximo z ≈ %.1f' % math.sqrt(2 * math.log(len(tests))))
pickle.dump(tests, open(OUT + '/criba2.pkl', 'wb'))
