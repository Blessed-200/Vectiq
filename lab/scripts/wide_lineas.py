"""WIDE D1: calibración por TODAS las líneas del total (no solo la central) en fútbol corto, bádminton y NBA 2K.
Cada línea con sus dos lados se des-vigea; se agrupa por probabilidad justa del lado y se compara frecuencia real vs justa.
Error estándar agrupado por día (el mismo partido aporta varias líneas correlacionadas)."""
import pickle, collections, math, sys, datetime
OUT = '/home/claude/data/wide_x'
rows = pickle.load(open(OUT + '/maestra.pkl', 'rb'))
TARGET = {1: 'Short Football', 16: 'Badminton', 91: 'NBA 2K'}
def ladder(lad):
    d = collections.defaultdict(dict)
    for (g, t, p), c in lad.items():
        if g in (17, 4) and t in (9, 10) and p is not None: d[p][t] = c
    return sorted((p, v[9], v[10]) for p, v in d.items() if 9 in v and 10 in v)
def fn_choice(L):
    best = None
    for fn in ('principal', 'parciales'):
        w = f = k = 0
        for a, b, subs, lad in L:
            tot = a + b if fn == 'principal' else (sum(x + y for x, y in subs) if subs else None)
            if tot is None: continue
            pr = ladder(lad)
            if not pr: continue
            p, co, cu = min(pr, key=lambda x: abs(x[1] - x[2]))
            if tot == p: continue
            f += (1 / co) / (1 / co + 1 / cu); w += tot > p; k += 1
        if k > 50:
            sc = abs(w / k - f / k)
            if best is None or sc < best[0]: best = (sc, fn)
    return best[1] if best else None
for sp, name in TARGET.items():
    byl = collections.defaultdict(list)
    for i, s, ch, m, (a, b, subs) in rows:
        if s != sp: continue
        byl[ch].append((a, b, subs, m['last'], m['S']))
    print('=====', name, 'partidos', sum(len(v) for v in byl.values()), 'ligas', len(byl))
    for ch, L in sorted(byl.items(), key=lambda kv: -len(kv[1]))[:6]:
        if len(L) < 150: continue
        fn = fn_choice([x[:4] for x in L])
        if not fn: continue
        recs = []  # (dia, p_justa_over, over_gana, c_over, c_under, nlineas, offset)
        for a, b, subs, lad, S in L:
            tot = a + b if fn == 'principal' else (sum(x + y for x, y in subs) if subs else None)
            if tot is None: continue
            pr = ladder(lad)
            if len(pr) < 1: continue
            cen = min(pr, key=lambda x: abs(x[1] - x[2]))[0]
            day = datetime.datetime.utcfromtimestamp(S).strftime('%m-%d')
            for p, co, cu in pr:
                if tot == p: continue
                q = (1 / co) / (1 / co + 1 / cu)
                recs.append((day, q, int(tot > p), co, cu, p - cen))
        if len(recs) < 300: continue
        print('--', ch, 'N partidos', len(L), 'N líneas', len(recs), 'fn', fn)
        # buckets por probabilidad justa del Over
        for lo, hi in ((0, .25), (.25, .4), (.4, .5), (.5, .6), (.6, .75), (.75, 1.01)):
            S_ = [r for r in recs if lo <= r[1] < hi]
            if len(S_) < 120: continue
            n = len(S_); fq = sum(r[1] for r in S_) / n; ob = sum(r[2] for r in S_) / n
            ro = sum((r[3] - 1) if r[2] else -1 for r in S_) / n; ru = sum((r[4] - 1) if not r[2] else -1 for r in S_) / n
            # error estándar agrupado por día para la diferencia
            dd = collections.defaultdict(list)
            for r in S_: dd[r[0]].append(r[2] - r[1])
            md = [sum(v) / len(v) for v in dd.values()]
            se = (sum((x - sum(md) / len(md)) ** 2 for x in md) / max(len(md) - 1, 1)) ** .5 / math.sqrt(len(md)) if len(md) > 2 else 9
            print('   P(over) justa %.2f-%.2f | n=%d | justa %.3f real %.3f dif %+.3f (±%.3f, %d días) | ROI over %+.3f under %+.3f' % (lo, hi, n, fq, ob, ob - fq, se, len(md), ro, ru))
