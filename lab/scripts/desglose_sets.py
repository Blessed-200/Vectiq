"""DESGLOSE DESCRIPTIVO por set (TT Masters), SIN modelo: ¿cómo terminan realmente los sets y qué paga la casa?
Universo: sets sin empezar (0 puntos jugados en la última instantánea abierta). Por nº de set, liga y línea: frecuencia real de terminar
por debajo, probabilidad implícita (sin margen) y brecha en puntos porcentuales con error estándar. Luego dependencia entre sets del mismo
partido, forma reciente del jugador, nivel/diferencia de los jugadores y hora. Medida común: brecha = real - implícita (Under)."""
import pickle, collections, math, sys
import numpy as np
rows = pickle.load(open('/home/claude/data/set_rows.pkl', 'rb'))
pl = {}
for gid, v in pickle.load(open('/home/claude/data/games.pkl', 'rb'))[1].items(): pl[gid] = (v[2], v[3])
import pandas as pd
_d = pickle.load(open('/home/claude/data/d.pkl', 'rb'))[['gid', 'home', 'away']].drop_duplicates('gid')
for gid, h, a in zip(_d.gid, _d.home, _d.away): pl.setdefault(gid, (h, a))
byg = collections.defaultdict(dict)
for r in rows: byg[r[1]][r[2]] = r
def lad(r):
    d = collections.defaultdict(dict); w = {}
    for g, t, p, c in r[7][3]:
        if g == 4 and t in (9, 10) and p is not None: d[p][t] = c
        if g == 1: w[t] = c
    return d, w
U = []      # un registro por set ejecutable
for r in rows:
    k = r[2]; prev = [byg[r[1]][j] for j in range(1, k) if j in byg[r[1]]]
    if len(prev) < k - 1: continue
    if r[7][1] - sum(p[4] + p[5] for p in prev) > 0: continue
    d, w = lad(r)
    pr = [(p, v) for p, v in d.items() if 9 in v and 10 in v and p % 1 == .5]
    if not pr: continue
    cen = min(pr, key=lambda x: abs(x[1][9] - x[1][10]))[0]
    imp = {p: (1 / v[10]) / (1 / v[10] + 1 / v[9]) for p, v in pr}
    pu = {p: v[10] for p, v in pr}
    pw = ((1 / w[1]) / (1 / w[1] + 1 / w[3])) if 1 in w and 3 in w else np.nan
    U.append(dict(t=r[0], gid=r[1], k=k, lg=r[3], tot=r[4] + r[5], mar=abs(r[4] - r[5]), cen=cen, imp=imp, cu=pu, pw=pw,
                  prev_tot=[p[4] + p[5] for p in prev], prev_mar=[abs(p[4] - p[5]) for p in prev]))
print('sets ejecutables', len(U), file=sys.stderr)
LINES = (15.5, 16.5, 17.5, 18.5, 19.5)
def cell(sub, line):
    ys = []; ps = []; roi = []
    for u in sub:
        if line in u['imp']:
            y = u['tot'] < line; ys.append(y); ps.append(u['imp'][line]); roi.append(u['cu'][line] - 1 if y else -1)
    n = len(ys)
    if n < 300: return None
    ys = np.array(ys, float); ps = np.array(ps)
    gap = ys.mean() - ps.mean(); se = math.sqrt((ys * (1 - ys)).mean() / n) if False else math.sqrt(ys.mean() * (1 - ys.mean()) / n)
    return n, ys.mean(), ps.mean(), gap, se, np.mean(roi)
print('\n=== 1) POR Nº DE SET: real vs casa (Under de cada línea). brecha en pp (real - implícita) ===')
print('set |  n   | ' + ' | '.join('U%.1f real/casa/brecha' % l for l in LINES) + ' | media pts | sd')
for k in range(1, 8):
    sub = [u for u in U if u['k'] == k]
    if len(sub) < 300: continue
    cells = []
    for l in LINES:
        c = cell(sub, l)
        cells.append('%4.1f/%4.1f/%+4.1f' % (100 * c[1], 100 * c[2], 100 * c[3]) if c else '    -    ')
    ts = np.array([u['tot'] for u in sub])
    print(' %d | %5d | %s | %.2f | %.2f' % (k, len(sub), ' | '.join(cells), ts.mean(), ts.std()))
print('\n=== 2) POR LIGA (todos los sets): brecha en pp del Under y ROI plano de U17.5 / U18.5 ===')
byl = collections.defaultdict(list)
for u in U: byl[u['lg']].append(u)
for lg, sub in sorted(byl.items(), key=lambda x: -len(x[1]))[:14]:
    o = []
    for l in LINES:
        c = cell(sub, l); o.append('%+5.1f±%.1f' % (100 * c[3], 100 * c[4]) if c else '   -   ')
    c17 = cell(sub, 17.5); c18 = cell(sub, 18.5)
    print('%-26s n=%6d | brechas U15.5..U19.5: %s | ROI U17.5 %s U18.5 %s' % (lg[:26], len(sub), ' '.join(o), ('%+.1f%%' % (100 * c17[5])) if c17 else '-', ('%+.1f%%' % (100 * c18[5])) if c18 else '-'))
print('\n=== 3) DEPENDENCIA ENTRE SETS del mismo partido: tras un set corto (<=16) / largo (>=22) ===')
for tag, f in (('set previo corto (<=16)', lambda u: u['prev_tot'] and u['prev_tot'][-1] <= 16), ('set previo largo (>=22)', lambda u: u['prev_tot'] and u['prev_tot'][-1] >= 22), ('set previo normal', lambda u: u['prev_tot'] and 16 < u['prev_tot'][-1] < 22), ('dos previos cortos', lambda u: len(u['prev_tot']) >= 2 and u['prev_tot'][-1] <= 16 and u['prev_tot'][-2] <= 16)):
    sub = [u for u in U if f(u)]
    cs = [cell(sub, l) for l in LINES]
    print('%-26s n=%6d | brecha pp: %s' % (tag, len(sub), ' '.join(('%+5.1f±%.1f' % (100 * c[3], 100 * c[4])) if c else '   -   ' for c in cs)))
x = [(u['prev_tot'][-1], u['tot']) for u in U if u['prev_tot']]
print('correlación total del set previo vs actual: %.3f (n=%d)' % (np.corrcoef(np.array(x).T)[0, 1], len(x)))
# residuo contra la línea central de la casa (sin efecto de nivel por set)
res = np.array([u['tot'] - u['cen'] for u in U if u['prev_tot']]); rp = np.array([u['prev_tot'][-1] - u['cen'] for u in U if u['prev_tot']])
print('correlación de residuos (total-línea central) set previo vs actual: %.3f' % np.corrcoef(rp, res)[0, 1])
print('\n=== 4) DIFERENCIA DE NIVEL (precio del ganador del set): favorito claro vs parejo ===')
for lo, hi in ((0.5, 0.55), (0.55, 0.62), (0.62, 0.7), (0.7, 0.8), (0.8, 1.01)):
    sub = [u for u in U if u['pw'] == u['pw'] and lo <= max(u['pw'], 1 - u['pw']) < hi]
    cs = [cell(sub, l) for l in LINES]
    ts = np.array([u['tot'] for u in sub]) if sub else np.array([0.])
    print('fav %.2f-%.2f n=%6d media pts %.2f | brecha pp: %s' % (lo, hi, len(sub), ts.mean(), ' '.join(('%+5.1f±%.1f' % (100 * c[3], 100 * c[4])) if c else '   -   ' for c in cs)))
print('\n=== 5) FORMA RECIENTE: jugador que perdió su partido anterior / ganó, set 1 del partido (residuo de puntos vs línea central de la casa, en pts) ===')
last = {}; hist = collections.defaultdict(list)       # jugador -> [(t_partido, resultado 1/0, sets_ganados - perdidos, total puntos medio por set)]
order = sorted(byg, key=lambda g: min(v[0] for v in byg[g].values()))
resid = []
for g in order:
    if g not in pl: continue
    a, b = pl[g]; sets = byg[g]
    if len(sets) < 4: continue
    wins = sum(1 for s in sets.values() if s[4] > s[5]); ow = wins * 2 > len(sets)
    r1 = [u for u in U if False]
    u1 = None
    for u in U[:0]: pass
    t0 = min(v[0] for v in sets.values())
    for p, won in ((a, ow), (b, not ow)):
        hist[p].append((t0, 1 if won else 0, np.mean([s[4] + s[5] for s in sets.values()])))
# nivel del jugador = tasa de victorias previas; forma = resultado último partido
Ug = {(u['gid'], u['k']): u for u in U}
rowsF = []
seen = collections.defaultdict(list)
for g in order:
    if g not in pl: continue
    a, b = pl[g]; sets = byg[g]
    u = Ug.get((g, 1))
    if u is not None:
        fa, fb = seen[a], seen[b]
        if len(fa) >= 3 and len(fb) >= 3:
            rowsF.append((u['tot'] - u['cen'], fa[-1][0], fb[-1][0], np.mean([x[0] for x in fa]), np.mean([x[0] for x in fb]), np.mean([x[1] for x in fa]) + np.mean([x[1] for x in fb]), abs(np.mean([x[0] for x in fa]) - np.mean([x[0] for x in fb])), u['tot'], u['k'], u['imp'].get(16.5, np.nan), u['imp'].get(17.5, np.nan)))
    if len(sets) >= 4:
        ow = sum(1 for s in sets.values() if s[4] > s[5]) * 2 > len(sets)
        mp = np.mean([s[4] + s[5] for s in sets.values()])
        seen[a].append((1 if ow else 0, mp)); seen[b].append((0 if ow else 1, mp))
F = np.array(rowsF, float); print('sets 1 con historial de ambos jugadores:', len(F))
def line_(name, m):
    x = F[m, 0]; 
    print('  %-44s n=%6d  residuo medio %+.2f pts ± %.2f' % (name, m.sum(), x.mean(), x.std() / math.sqrt(m.sum())))
line_('ambos vienen de GANAR su partido anterior', (F[:, 1] == 1) & (F[:, 2] == 1))
line_('ambos vienen de PERDER su partido anterior', (F[:, 1] == 0) & (F[:, 2] == 0))
line_('uno ganó y otro perdió', F[:, 1] != F[:, 2])
line_('ambos de nivel alto (tasa victorias >=0.55 ambos)', (F[:, 3] >= .55) & (F[:, 4] >= .55))
line_('ambos de nivel bajo (<=0.45 ambos)', (F[:, 3] <= .45) & (F[:, 4] <= .45))
line_('un fuerte (>=0.58) y un débil (<=0.42)', ((F[:, 3] >= .58) & (F[:, 4] <= .42)) | ((F[:, 4] >= .58) & (F[:, 3] <= .42)))
line_('promedio de puntos por set de ambos < 18', (F[:, 5] < 36))
line_('promedio de puntos por set de ambos > 20', (F[:, 5] > 40))
print('(residuo>0 = el set 1 terminó MÁS largo que la línea central de la casa; <0 = más corto)')
print('\n=== 6) HORA (Cuba = UTC-5) y día de la semana: residuo medio de puntos del set vs línea central ===')
H = collections.defaultdict(list)
for u in U: H[int((u['t'] // 3600000 - 5) % 24)].append(u['tot'] - u['cen'])
print(' '.join('%02dh:%+.2f' % (h, np.mean(v)) for h, v in sorted(H.items())))
print('error estándar típico por hora ≈ %.2f' % np.mean([np.std(v) / math.sqrt(len(v)) for v in H.values()]))
