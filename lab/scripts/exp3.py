"""Attacks on the model, blue/green mixes, the owner's real operation (sessions), stakes."""
import pickle, sys, gc, numpy as np, pandas as pd
sys.path.insert(0, 'src'); sys.path.insert(0, 'lab/scripts')
import c1_modelo as C
from exp import summ
base = list(range(C.X.shape[1])); names = C.L.FEATURES
print('F) ataques al modelo (descubrimiento || confirmacion)')
summ(C.walk(base), 'azul actual')
summ(C.walk([i for i, n in enumerate(names) if not n.startswith('pl_')]), 'sin fuerza de jugador')
summ(C.walk([i for i, n in enumerate(names) if not n.startswith('liga_')]), 'sin liga')
y = C.d.y.values.copy(); gid = C.d.gid.values
rng = np.random.default_rng(0); ug, first = np.unique(gid, return_index=True)
fin = C.d.final.values[first]; fake = dict(zip(ug, rng.permutation(fin)))
ff = pd.Series(gid).map(fake).values
ys = np.where(C.d.side.values == 'under', ff < C.d.line.values, ff > C.d.line.values).astype(int)
p = C.walk(base, y=ys); p['y'] = np.where(p.side == 'under', p.final < p.line, p.final > p.line).astype(int); p['u'] = np.where(p.y == 1, p.price-1, -1.0)
summ(p, 'entrenada con ruido')
q = C.d[(C.d.k == 0) & (C.d.side == 'under') & (C.d.wk >= '2026-W48') & (C.d.wk <= '2026-W50')].sort_values(['gid', 'line']).drop_duplicates('gid')
q = q.assign(u=np.where(q.y == 1, q.price-1, -1.0)); summ(q, 'tonta: siempre under bajo')
del C.d, C.X; gc.collect()
B, BL = pickle.load(open('/home/claude/data/bets.pkl', 'rb'))
def one(x): return x.sort_values('t', kind='stable').drop_duplicates('gid')
def mix(T, how):
    a, v = T[T.curve == 'azul'], T[T.curve == 'verde']
    if how == 'azul': return one(a)
    if how == 'verde': return one(v)
    if how == 'roja (hoy)': return T[T.curve == 'roja']
    if how == 'union: la primera que avise': return one(pd.concat([a, v]))
    m = a[['gid', 't', 'side']].merge(v[['gid', 't', 'side']], on='gid', suffixes=('_a', '_v'))
    m = m[m.side_a == m.side_v]
    both = pd.concat([a[a.gid.isin(m.gid)], v[v.gid.isin(m.gid)]])
    if how == 'consenso: solo si las dos': return both.sort_values('t', kind='stable').drop_duplicates('gid', keep='last')
    if how == 'union + 2a entrada confirmada': return pd.concat([one(pd.concat([a, v])), both.sort_values('t', kind='stable').drop_duplicates('gid', keep='last')]).drop_duplicates(['gid', 't', 'side', 'line'])
def met(x, days):
    x = x.sort_values('t', kind='stable'); cum = np.r_[0, x.u.cumsum()]; st = c = 0
    for w in x.y: c = 0 if w else c+1; st = max(st, c)
    w = x.y.values; n = len(w)//10*10; bl = w[:n].reshape(-1, 10).sum(1)
    blk = x.u.groupby(x.t // (3*3600000)).sum()
    return dict(n=len(x), dia=round(len(x)/days), gana=round(w.mean()*100, 1), rend=round(x.u.mean()*100, 1), u_dia=round(x.u.sum()/days, 1), racha=st,
                caida=round(float((np.maximum.accumulate(cum)-cum).max()), 1), bloques_6de10=round((bl >= 6).mean()*100), tramos3h_pos=round((blk > 0).mean()*100), cuota=round(x.price.mean(), 3))
HOWS = ['roja (hoy)', 'azul', 'verde', 'union: la primera que avise', 'consenso: solo si las dos', 'union + 2a entrada confirmada']
day = lambda x: (x.t - 11*3600000)//86400000
for lab, T in [('27/11-06/12 (descubrimiento)', B[B.cuba < '2026-12-07 05:00']), ('07-13/12 (confirmacion)', B[B.cuba >= '2026-12-07 05:00']), ('CIEGO 13/12 17h - 14/12 5h Cuba', BL)]:
    days = (T.t.max()-T.t.min())/86400000
    print('\nG) mezclas ·', lab); print(pd.DataFrame({h: met(mix(T, h), days) for h in HOWS}).T.to_string())
allT = pd.concat([B, BL])
print('\nH) como operas de verdad: sesiones de 3 h (todo el periodo, hora de Cuba)')
for h in ['roja (hoy)', 'azul', 'verde', 'union: la primera que avise']:
    x = mix(allT, h).sort_values('t', kind='stable')
    for lab, take in [('todas las alertas', None), ('sigo 15 alertas y paro', 15), ('max 1 cada 5 min', 'gap')]:
        res = []; n = []; streak = []
        for key, s in x.groupby([x.cuba.dt.date, x.cuba.dt.hour//3]):
            if len(s) < 8: continue
            if take == 15: s = s.head(15)
            elif take == 'gap':
                keep = []; last = -1e18
                for i, t in zip(s.index.values, s.t.values):
                    if t - last >= 300000: keep.append(True); last = t
                    else: keep.append(False)
                s = s[keep]
            res.append(s.u.sum()); n.append(len(s)); c = m = 0
            for w in s.y: c = 0 if w else c+1; m = max(m, c)
            streak.append(m)
        res = np.array(res)
        print(f'   {h:28s} {lab:24s} sesiones={len(res):3d} apuestas/ses={np.mean(n):4.0f} en positivo={100*(res>0).mean():3.0f}% peor={res.min():+6.1f} mediana={np.median(res):+5.1f} racha tipica={np.median(streak):.0f} (max {max(streak)})')
print('\n   por franja horaria de Cuba (union), rendimiento por semana')
x = mix(allT, 'union: la primera que avise'); x['franja'] = (x.cuba.dt.hour//4)*4; x['per'] = np.where(x.cuba < '2026-12-07 05:00', 'desc', 'conf')
print(x.groupby(['franja', 'per']).u.agg(['size', 'mean']).unstack().round(3).to_string())
print('\nI) stakes: 2000 barajadas por dias, banca 100, secuencia de la union')
x = mix(allT, 'union: la primera que avise').sort_values('t', kind='stable'); D = [s[['y', 'price']].values for _, s in x.groupby(day(x))]
full = D[1:-1]; rng = np.random.default_rng(3)
def sim(rule, shrink):
    end = []; dd = []
    for _ in range(2000):
        bank = peak = 100.0; worst = 0.0; loss = 0
        for i in rng.integers(0, len(full), 14):
            for y_, pr in full[i]:
                if shrink and rng.random() < shrink and y_: y_ = 0
                s = rule(bank, loss, peak)
                s = min(s, bank); bank += s*(pr-1) if y_ else -s; loss = 0 if y_ else loss+1
                peak = max(peak, bank); worst = max(worst, 1-bank/peak)
                if bank < 1: break
            if bank < 1: break
        end.append(bank); dd.append(worst)
    e = np.array(end); return f'mediana final={np.median(e):8.0f} peor 5%={np.percentile(e,5):7.0f} caida tipica={np.median(dd)*100:3.0f}% ruina(<20)={100*(e<20).mean():4.1f}%'
rules = {'fija 0.5 de la banca inicial': lambda b, l, p: 0.5, '0.5% de la banca actual': lambda b, l, p: 0.005*b, '1% de la banca actual': lambda b, l, p: 0.01*b, '2% de la banca actual': lambda b, l, p: 0.02*b,
         '0.5% y la mitad en caida >15%': lambda b, l, p: (0.0025 if b < 0.85*p else 0.005)*b, 'martingala 0.5% x2 tras perder': lambda b, l, p: 0.005*b*2**min(l, 10)}
for k, f in rules.items():
    print(f'   {k:32s} si sigue igual: {sim(f, 0)}\n   {"":32s} si pierde 8% de los aciertos: {sim(f, 0.08)}')
