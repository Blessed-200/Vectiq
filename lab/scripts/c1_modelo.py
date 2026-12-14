"""Walk-forward over the streaming table: train weeks < wk, threshold from the previous week. --export freezes C1."""
import pickle, sys, json, numpy as np, pandas as pd
sys.path.insert(0, 'src')
from vectiq.signals import laboratorio as L
from sklearn.linear_model import LogisticRegression
D = '/home/claude/data/'
X = np.load(D + 'X.npy'); d = pd.read_pickle(D + 'd.pkl')

def fit(mask, cols, y):
    mu = X[mask][:, cols].mean(0); sd = X[mask][:, cols].std(0, ddof=1); sd[sd == 0] = 1
    m = LogisticRegression(C=0.3, max_iter=3000).fit((X[mask][:, cols]-mu)/sd, y[mask])
    return m, mu, sd

def threshold(q, per_day=150):
    best = q.groupby('gid').ev.max()
    return float(best.quantile(max(0, 1 - per_day*q.day.nunique()/len(best))))

def walk(cols=None, y=None, per_day=150):
    cols = list(range(X.shape[1])) if cols is None else cols
    y = d.y.values if y is None else y
    scored = {}
    for wk in ['2026-W47','2026-W48','2026-W49','2026-W50']:
        tr = ((d.wk < wk) & (d.wk >= '2026-W45')).values; te = (d.wk == wk).values
        m, mu, sd = fit(tr, cols, y)
        q = d[te].copy(); q['p'] = m.predict_proba((X[te][:, cols]-mu)/sd)[:, 1]; q['ev'] = q.p*q.price - 1
        scored[wk] = q
    out = []
    for prev, wk in [('2026-W47','2026-W48'), ('2026-W48','2026-W49'), ('2026-W49','2026-W50')]:
        thr = threshold(scored[prev], per_day)
        q = scored[wk]; q = q[q.ev >= thr].sort_values(['t','ev'], ascending=[True, False]).drop_duplicates('gid')
        out.append(q)
    p = pd.concat(out); p['u'] = np.where(p.y == 1, p.price - 1, -1.0)
    return p

if __name__ == '__main__':
    p = walk(); p.to_pickle('/home/claude/data/c1_picks.pkl')
    old = pd.read_pickle('/home/claude/data/h3_logistico.pkl')
    same = p.merge(old[['g','t','side','line']].rename(columns={'g':'gid'}), on=['gid','t','side','line'])
    print('paridad: clase en vivo', len(p), 'script anterior', len(old), 'identicas', len(same))
    print(p.groupby('wk').agg(n=('u','size'), roi=('u','mean'), hit=('y','mean')).round(3))
    if '--export' in sys.argv:
        tr = (d.wk >= '2026-W45').values
        m, mu, sd = fit(tr, list(range(X.shape[1])), d.y.values)
        q = d[d.wk == '2026-W50'].copy(); q['ev'] = m.predict_proba((X[(d.wk == '2026-W50').values]-mu)/sd)[:, 1]*q.price - 1
        spec = dict(version='C1', trained='2026-W45..W50', features=L.FEATURES, mu=mu.tolist(), sd=sd.tolist(),
                    coef=m.coef_[0].tolist(), intercept=float(m.intercept_[0]), threshold=threshold(q))
        L.MODEL_FILE.write_text(json.dumps(spec), encoding='utf-8')
        _, players = pickle.load(open(D + 'c1_rows.pkl', 'rb'))
        seed = {n: [round(v[0], 4), round(v[1], 3), int(v[2])] for n, v in players.items()}
        L.MODEL_FILE.with_name('laboratorio_seed.json').write_text(json.dumps(seed, ensure_ascii=False), encoding='utf-8')
        print('congelado, umbral', spec['threshold'])
