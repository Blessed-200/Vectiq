"""Puntaje SELECTA-tipo (azul+punto a punto+micro, logistica) en walk-forward semanal W48-W50 y ciego; guarda SC y d,nd."""
"""Do the house's other markets, the line movement and player fatigue separate winners from losers?"""
import pickle, sys, bisect, gc, numpy as np, pandas as pd
sys.path.insert(0, 'src')
from vectiq.signals.laboratorio import centre_of
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier as HGB
from sklearn.metrics import roc_auc_score
D = '/home/claude/data/'
S = pickle.load(open(D + 'micro.pkl', 'rb')); F, L = pickle.load(open(D + 'otros.pkl', 'rb'))
def centre(lad): return centre_of([a for a, _ in lad], [b for _, b in lad]) if lad else None
# same-day history of each player: ends of earlier matches and how far the total fell from the opening centre
hist = {}
for g, v in F.items():
    if g not in L: continue
    tot = sum((p.get('Value') or {}).get('S1', 0) + (p.get('Value') or {}).get('S2', 0) for p in L[g][1])
    c = centre(S[g][0][5]) if g in S else None
    for n in (v[3], v[4]): hist.setdefault(n, []).append((L[g][0] + 60000, (tot - c) if c else None, g))
for v in hist.values(): v.sort()
names = {g: (v[3], v[4]) for g, v in F.items()}; del F, L; gc.collect()
TIMES = {g: [x[0] for x in v] for g, v in S.items()}
def at(g, t):
    i = bisect.bisect_right(TIMES[g], t) - 1
    return S[g][max(i, 0)]
NM = 20
def micro(rows):
    out = np.zeros((len(rows), NM), dtype=np.float32); cache = {}
    for n, (g, t, side, line) in enumerate(zip(rows.gid.values, rows.t.values, rows.side.values, rows.line.values)):
        sg = 1 if side == 'under' else -1
        if (g, t) not in cache:
            if g not in S: cache[g, t] = None
            else:
                now, old, op = at(g, t), at(g, t - 60000), S[g][0]
                c, co, c6 = centre(now[5]), centre(op[5]), centre(old[5])
                s_ = lambda x: abs(x[1] - .5) if x[1] is not None else None
                day = (t - 11*3600000) // 86400000; played = 0; rest = []; form = []
                for nm in names.get(g, ()):
                    prev = [h for h in hist.get(nm, []) if h[0] < t and h[2] != g and (h[0] - 11*3600000)//86400000 == day]
                    played += len(prev); form += [h[1] for h in prev if h[1] is not None]
                    if prev: rest.append((t - prev[-1][0]) / 60000)
                cache[g, t] = (now, old, op, c, co, c6, s_(now), s_(old), s_(op), played, min(rest) if rest else 600, sum(form)/(len(form)+2))
        v = cache[g, t]
        if v is None: continue
        now, old, op, c, co, c6, s, s6, so, played, rest, form = v
        dn, d6, d0 = dict(now[5]), dict(old[5]), dict(op[5])
        side_p = lambda dd: (dd[line] if sg == 1 else 1 - dd[line]) if line in dd else None
        p, p6, p0 = side_p(dn), side_p(d6), side_p(d0)
        p1, p2 = now[3], now[4]
        f = [s, None if s is None or so is None else s - so, None if s is None or s6 is None else s - s6, now[2],
             None if c is None or co is None else sg*(c - co), None if c is None or c6 is None else sg*(c - c6),
             None if p is None or p6 is None else p - p6, None if p is None or p0 is None else p - p0, float(p0 is None),
             None if p1 is None or p2 is None or c is None else sg*(p1 + p2 - c), None if p1 is None or p2 is None else abs(p1 - p2),
             len(now[5]), played, np.log1p(rest), sg*form, sg*played, None if s is None else sg*s, None if now[2] is None else sg*now[2],
             sg*np.sin((t/3600000 - 5)*np.pi/12), sg*np.cos((t/3600000 - 5)*np.pi/12)]
        out[n] = [0.0 if x is None else x for x in f]
    return out
b = pickle.load(open(D + 'micro_base.pkl', 'rb')); d, nd = b['d'], b['nd']
A = np.hstack([b['X'], b['extra']]).astype(np.float32); NA = np.hstack([b['NX'], b['ne']]).astype(np.float32)
Mx, NMx = micro(d), micro(nd); B = np.hstack([A, Mx]); NB = np.hstack([NA, NMx]); y = d.y.values
def logi(tr, Z):
    mu = Z[tr].mean(0); sd = Z[tr].std(0); sd[sd == 0] = 1
    m = LogisticRegression(C=0.1, max_iter=2000).fit((Z[tr]-mu)/sd, y[tr]); return lambda Q: m.predict_proba((Q-mu)/sd)[:, 1]
def trees(tr, Z):
    m = HGB(max_iter=250, learning_rate=0.03, max_leaf_nodes=15, min_samples_leaf=800, l2_regularization=5.0, early_stopping=False, random_state=0).fit(Z[tr], y[tr])
    return lambda Q: m.predict_proba(Q)[:, 1]
VAR = {'a) azul+PP': (logi, A, NA), 'b) + micro (logistica)': (logi, B, NB), 'c) + micro (arboles)': (trees, B, NB)}
SC = {}
for n, (mk, Z, NZ) in VAR.items():
    o = {}
    for wk in (48, 49, 50):
        tr = ((d.wk < f'2026-W{wk}') & (d.wk >= '2026-W47')).values; te = (d.wk == f'2026-W{wk}').values
        o[wk] = d[te][['gid', 't', 'day', 'side', 'line', 'price', 'y']].assign(p=mk(tr, Z)(Z[te]))
    o['ciego'] = nd[['gid', 't', 'day', 'side', 'line', 'price', 'y']].assign(p=mk(((d.wk >= '2026-W47')).values, Z)(NZ))
    SC[n] = o

pickle.dump((SC,d[['gid','t','day','wk','side','line','price','y']],nd[['gid','t','day','side','line','price','y']]),open(D+'selecta_wf.pkl','wb'))
print('ok')
