"""Hypothesis bench. Every variant: walk-forward (train < week), threshold from previous week, same daily quota.
Discovery = W48+W49 (27/11-06/12). Confirmation = W50 (07-13/12). Also month-free controls."""
import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, 'src'); sys.path.insert(0, 'lab/scripts')
from vectiq.signals import laboratorio as L, markov
from sklearn.linear_model import LogisticRegression
import c1_modelo as C
info = pickle.load(open('/home/claude/data/info.pkl', 'rb'))
d = C.d; X = C.X
# ---------- extra causal features ----------
def extras():
    ev = [(t, 1, i) for i, t in enumerate(d.t.values)]
    ev += [(v['end'] + 60000, 0, g) for g, v in info.items() if v['fin']]
    ev.sort(key=lambda e: (e[0], e[1]))
    P5, today, pair = {}, {}, {}
    def r5(n, t):
        s = P5.get(n)
        if not s: return 0.0
        f = 0.5 ** ((t - s[2]) / (5*86400000)); return s[1]*f / (s[0]*f + 3)
    day = lambda t: int((t - 11*3600000) // 86400000)
    cache = {}; E = np.zeros((len(d), 11), dtype=np.float32)
    recs = list(zip(d.gid.values, d.side.values, d.line.values, d.imp.values, d.sets.values, d.home.values, d.away.values))
    for t, typ, i in ev:
        if typ == 0:
            g = i
            v = info[g]
            if v['c0'] is None: continue
            res = v['fin'] - v['c0']; h, a = v['home'], v['away']
            for n in (h, a):
                s = P5.get(n); f = 0.5 ** ((t - s[2]) / (5*86400000)) if s else 0
                P5[n] = [(s[0]*f if s else 0) + 1, (s[1]*f if s else 0) + res, t]
                today.setdefault((n, day(t)), []).append(res)
            pair.setdefault(frozenset((h, a)), []).append(res)
            continue
        gid, side, line, imp, sets, h, a = recs[i]; sg = 1 if side == 'under' else -1
        comp = tuple(tuple(int(v) for v in s.split('-')) for s in sets.split(';')) if sets else ()
        if (comp, line) not in cache:
            try: cache[comp, line] = markov.p_under(list(comp), line) if comp else np.nan
            except Exception: cache[comp, line] = np.nan
        mk = cache[comp, line]
        mke = 0.0 if not comp or mk != mk else (mk if sg == 1 else 1 - mk) - imp
        p1, p2 = r5(h, t), r5(a, t)
        th, ta = today.get((h, day(t)), []), today.get((a, day(t)), [])
        form = (sum(th) + sum(ta)) / (len(th) + len(ta) + 3)
        ph = pair.get(frozenset((h, a)), [])
        hr = ((t/3600000) - 5) % 24
        E[i] = [mke, sg*min(p1, p2), sg*(p1+p2), sg*form, sg*np.log1p(len(th)+len(ta)), sg*sum(ph)/(len(ph)+4), sg*abs(p1-p2),
                sg*np.sin(hr*np.pi/12), sg*np.cos(hr*np.pi/12), sg*(comp != () and abs(comp[-1][0]-comp[-1][1]) >= 6), sg*(max(sum(c) for c in comp) if comp else 0)]
    return E
BASE = X.shape[1]; base = list(range(BASE))
GROUPS = dict(markov=[0], rating5=[1, 2], forma_dia=[3, 4], cruce=[5], desnivel=[6], hora=[7, 8], marcador=[9, 10])
def summ(p, lab):
    out = {}
    for name, m in [('desc', p.wk < '2026-W50'), ('conf', p.wk == '2026-W50')]:
        q = p[m].sort_values('t'); cum = np.r_[0, q.u.cumsum()]
        st = c = 0
        for v in q.y: c = 0 if v else c+1; st = max(st, c)
        out[name] = f"n/d={len(q)/q.day.nunique():3.0f} gana={q.y.mean()*100:4.1f} rend={q.u.mean()*100:+5.1f} u/d={q.u.sum()/q.day.nunique():+5.1f} racha={st} caida={(np.maximum.accumulate(cum)-cum).max():4.1f}"
    print(f"{lab:26s} | {out['desc']} || {out['conf']} | cuota {p.price.mean():.3f}")
def ctrl(p, keep, lab, n=2000):
    """filter on base picks vs removing the same number at random"""
    rng = np.random.default_rng(0); q = p[keep]; u = p.u.values; k = len(q)
    sims = np.array([rng.choice(u, k, replace=False).mean() for _ in range(n)])
    print(f"   {lab}: quita {len(p)-k} (ganadoras {int(p.y[~keep].sum())}, perdedoras {int((1-p.y[~keep]).sum())}); rend {p.u.mean()*100:+.1f}->{q.u.mean()*100:+.1f}; azar iguala o mejora {100*(sims>=q.u.mean()).mean():.0f}%; por semana " +
          ' '.join(f"{w[-3:]} {a.u.mean()*100:+.1f}->{a[keep.loc[a.index]].u.mean()*100:+.1f}" for w, a in p.groupby('wk')))
if __name__ == '__main__':
    C.X = np.hstack([X, extras()])
    print('A) variantes del modelo (lo que la azul puede aprender de la verde y de tus ideas)')
    P = {}
    P['base'] = C.walk(base); summ(P['base'], 'azul actual (C1)')
    for n, c in GROUPS.items(): P[n] = C.walk(base + [BASE+i for i in c]); summ(P[n], '+ ' + n)
    P['todo'] = C.walk(base + list(range(BASE, BASE+11))); summ(P['todo'], '+ todo')
    P['gr'] = C.walk(base + [BASE, BASE+1, BASE+2]); summ(P['gr'], '+ markov+rating5')
    for q in (60, 100, 220): summ(C.walk(base, per_day=q), f'cupo {q}/dia')
    pickle.dump(P, open('/home/claude/data/variants.pkl', 'wb'))
