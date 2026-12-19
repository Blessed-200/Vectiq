"""Escalera de líneas del total del set (TT Masters): ¿las líneas bajas (15,5 / 16,5 ... con cuota alta) están bien preciadas?
Para cada línea y cada lado: cuota media, frecuencia real, cuota justa implícita y ROI. Entrada 'first'/'last'. Sets completos (>=11 y dif>=2)."""
import pickle, collections, math, sys
S = pickle.load(open('/home/claude/data/sets_mkt.pkl', 'rb'))
F, L = pickle.load(open('/home/claude/data/otros.pkl', 'rb'))
rows = []
for (gid, k), (lg, f, l) in S.items():
    if gid not in L: continue
    ps = {p['Key']: p['Value'] for p in L[gid][1]}
    if k not in ps: continue
    a, b = ps[k].get('S1', 0), ps[k].get('S2', 0)
    if max(a, b) < 11 or abs(a - b) < 2: continue
    rows.append((f[0], gid, k, lg, a, b, f, l))
rows.sort(); print('sets', len(rows), file=sys.stderr)
pickle.dump(rows, open('/home/claude/data/set_rows.pkl', 'wb'))
def ladder(snap):
    d = collections.defaultdict(dict)
    for g, t, p, c in snap[3]:
        if g == 4 and t in (9, 10) and p is not None: d[p][t] = c
    return d
for which, idx in (('first', 6), ('last', 7)):
    st = collections.defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0])   # (line, side) -> n, wins, sum price, sum pnl, ...
    for r in rows:
        tot = r[4] + r[5]
        for p, v in ladder(r[idx]).items():
            if 9 in v:   # over
                s = st[(p, 'O')]; s[0] += 1; s[2] += v[9]
                if tot > p: s[1] += 1; s[3] += v[9] - 1
                else: s[3] -= 1
            if 10 in v:
                s = st[(p, 'U')]; s[0] += 1; s[2] += v[10]
                if tot < p: s[1] += 1; s[3] += v[10] - 1
                else: s[3] -= 1
    print('==', which, ' línea lado | n | cuota media | acierto real | acierto justo (1/cuota) | ROI')
    for (p, side), s in sorted(st.items()):
        if s[0] < 300 or side != 'U' or p > 20.5: continue
        print('%5.1f %s | %6d | %.2f | %5.1f%% | %5.1f%% | %+5.1f%%' % (p, side, s[0], s[2] / s[0], 100 * s[1] / s[0], 100 * s[0] / s[2], 100 * s[3] / s[0]))
