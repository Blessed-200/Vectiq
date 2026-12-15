"""FÚTBOL CORTO · mercado TOTAL EN VIVO: por liga x tramo de reloj, línea central abierta en la primera instantánea del tramo.
Liquidación con el resultado oficial. Sanidad (ROI medio ≈ -margen), 60/40 cronológico, BH. Se usa solo el último estado conocido antes de cada tramo (sin mirar adelante)."""
import sys, re, math, collections, datetime
import numpy as np
from math import erfc, sqrt
sys.path.insert(0, 'lab/scripts'); from sf_base import load
res, M = load()
def fin(sc):
    m = re.match(r'\s*(\d+):(\d+)', sc or ''); return (int(m[1]) + int(m[2])) if m else None
endTS = collections.defaultdict(list)
for i, r in res.items():
    if i in M:
        ts = [s[1] for s in M[i]['snaps'] if s[1] is not None]
        if ts: endTS[r[0]].append(max(ts))
END = {le: float(np.median(v)) for le, v in endTS.items() if len(v) > 30}
NB = 6
rec = []
for i, r in res.items():
    if i not in M or r[0] not in END: continue
    T = fin(r[3])
    if T is None: continue
    v = M[i]; seen = set()
    for s in v['snaps']:
        ts = s[1]
        if ts is None or s[0] / 1000 < (v['S'] or 0): continue
        b = min(NB - 1, int(NB * ts / END[r[0]]))
        if b in seen or b < 0: continue
        d = collections.defaultdict(dict)
        for G, t, p, c, bl in s[5]:
            if G == 17 and not bl and p is not None and t in (9, 10) and abs(p - round(p)) > 1e-9: d[p][t] = c
        pr = [(p, x[9], x[10]) for p, x in d.items() if 9 in x and 10 in x]
        if not pr: continue
        seen.add(b); p, co, cu = min(pr, key=lambda x: abs(x[1] - x[2]))
        rec.append((v['S'], r[0], b, p, co, cu, T, s[3] + s[4], datetime.datetime.fromtimestamp(v['S'], datetime.UTC).strftime('%m-%d')))
print('observaciones', len(rec), 'partidos', len({(x[0], x[1]) for x in rec}))
def z(v):
    if len(v) < 30: return 0, 0
    mu = sum(v) / len(v); sd = (sum((q - mu) ** 2 for q in v) / (len(v) - 1)) ** .5
    return mu, (mu / (sd / len(v) ** .5) if sd else 0)
grp = collections.defaultdict(list)
for x in sorted(rec): grp[(x[1], x[2])].append(x); grp[('TODAS', x[2])].append(x)
tests = []
for (le, b), L in grp.items():
    if len(L) < 200: continue
    n = len(L); c = int(n * .6)
    for side in (0, 1):
        xs = []
        for (_, _, _, p, co, cu, T, g, day) in L:
            xs.append(0 if T == p else ((co - 1 if T > p else -1) if side == 0 else (cu - 1 if T < p else -1)))
        m1, z1 = z(xs[:c]); m2, z2 = z(xs[c:]); mt, zt = z(xs)
        tests.append((le, b, 'over' if side == 0 else 'under', n, m1, z1, m2, z2, mt, zt))
for t in tests:
    if t[0] == 'TODAS': print('SANIDAD tramo%d %s N=%d | ROI desc %+.3f valid %+.3f total %+.3f z=%.1f' % (t[1], t[2], t[3], t[4], t[6], t[8], t[9]))
leg = [t for t in tests if t[0] != 'TODAS']; leg.sort(key=lambda t: -t[5])
pv = sorted([(erfc(t[5] / sqrt(2)) / 2, t) for t in leg]); m = len(pv)
print('pruebas', m, '| BH10 desc:', len([1 for k, (p, t) in enumerate(pv, 1) if p <= .1 * k / m]), '| nulo máx z ≈ %.1f' % math.sqrt(2 * math.log(m)))
for t in leg[:12]: print('%-22s tramo%d %-5s N=%d | desc %+.3f z=%.1f | valid %+.3f z=%.1f | total %+.3f z=%.1f' % t)
