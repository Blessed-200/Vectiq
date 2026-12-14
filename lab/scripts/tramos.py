"""Unified bet table (red / green / blue), the owner's 11 marked stretches, and the frozen-model blind window."""
import pickle, glob, sqlite3, collections, sys, numpy as np, pandas as pd
sys.path.insert(0, 'src'); sys.path.insert(0, '/home/claude/data')
from vectiq.signals import laboratorio as L
D = '/home/claude/data/'
G, meta, F = pickle.load(open(D + 'games.pkl', 'rb'))
# --- tape after the chart (never used to fit anything)
N = collections.defaultdict(dict)
for f in sorted(glob.glob(D + 'new/ex/*.pkl')):
    for (g,t,k,live,bo,sets,sw,lad,wh,wa,lg,lid,h,a,st) in pickle.load(open(f, 'rb'))[0]:
        meta.setdefault(g, (lg, lid, h, a, st, bo)); N[g][t] = (t, k, live, sets, sw, lad)
def fin(rs):
    for r in reversed(rs):
        sets, sw = r[3], r[4]
        if sw and max(sw) >= 4 and len(sets) == sum(sw) and all(max(a,b) >= 11 and abs(a-b) >= 2 for a,b in sets):
            return sum(a+b for a,b in sets)
for g, dct in N.items():
    old = G.get(g, [])
    G[g] = old + [dct[t] for t in sorted(dct) if not old or t > old[-1][0]]
    F[g] = fin(G[g]) or F.get(g)
CUT = 1797113166577  # placeholder, replaced below
CUT = int(pd.Timestamp('2026-12-13 22:06:07').value // 10**6)
# --- blue: frozen class over the whole stream (identical code to live)
ev = []
for g, seq in G.items():
    for t, kind, live, sets, sw, lad in seq:
        if kind == 'i' and lad: ev.append((t, 1, g, (live, sets, lad)))
    if F.get(g): ev.append((seq[-1][0] + 60000, 0, g, None))
ev.sort(key=lambda e: (e[0], e[1]))
core = L.Core(); M = L.Model.load(); done = set(); blind = []
for t, typ, g, v in ev:
    if typ == 0: core.final(g, F[g], t - 60000); continue
    lg, lid, h, a, st, bo = meta[g]
    rows = core.snapshot(g, t, v[0], v[1], v[2], lg, h, a)
    if t > CUT and g not in done and rows:
        p = M.pick(rows)
        if p: done.add(g); blind.append(p)
def info(g, t):
    cur = None
    for v in G.get(g, []):
        if v[0] > t: break
        cur = v
    return ';'.join(f'{a}-{b}' for a,b in cur[3]) if cur else ''
def table(x, curve):
    x = x.copy(); x['curve'] = curve
    x['final'] = [F.get(g) for g in x.gid]
    x = x[x.final.notna() & (x.final != x.line)].copy()
    x['y'] = np.where(x.side == 'under', x.final < x.line, x.final > x.line).astype(int)
    x['u'] = np.where(x.y == 1, x.price - 1, -1.0)
    x['marg'] = np.where(x.side == 'under', x.line - x.final, x.final - x.line)
    x['home'] = [meta[g][2] for g in x.gid]; x['away'] = [meta[g][3] for g in x.gid]; x['league'] = [meta[g][0] for g in x.gid]
    x['score'] = [info(g, t) for g, t in zip(x.gid, x.t)]
    return x[['curve','gid','t','side','line','price','k','score','final','y','u','marg','home','away','league']]
blue = pd.read_pickle(D + 'c1_picks.pkl')
green = pd.read_pickle(D + 'R.pkl').sort_values('ts_ms').drop_duplicates('game_id').rename(columns={'ts_ms':'t','game_id':'gid'})
red = pd.read_pickle(D + 'lab.pkl').rename(columns={'g':'gid'}); red['side'] = 'under'; red['k'] = [0 if r=='st0' else np.nan for r in red.rule]
T0 = green.t.min()
B = pd.concat([table(blue[blue.t >= T0], 'azul'), table(green, 'verde'), table(red[red.t >= T0], 'roja')])
B['cuba'] = pd.to_datetime(B.t - 5*3600000, unit='ms')
# settlement cross-check: green ledger result vs tape final
chk = green[green.result.isin(['W','L'])]
tp = [(F.get(g), s, l, r) for g, s, l, r in zip(chk.gid, chk.side, chk.line, chk.result) if F.get(g)]
print('liquidacion verde (registro vs cinta): revisadas', len(tp), 'distintas', sum((('W' if (f<l)==(s=='under') else 'L') != r) for f,s,l,r in tp))
# --- blind window: green from the live ledger, red from what was recorded as sent
led = D + 'new/ledger/'
def ledger(name):
    return pd.read_sql('select * from bets where ts_ms > %d' % CUT, sqlite3.connect(led + name + '.sqlite')).rename(columns={'ts_ms':'t','game_id':'gid'})
bl = table(pd.DataFrame(blind).rename(columns={}), 'azul') if blind else pd.DataFrame()
rg = table(ledger('sombra').sort_values('t').drop_duplicates('gid'), 'verde')
reds = []
for n in ('st0','st3','st5'):
    q = ledger(n)
    if n == 'st3' and 'kind' in q: q = q[q.kind == 'bet']
    if n == 'st0' and 'kind' in q: q = q[q.kind.isin(['bet','alert'])] if q.kind.isin(['bet','alert']).any() else q
    if n == 'st5': q = q[(q.ev > 0.15) & (q.ev <= 0.30)] if 'ev' in q else q
    if 'side' not in q: q['side'] = 'under'
    q['k'] = np.nan; reds.append(q)
rr = table(pd.concat(reds), 'roja')
BL = pd.concat([bl, rg, rr]); BL['cuba'] = pd.to_datetime(BL.t - 5*3600000, unit='ms')
pickle.dump((B, BL), open(D + 'bets.pkl', 'wb'))
def stat(x): return f'n={len(x):4d} gana={x.y.mean()*100:4.1f}% u={x.u.sum():+6.1f} rend={x.u.mean()*100:+5.1f}%'
print('\nCIEGO (cinta posterior a la grafica) hasta', BL.cuba.max())
for c, x in BL.groupby('curve'): print(' ', c, stat(x))
# --- owner's stretches, axis time of the chart = UTC-10h = Cuba-5h
SEG = [('12-07 07:00','12-08 05:00'),('12-08 07:00','12-08 17:30'),('12-08 18:30','12-09 04:00'),('12-09 03:00','12-09 16:00'),('12-09 16:00','12-09 21:30'),('12-09 20:30','12-10 06:30'),('12-10 22:00','12-11 19:30'),('12-11 19:30','12-12 04:30'),('12-12 06:00','12-12 16:30'),('12-12 18:00','12-13 02:30'),('12-13 06:00','12-13 10:30')]
print('\nTRAMOS (hora de Cuba)')
for i, (a, b) in enumerate(SEG, 1):
    a, b = pd.Timestamp('2026-'+a) + pd.Timedelta('5h'), pd.Timestamp('2026-'+b) + pd.Timedelta('5h')
    q = B[(B.cuba >= a) & (B.cuba < b)]
    print(f'\n[{i}] {a:%d/%m %H:%M} -> {b:%d/%m %H:%M}')
    for c in ('azul','verde','roja'): print('   %-5s %s' % (c, stat(q[q.curve == c])))
    z, v = q[q.curve == 'azul'].set_index('gid'), q[q.curve == 'verde'].set_index('gid')
    both = z.index.intersection(v.index); same = [(z.loc[g].side, z.loc[g].line) == (v.loc[g].side, v.loc[g].line) for g in both]
    print('   solo azul ', stat(z[~z.index.isin(v.index)])); print('   solo verde', stat(v[~v.index.isin(z.index)]))
    print(f'   ambas: {len(both)} partidos, {sum(same)} identicas; azul {z.loc[both].u.sum():+.1f} verde {v.loc[both].u.sum():+.1f}')
