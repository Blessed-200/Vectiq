"""Criba ciega de los mercados POR SET de TT: total de puntos del set (G4 T9/T10), ganador del set (G1). Línea central.
Entrada = primera instantánea abierta ('first') y última abierta ('last'). Liquidación con el marcador del set en la cinta (solo partidos completos, FS>=4).
Sin elegir por beneficio: sanidad = ROI medio de ambos lados ≈ -margen; 60/40 cronológico; BH por (liga, set, lado)."""
import pickle, collections, math
from math import erfc, sqrt
S = pickle.load(open('/home/claude/data/sets_mkt.pkl', 'rb'))
F, L = pickle.load(open('/home/claude/data/otros.pkl', 'rb'))
rows = []
for (gid, k), (lg, f, l) in S.items():
    if gid not in L: continue
    ps = {p['Key']: p['Value'] for p in L[gid][1]}
    if k not in ps: continue
    a, b = ps[k].get('S1', 0), ps[k].get('S2', 0)
    if max(a, b) < 11: continue
    rows.append((f[0], gid, k, lg, a, b, f, l))
rows.sort(); print('sets con mercado y marcador', len(rows))
def pair(snap):
    d = collections.defaultdict(dict)
    for g, t, p, c in snap[3]:
        if g == 4 and t in (9, 10) and p is not None: d[p][t] = c
    pr = [(p, v[9], v[10]) for p, v in d.items() if 9 in v and 10 in v]
    return min(pr, key=lambda x: abs(x[1] - x[2])) if pr else None
def win(snap):
    d = {t: c for g, t, p, c in snap[3] if g == 1}
    return (d.get(1), d.get(3)) if 1 in d and 3 in d else None
def z(v):
    if len(v) < 30: return 0, 0
    mu = sum(v) / len(v); sd = (sum((q - mu) ** 2 for q in v) / (len(v) - 1)) ** .5
    return mu, (mu / (sd / len(v) ** .5) if sd else 0)
tests = []; san = collections.defaultdict(list)
for which, idx in (('first', 6), ('last', 7)):
    grp = collections.defaultdict(list)
    for r in rows:
        grp[(r[3], r[2], which)].append(r); grp[('TODAS', r[2], which)].append(r); grp[('TODAS', 0, which)].append(r)
    for (lg, k, w), Lr in grp.items():
        Lr.sort()
        for mk in ('total', 'ganador'):
            xs = {0: [], 1: []}
            for r in Lr:
                snap = r[idx]; a, b = r[4], r[5]
                if mk == 'total':
                    q = pair(snap)
                    if not q: continue
                    p, co, cu = q; tot = a + b
                    xs[0].append(0 if tot == p else (co - 1 if tot > p else -1)); xs[1].append(0 if tot == p else (cu - 1 if tot < p else -1))
                else:
                    q = win(snap)
                    if not q: continue
                    xs[0].append(q[0] - 1 if a > b else -1); xs[1].append(q[1] - 1 if b > a else -1)
            n = len(xs[0])
            if n < 300: continue
            for side in (0, 1):
                x = xs[side]; c = int(n * .6); m1, z1 = z(x[:c]); m2, z2 = z(x[c:]); mt, zt = z(x)
                nm = (('over', 'under') if mk == 'total' else ('local', 'visit'))[side]
                tests.append((lg, k, w, mk, nm, n, m1, z1, m2, z2, mt, zt))
for t in tests:
    if t[0] == 'TODAS' and t[1] == 0: print('SANIDAD', t[2:])
leg = [t for t in tests if t[0] != 'TODAS' and t[1] != 0]
leg.sort(key=lambda t: -t[7]); print('pruebas liga x set x lado', len(leg))
pv = sorted([(erfc(t[7] / sqrt(2)) / 2, t) for t in leg]); m = len(pv)
print('BH 10%% descubrimiento:', len([1 for i, (p, t) in enumerate(pv, 1) if p <= .1 * i / m]), '| nulo máx z ≈ %.1f' % math.sqrt(2 * math.log(m)))
for t in leg[:12]: print('%s | set%d | %s | %s | %s | N=%d | desc %+.3f z=%.1f | valid %+.3f z=%.1f | total %+.3f z=%.1f' % t)
print('--- por número de set, todas las ligas (sin BH, descriptivo) ---')
for t in sorted([t for t in tests if t[0] == 'TODAS' and t[1] != 0], key=lambda t: (t[2], t[3], t[1], t[4])):
    print('%s set%d %s %s N=%d | desc %+.3f z=%.1f | valid %+.3f z=%.1f | total %+.3f z=%.1f' % (t[2], t[1], t[3], t[4], t[5], t[6], t[7], t[8], t[9], t[10], t[11]))
