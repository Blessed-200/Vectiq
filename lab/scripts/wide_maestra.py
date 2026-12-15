"""WIDE etapa B: une las piezas -> tabla maestra por partido (con resultado oficial) y audita el mercado TOTAL
por liga: ¿qué función del marcador (suma del marcador principal o suma de los parciales) deja EV de ambos lados ≈ -margen?"""
import glob, pickle, re, collections, math, sys
OUT = '/home/claude/data/wide_x'
res = {}; M = {}
for f in sorted(glob.glob(OUT + '/wide-*.pkl')):
    r, m = pickle.load(open(f, 'rb'))
    res.update(r)
    for i, v in m.items():
        if i not in M: M[i] = v
        else:
            a = M[i]
            if v['t0'] < a['t0']: a['first'] = v['first']; a['t0'] = v['t0']
            if v['t1'] > a['t1']: a['last'] = v['last']; a['t1'] = v['t1']
print('resultados', len(res), 'partidos con cuota previa', len(M), 'con ambos', len(set(res) & set(M)))
def parse(sc):
    m = re.match(r'\s*(\d+)\s*:\s*(\d+)\s*(?:\(([^)]*)\))?', sc or '')
    if not m: return None
    a, b = int(m[1]), int(m[2]); subs = []
    if m[3]:
        for s in m[3].split(';'):
            q = re.match(r'\s*(\d+)\s*:\s*(\d+)', s)
            if q: subs.append((int(q[1]), int(q[2])))
    return a, b, subs
rows = []
for i in set(res) & set(M):
    sp, ch, o1, o2, sc, ds = res[i]; p = parse(sc)
    if not p: continue
    rows.append((i, sp, ch, M[i], p))
print('con marcador legible', len(rows))
pickle.dump(rows, open(OUT + '/maestra.pkl', 'wb'))
def total_pairs(lad):
    d = collections.defaultdict(dict)
    for (g, t, p, c), in [((k[0], k[1], k[2], v),) for k, v in lad.items()]:
        if g in (17, 4) and t in (9, 10) and p is not None: d[(g, p)][t] = c
    return [(p, v[9], v[10]) for (g, p), v in d.items() if 9 in v and 10 in v]
def ev_both(pairs, fn):
    evo = evu = n = 0
    for p, co, cu in pairs:
        tot = fn
        if tot > p: wo, wu = co - 1, -1
        elif tot < p: wo, wu = -1, cu - 1
        else: wo = wu = 0
        evo += wo; evu += wu; n += 1
    return evo, evu, n
stat = collections.defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0, 0.0, 0.0])
for i, sp, ch, m, (a, b, subs) in rows:
    for key in ('last',):
        pr = total_pairs(m[key])
        if not pr: continue
        # elegir la línea más equilibrada (cuotas over/under más cercanas) = la 'central'
        p, co, cu = min(pr, key=lambda x: abs(x[1] - x[2]))
        f1 = a + b; f2 = sum(x + y for x, y in subs) if subs else None
        for name, tot in (('principal', f1), ('parciales', f2)):
            if tot is None: continue
            if tot > p: wo, wu = co - 1, -1
            elif tot < p: wo, wu = -1, cu - 1
            else: wo = wu = 0
            s = stat[(sp, ch, name)]; s[0] += 1; s[2] += wo; s[3] += wu; s[4] += tot - p
            s[5] += 1 / co + 1 / cu - 1  # margen
print('liga/deporte, función, N, EV over, EV under, sesgo(final-línea), margen medio')
out = []
for (sp, ch, name), s in stat.items():
    if s[0] >= 150: out.append((sp, ch, name, s[0], s[2] / s[0], s[3] / s[0], s[4] / s[0], s[5] / s[0]))
out.sort(key=lambda x: -x[3])
for r in out[:70]: print('%s | %s | %s | N=%d | over %+.3f | under %+.3f | sesgo %+.2f | margen %.3f' % r)
pickle.dump(out, open(OUT + '/auditoria_total.pkl', 'wb'))
