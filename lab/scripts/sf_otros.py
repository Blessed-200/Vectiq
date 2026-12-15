"""FÚTBOL CORTO · resto de mercados prepartido: 1X2, doble oportunidad (G8), hándicap (G2), total local (G15 T11/12) y total visitante (G62 T13/14).
Última cuota prepartido, línea central; resultado oficial. 60/40 cronológico + BH."""
import sys, re, math, collections
from math import erfc, sqrt
sys.path.insert(0, 'lab/scripts'); from sf_base import load
res, M = load()
def fin(sc):
    m = re.match(r'\s*(\d+):(\d+)', sc or ''); return (int(m[1]), int(m[2])) if m else None
def pre(v):
    last = None
    for s in v['snaps']:
        if v['S'] and s[0] / 1000 >= v['S']: break
        if any(not x[4] for x in s[5]): last = s
    return last
R = []
for i, r in res.items():
    if i not in M: continue
    f = fin(r[3]); s = pre(M[i])
    if not f or not s: continue
    d = {}
    for G, t, p, c, b in s[5]:
        if not b: d[(G, t, p)] = c
    R.append((M[i]['S'], r[0], f[0], f[1], d))
R.sort(key=lambda x: x[0]); print('partidos', len(R))
def central(d, G, ta, tb, sign=False):
    x = collections.defaultdict(dict)
    for (g, t, p), c in d.items():
        if g == G and t in (ta, tb):
            k = (p if p is not None else 0.0)
            if sign and t == tb: k = -k
            x[k][t] = c
    pr = [(k, v[ta], v[tb]) for k, v in x.items() if ta in v and tb in v]
    return min(pr, key=lambda q: abs(q[1] - q[2])) if pr else None
def z(v):
    if len(v) < 30: return 0, 0
    mu = sum(v) / len(v); sd = (sum((q - mu) ** 2 for q in v) / (len(v) - 1)) ** .5
    return mu, (mu / (sd / len(v) ** .5) if sd else 0)
SEL = {}
def add(name, fn): SEL[name] = fn
def get1(d, t): return d.get((1, t, None))
add('1X2_local', lambda d, a, b: (get1(d, 1), a > b)); add('1X2_empate', lambda d, a, b: (get1(d, 2), a == b)); add('1X2_visit', lambda d, a, b: (get1(d, 3), a < b))
add('DC_1X', lambda d, a, b: (d.get((8, 4, None)), a >= b)); add('DC_12', lambda d, a, b: (d.get((8, 5, None)), a != b)); add('DC_X2', lambda d, a, b: (d.get((8, 6, None)), a <= b))
def hcp(side):
    def f(d, a, b):
        c = central(d, 2, 7, 8, True)
        if not c: return (None, None)
        p, c7, c8 = c; v = a + p - b
        if v == 0: return (1.0, None)  # empuje
        return ((c7, v > 0) if side == 0 else (c8, v < 0))
    return f
add('HCP_local', hcp(0)); add('HCP_visit', hcp(1))
def tt(G, ta, tb, who, side):
    def f(d, a, b):
        c = central(d, G, ta, tb)
        if not c: return (None, None)
        p, co, cu = c; x = a if who == 0 else b
        if x == p: return (1.0, None)
        return ((co, x > p) if side == 0 else (cu, x < p))
    return f
add('TT_local_over', tt(15, 11, 12, 0, 0)); add('TT_local_under', tt(15, 11, 12, 0, 1)); add('TT_visit_over', tt(62, 13, 14, 1, 0)); add('TT_visit_under', tt(62, 13, 14, 1, 1))
by = collections.defaultdict(list)
for x in R: by[x[1]].append(x); by['TODAS'].append(x)
tests = []
for le, L in by.items():
    if len(L) < 250 or 'Subsoccer' in le: continue
    for name, fn in SEL.items():
        xs = []
        for _, _, a, b, d in L:
            c, w = fn(d, a, b)
            if c is None: continue
            xs.append(0 if w is None else ((c - 1) if w else -1))
        if len(xs) < 250: continue
        k = int(len(xs) * .6); m1, z1 = z(xs[:k]); m2, z2 = z(xs[k:]); mt, zt = z(xs)
        tests.append((le, name, len(xs), m1, z1, m2, z2, mt, zt))
for t in tests:
    if t[0] == 'TODAS': print('SANIDAD %-15s N=%d ROI %+.3f' % (t[1], t[2], t[7]))
leg = [t for t in tests if t[0] != 'TODAS']; leg.sort(key=lambda t: -t[4]); m = len(leg)
pv = sorted([(erfc(t[4] / sqrt(2)) / 2, t) for t in leg]); print('pruebas', m, 'BH10 desc:', len([1 for k, (p, t) in enumerate(pv, 1) if p <= .1 * k / m]), 'nulo máx z ≈ %.1f' % math.sqrt(2 * math.log(m)))
for t in leg[:12]: print('%-22s %-15s N=%d | desc %+.3f z=%.1f | valid %+.3f z=%.1f | total %+.3f z=%.1f' % t)
print('--- ESTABILIDAD por tercios cronológicos (todas las ligas salvo Subsoccer), sesgo hacia pocos goles / empates ---')
L = [x for x in R if 'Subsoccer' not in x[1]]
for name in ('1X2_empate', 'TT_local_under', 'TT_visit_under', '1X2_local', '1X2_visit'):
    xs = []
    for _, le, a, b, d in L:
        c, w = SEL[name](d, a, b)
        if c is None: continue
        xs.append(0 if w is None else ((c - 1) if w else -1))
    n = len(xs); out = []
    for k in range(3):
        v = xs[k * n // 3:(k + 1) * n // 3]; mu, zz = z(v); out.append('%+.1f%% (n=%d, z=%.1f)' % (100 * mu, len(v), zz))
    print('%-16s' % name, ' | '.join(out))
