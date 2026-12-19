"""Efecto de la hora (Cuba=UTC-5) sobre el total del set respecto a la línea central de la casa. ROI del Under (central y U17.5/U18.5) por franja,
estabilidad en dos mitades cronológicas, y por liga. Universo: sets sin empezar (0 puntos)."""
import sys, math, collections
import numpy as np
sys.argv = ['x']
src = open('desglose_sets.py').read().split("LINES = (15.5")[0]
exec(src)
def roi(sub, line):
    v = [(u['cu'][line] - 1 if u['tot'] < line else -1) for u in sub if line in u['cu']]
    return (np.mean(v), np.std(v) / math.sqrt(len(v)), len(v)) if len(v) > 200 else None
def cenroi(sub):
    v = [(u['cu'][u['cen']] - 1 if u['tot'] < u['cen'] else (-1 if u['tot'] > u['cen'] else 0)) for u in sub]
    return np.mean(v), np.std(v) / math.sqrt(len(v)), len(v)
U.sort(key=lambda u: u['t']); half = len(U) // 2
bk = {'03-14h': range(3, 15), '15-20h': range(15, 21), '21-23h': range(21, 24), '00-02h': range(0, 3)}
print('franja (hora Cuba)  | n | residuo pts | ROI Under central | ROI U17.5 | ROI U18.5 | 1ª mitad ROI central | 2ª mitad')
for name, hs in bk.items():
    sub = [u for u in U if int((u['t'] // 3600000 - 5) % 24) in hs]
    h1 = [u for u in sub if u in U[:half]] if False else [u for u in sub if u['t'] < U[half]['t']]; h2 = [u for u in sub if u['t'] >= U[half]['t']]
    rs = np.mean([u['tot'] - u['cen'] for u in sub])
    c = cenroi(sub); a = roi(sub, 17.5); b = roi(sub, 18.5); c1 = cenroi(h1); c2 = cenroi(h2)
    print('%-8s n=%6d | %+.2f | %+5.1f%% ±%.1f | %s | %s | %+5.1f%% ±%.1f | %+5.1f%% ±%.1f' % (name, len(sub), rs, 100 * c[0], 100 * c[1], ('%+.1f%%' % (100 * a[0])) if a else '-', ('%+.1f%%' % (100 * b[0])) if b else '-', 100 * c1[0], 100 * c1[1], 100 * c2[0], 100 * c2[1]))
print('\npor liga, franja 21-23h Cuba y 17-23h (residuo pts / ROI Under central / n):')
for lg in ('Masters. Rusia', 'Masters. Polonia', 'Masters. Belarús', 'Masters. China', 'Masters. España', 'Masters. Rusia. Mujeres', 'Masters. Super League', 'Masters. Argentina'):
    hs = collections.Counter(int((u['t'] // 3600000 - 5) % 24) for u in U if u['lg'] == lg)
    tot = sum(hs.values()); act = ' '.join('%02d' % h for h, n in sorted(hs.items()) if n > tot * 0.04)
    sub = [u for u in U if u['lg'] == lg and int((u['t'] // 3600000 - 5) % 24) in (21, 22, 23)]
    rest = [u for u in U if u['lg'] == lg and int((u['t'] // 3600000 - 5) % 24) not in (21, 22, 23)]
    if len(sub) > 300:
        c = cenroi(sub); print('%-26s horas activas(>4%%): %s | 21-23h n=%5d residuo %+.2f (resto %+.2f) ROI Under central %+5.1f%% ±%.1f' % (lg[:26], act, len(sub), np.mean([u['tot'] - u['cen'] for u in sub]), np.mean([u['tot'] - u['cen'] for u in rest]), 100 * c[0], 100 * c[1]))
    else: print('%-26s horas activas(>4%%): %s | 21-23h n=%d (pocos)' % (lg[:26], act, len(sub)))
