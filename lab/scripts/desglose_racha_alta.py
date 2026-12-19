"""Hipótesis del dueño: tras sets ALTOS (>=19, >=20 = 11-9, >=22 = deuce) ¿el siguiente set termina más corto (U17.5/U18.5/U15.5)?
Escenarios: set1 alto -> set2; sets 1 y 2 altos -> set3 (y >=4); 'aún no hubo un set corto (todos los previos >=19)' -> k=2..6.
Medida: frecuencia real vs implícita (pp) y ROI del Under a la cuota real de ese set (sets sin empezar). Se cuentan todas las pruebas."""
import sys, math, collections
import numpy as np
src = open('desglose_sets.py').read().split("LINES = (15.5")[0]
exec(src)
LN = (15.5, 16.5, 17.5, 18.5)
def stats(sub):
    out = []
    for l in LN:
        v = [(u['cu'][l] - 1 if u['tot'] < l else -1) for u in sub if l in u['cu']]
        ys = [u['tot'] < l for u in sub if l in u['cu']]; im = [u['imp'][l] for u in sub if l in u['imp']]
        if len(v) < 150: out.append(None); continue
        out.append((len(v), np.mean(ys) - np.mean(im), np.mean(v), np.std(v) / math.sqrt(len(v))))
    return out
def show(name, sub):
    st = stats(sub)
    print('%-52s n=%6d | ' % (name, len(sub)) + ' | '.join(('U%.1f brecha %+4.1fpp ROI %+6.1f%%±%.1f' % (l, 100 * s[1], 100 * s[2], 100 * s[3])) if s else 'U%.1f   -   ' % l for l, s in zip(LN, st)))
base = [u for u in U if u['k'] >= 2]
show('REFERENCIA: todos los sets 2..7', base)
for thr, nm in ((19, '>=19 (11-8 o más)'), (20, '>=20 (11-9 o más)'), (22, '>=22 (deuce)')):
    show('set 1 alto %s -> set 2' % nm, [u for u in U if u['k'] == 2 and u['prev_tot'][0] >= thr])
for thr, nm in ((19, '>=19'), (20, '>=20'), (22, '>=22')):
    show('sets 1 y 2 altos %s -> set 3' % nm, [u for u in U if u['k'] == 3 and u['prev_tot'][0] >= thr and u['prev_tot'][1] >= thr])
    show('sets 1 y 2 altos %s -> sets 4..7' % nm, [u for u in U if u['k'] >= 4 and u['prev_tot'][0] >= thr and u['prev_tot'][1] >= thr])
print('--- "aún no ha salido un set corto" (todos los previos >=19): ¿llega la corrección? ---')
for k in range(2, 7):
    show('k=%d, todos los previos >=19' % k, [u for u in U if u['k'] == k and all(t >= 19 for t in u['prev_tot'])])
for k in range(2, 7):
    show('k=%d, todos los previos >=20' % k, [u for u in U if u['k'] == k and all(t >= 20 for t in u['prev_tot'])])
print('--- contraste: tras sets previos CORTOS (<=16) ---')
show('set 2 tras set 1 <=16', [u for u in U if u['k'] == 2 and u['prev_tot'][0] <= 16])
show('set 3 tras sets 1 y 2 <=18 ambos', [u for u in U if u['k'] == 3 and u['prev_tot'][0] <= 18 and u['prev_tot'][1] <= 18])
# a nivel partido: si ni los sets 1 ni 2 bajaron de 19, ¿en cuántos partidos aparece un set <=18 más adelante?
byg2 = collections.defaultdict(dict)
for u in U: byg2[u['gid']][u['k']] = u['tot']
m = [(g, s) for g, s in byg2.items() if 1 in s and 2 in s and s[1] >= 19 and s[2] >= 19 and 3 in s]
later = [any(s.get(j, 99) <= 18 for j in range(3, 8)) for g, s in m]
tot_ = [sum(1 for j in range(3, 8) if j in s) for g, s in m]
print('partidos con sets 1 y 2 >=19 que llegan al set 3: %d; en %.1f%% aparece algún set <=18 en los sets 3..7 (nº medio de sets restantes %.2f)' % (len(m), 100 * np.mean(later), np.mean(tot_)))
mm = [(g, s) for g, s in byg2.items() if 1 in s and 2 in s and 3 in s]
lb = [any(s.get(j, 99) <= 18 for j in range(3, 8)) for g, s in mm]
print('referencia, todos los partidos que llegan al set 3: %d; %.1f%% con algún set <=18 en 3..7' % (len(mm), 100 * np.mean(lb)))
