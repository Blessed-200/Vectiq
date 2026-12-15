"""TT mercados prepartido aún no cribados: hándicap de puntos (G2 T7/T8) y ganador (G1) del partido. Liquidación con sets finales (11 raro: suma de puntos de los sets).
Convención hándicap: local cubre si (puntos_local + P7) > puntos_visit. 60/40 cronológico; sanidad (ROI medio ≈ -margen); BH por liga x lado."""
import pickle, collections, math
from math import erfc, sqrt
a, b = pickle.load(open('/home/claude/data/otros.pkl', 'rb'))
R = []
for gid, (t, lad, ch, o1, o2) in a.items():
    if gid not in b: continue
    sets = b[gid][1]   # b[gid] = (t, sets)
    if not sets: continue
    ph = sum(s['Value'].get('S1', 0) for s in sets); pa = sum(s['Value'].get('S2', 0) for s in sets)
    wh = sum(1 for s in sets if s['Value'].get('S1', 0) > s['Value'].get('S2', 0)); wa = sum(1 for s in sets if s['Value'].get('S2', 0) > s['Value'].get('S1', 0))
    if max(wh, wa) < 4: continue   # partido completo (mejor de 7)
    d = {}
    for g, tt, p, c, _ in lad: d[(g, tt, p)] = c
    hc = collections.defaultdict(dict)
    for (g, tt, p), c in d.items():
        if g == 2 and tt in (7, 8) and p is not None: hc[abs(p)][tt] = c
    pr = [(q, v[7], v[8]) for q, v in hc.items() if 7 in v and 8 in v]
    # P7 negativo = local favorito; recuperar P7 con signo
    hp = {}
    for (g, tt, p), c in d.items():
        if g == 2 and tt == 7 and p is not None: hp[abs(p)] = p
    c1, c3 = d.get((1, 1, None)), d.get((1, 3, None))
    R.append((t, ch, ph, pa, wh > wa, [(hp[q], c7, c8) for q, c7, c8 in pr if q in hp], c1, c3))
R.sort(key=lambda r: r[0]); print('partidos completos', len(R))
def z(v):
    if len(v) < 30: return 0, 0
    mu = sum(v) / len(v); sd = (sum((q - mu) ** 2 for q in v) / (len(v) - 1)) ** .5
    return mu, (mu / (sd / len(v) ** .5) if sd else 0)
by = collections.defaultdict(list)
for r in R: by[r[1]].append(r)
tests = []; pool = collections.defaultdict(list)
for ch, L in list(by.items()) + [('TODAS', R)]:
    if len(L) < 300: continue
    n = len(L); cut = int(n * .6)
    for name in ('hcp_local', 'hcp_visit', 'win_local', 'win_visit'):
        x = []
        for r in L:
            _, _, ph, pa, hw, hp, c1, c3 = r
            if name.startswith('hcp'):
                if not hp: x.append(None); continue
                p7, c7, c8 = min(hp, key=lambda q: abs(q[1] - q[2]))
                v = ph + p7 - pa
                if v == 0: x.append(0); continue
                loc = v > 0
                x.append(((c7 - 1) if loc else -1) if name == 'hcp_local' else ((c8 - 1) if not loc else -1))
            else:
                if not c1 or not c3: x.append(None); continue
                x.append(((c1 - 1) if hw else -1) if name == 'win_local' else ((c3 - 1) if not hw else -1))
        xx = [q for q in x if q is not None]
        if len(xx) < 300: continue
        k = int(len(xx) * .6); m1, z1 = z(xx[:k]); m2, z2 = z(xx[k:]); mt, zt = z(xx)
        tests.append((ch, name, len(xx), m1, z1, m2, z2, mt, zt))
for t in tests:
    if t[0] == 'TODAS': print('SANIDAD', t)
leg = [t for t in tests if t[0] != 'TODAS']
leg.sort(key=lambda t: -t[4]); print('pruebas por liga', len(leg))
pv = sorted([(erfc(t[4] / sqrt(2)) / 2, t) for t in leg]); m = len(pv)
print('BH 10 %% en descubrimiento:', len([1 for k, (p, t) in enumerate(pv, 1) if p <= .1 * k / m]))
for t in leg[:10]: print('%s | %s | N=%d | desc %+.3f z=%.1f | valid %+.3f z=%.1f | total %+.3f z=%.1f' % t)
