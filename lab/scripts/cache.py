"""Compact caches so the benches fit in memory. Run: cache.py juegos ; cache.py filas  (separate processes)."""
import pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, 'src')
from vectiq.signals import laboratorio as L
D = '/home/claude/data/'
if sys.argv[1] == 'juegos':
    G, meta, F = pickle.load(open(D + 'games.pkl', 'rb'))
    info = {}
    for g, seq in G.items():
        if not seq: continue
        c0 = None
        for t, kind, live, sets, sw, lad in seq:
            if kind != 'i' or not lad or L.done_sets(sets): continue
            if (sum(sets[-1]) if sets else 0) > 4: continue
            q = sorted(x for x in lad if not x[3] and x[1] > 1 and x[2] > 1)
            if len(q) >= 2:
                c0 = L.centre_of([x[0] for x in q], [(1/u)/(1/u+1/o) for _, o, u, _ in q]); break
        m = meta[g]
        info[g] = dict(league=m[0], home=m[2], away=m[3], fin=F[g], end=seq[-1][0], c0=c0, start=seq[0][0])
    pickle.dump(info, open(D + 'info.pkl', 'wb'))
    print('juegos', len(info))
else:
    rows, _ = pickle.load(open(D + 'c1_rows.pkl', 'rb'))
    rows = [r for r in rows if r['final'] is not None and r['final'] != r['line']]
    X = np.array([r['x'] for r in rows], dtype=np.float32)
    d = pd.DataFrame({k: [r[k] for r in rows] for k in ('gid','t','k','side','line','price','imp','pl','sets','league','home','away','final')})
    del rows
    d['y'] = np.where(d.side == 'under', d.final < d.line, d.final > d.line).astype(int)
    ts = pd.to_datetime(d.t - 10*3600000, unit='ms'); d['wk'] = ts.dt.strftime('%G-W%V'); d['day'] = ts.dt.strftime('%m-%d')
    np.save(D + 'X.npy', X); d.to_pickle(D + 'd.pkl'); print('filas', len(d))
