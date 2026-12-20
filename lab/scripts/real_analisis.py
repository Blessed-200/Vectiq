"""REAL etapa B: análisis de deportes reales con las escaleras a 480/120/12 min del inicio (real_m.pkl de real_extraer.py).
Ejecutar cuando haya >=14 días. Hoy: comprobaciones estructurales (cobertura, margen por mercado/ventana, movimiento apertura->cierre).
Con resultados: (1) CLV/calibración: log-loss de la prob. sin margen en 480/120/12 contra el resultado; (2) incoherencia ganador-hándicap (modelo normal con
sigma ajustada en el 60 % inicial); (3) error de nivel del total (final - línea central) por deporte; (4) ROI por celda deporte x mercado x lado con z y conteo de pruebas."""
import pickle, math, collections, sys
import numpy as np
M = pickle.load(open('/home/claude/data/real_m.pkl', 'rb'))
SPN = {1: 'Fútbol', 2: 'Hockey', 3: 'Baloncesto', 4: 'Tenis', 6: 'Voleibol', 7: 'Rugby', 8: 'Balonmano', 29: 'Voley playa', 66: 'Cricket', 67: 'Floorball'}
def pair(lad, g, t1, t2):
    """líneas P con ambas cuotas -> {P: (c1, c2)}; en hándicap (G3) T8 usa la línea opuesta (-P)"""
    d = collections.defaultdict(dict)
    for (G, T, P), c in lad.items():
        if G == g and T in (t1, t2): d[(-P if (g == 3 and T == t2 and P is not None) else P)][T] = c
    return {P: (v[t1], v[t2]) for P, v in d.items() if t1 in v and t2 in v}
def novig(c1, c2): a, b = 1 / c1, 1 / c2; return a / (a + b), a + b
rows = []
for gid, m in M.items():
    if not m['off']: continue
    rows.append((gid, m))
print('partidos con escalera:', len(rows), '| con resultado:', sum(1 for g, m in rows if 'res' in m))
print('\n== cobertura por deporte y ventana ==')
cov = collections.defaultdict(lambda: collections.Counter())
for g, m in rows:
    for o in m['off']: cov[m.get('sp')][o] += 1
for sp, c in sorted(cov.items()): print('  %-12s 480: %4d  120: %4d  12: %4d' % (SPN.get(sp, sp), c[480.0], c[120.0], c[12.0]))
print('\n== margen de la casa (suma de 1/cuota - 1) por mercado y ventana: mediana ==')
for name, (g, a, b) in (('ganador 2 vías (G1 sin empate / G38)', (1, 1, 3)), ('hándicap central', (3, 7, 8)), ('total central', (4, 9, 10))):
    out = []
    for sp in (1, 2, 3, 4, 6, 8):
        r = []
        for g_, m in rows:
            if m.get('sp') != sp: continue
            for o, (t, lad) in m['off'].items():
                if g == 1:
                    if (1, 2, None) in lad: continue          # hay empate -> 1X2, no se compara aquí
                    c1, c2 = lad.get((1, 1, None)) or lad.get((38, 401, None)), lad.get((1, 3, None)) or lad.get((38, 402, None))
                    if c1 and c2: r.append(1 / c1 + 1 / c2 - 1)
                else:
                    pr = pair(lad, g, a, b)
                    if pr: P = min(pr, key=lambda p: abs(pr[p][0] - pr[p][1])); r.append(1 / pr[P][0] + 1 / pr[P][1] - 1)
        out.append('%s %s (n=%d)' % (SPN[sp], ('%.1f%%' % (100 * np.median(r))) if r else '-', len(r)))
    print('  %-26s %s' % (name, ' | '.join(out)))
print('\n== movimiento apertura(480)->cierre(12) de la prob. del favorito del ganador (sin margen): |Δ| medio en pp ==')
for sp in (1, 2, 3, 4, 6, 8):
    d = []
    for g_, m in rows:
        if m.get('sp') != sp or 480.0 not in m['off'] or 12.0 not in m['off']: continue
        l0, l1 = m['off'][480.0][1], m['off'][12.0][1]
        k1, k3 = ((1, 1, None), (1, 3, None)) if (1, 1, None) in l0 else ((38, 401, None), (38, 402, None))
        if k1 in l0 and k3 in l0 and k1 in l1 and k3 in l1:
            p0 = novig(l0[k1], l0[k3])[0]; p1 = novig(l1[k1], l1[k3])[0]; d.append(100 * (p1 - p0))
    if d: print('  %-12s n=%3d  |Δ| medio %.2f pp  (media con signo %+.2f)' % (SPN[sp], len(d), np.mean(np.abs(d)), np.mean(d)))
res = [(g, m) for g, m in rows if 'res' in m]
if len(res) < 300:
    print('\n(Resultados insuficientes para CLV/incoherencia/error de nivel: %d; repetir con >=14 días)' % len(res)); sys.exit(0)
