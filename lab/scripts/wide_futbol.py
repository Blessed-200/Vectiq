"""WIDE D2: fútbol (deporte 1) — Under del total en la línea CENTRAL por liga, ROI y calibración, con error estándar por día.
Objetivo: ¿el sesgo 'la casa infla el total de goles' es de los formatos cortos/virtuales y consistente entre ligas?"""
import pickle, collections, math, datetime
rows = pickle.load(open('/home/claude/data/wide_x/maestra.pkl', 'rb'))
def central(lad):
    d = collections.defaultdict(dict)
    for (g, t, p), c in lad.items():
        if g in (17, 4) and t in (9, 10) and p is not None: d[p][t] = c
    pr = [(p, v[9], v[10]) for p, v in d.items() if 9 in v and 10 in v]
    return min(pr, key=lambda x: abs(x[1] - x[2])) if pr else None
by = collections.defaultdict(list)
for i, sp, ch, m, (a, b, subs) in rows:
    if sp != 1: continue
    c = central(m['last'])
    if not c: continue
    p, co, cu = c; tot = a + b
    if tot == p: continue
    day = datetime.datetime.fromtimestamp(m['S'], datetime.UTC).strftime('%m-%d')
    by[ch].append((day, int(tot > p), (1 / co) / (1 / co + 1 / cu), co, cu, p, tot))
def stats(L):
    n = len(L); under = [(cu - 1) if not o else -1 for _, o, q, co, cu, p, t in L]
    dif = sum(o - q for _, o, q, *_ in L) / n
    dd = collections.defaultdict(list)
    for r, x in zip(L, under): dd[r[0]].append(x)
    md = [sum(v) / len(v) for v in dd.values()]
    mu = sum(under) / n
    se = (sum((x - sum(md) / len(md)) ** 2 for x in md) / max(len(md) - 1, 1)) ** .5 / math.sqrt(len(md)) if len(md) > 2 else 9
    return n, dif, mu, se, sum(1 for x in under if x > 0) / n, sum(r[6] - r[5] for r in L) / n
print('liga | N | real-justa(Over) | ROI Under | ±(día) | %Under | goles-línea')
big = [(ch, L) for ch, L in by.items() if len(L) >= 100]
for ch, L in sorted(big, key=lambda kv: -len(kv[1])):
    n, dif, mu, se, wr, bias = stats(L); print('%-40s %4d %+.3f %+.3f ±%.3f %.2f %+.2f' % (ch[:40], n, dif, mu, se, wr, bias))
allL = [r for ch, L in big for r in L]; print('TODAS(≥100):', '%d %+.3f %+.3f ±%.3f %.2f %+.2f' % stats(allL))
virt = [r for ch, L in big if any(s in ch for s in ('5x5', '4х4', '4x4', '2x2', 'Short', 'LFL', 'MLS+', 'Liga', 'Cyber', 'Fut', 'Volta', '3x3', '6x6', '7x7')) for r in L]
print('formatos cortos/virtuales (por nombre):', '%d %+.3f %+.3f ±%.3f %.2f %+.2f' % stats(virt))
