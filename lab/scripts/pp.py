"""Point-by-point match model (exact), walk-forward, against the house and against C1."""
import pickle, gc, sys, numpy as np, pandas as pd
from math import comb
from scipy.optimize import minimize
from scipy.special import expit, logsumexp
from sklearn.linear_model import LogisticRegression
D = '/home/claude/data/'
# ---------- set outcomes (home points, away points) ----------
OUT = [(11, b) for b in range(10)] + [(b, 11) for b in range(10)] + [(12+k, 10+k) for k in range(12)] + [(10+k, 12+k) for k in range(12)]
OIDX = {o: i for i, o in enumerate(OUT)}
def set_probs(p):
    q = 1 - p; r = [comb(10+b, b)*p**11*q**b for b in range(10)] + [comb(10+b, b)*q**11*p**b for b in range(10)]
    deu = comb(20, 10)*(p*q)**10
    r += [deu*(2*p*q)**k*p*p for k in range(12)] + [deu*(2*p*q)**k*q*q for k in range(12)]
    r = np.array(r).T; return r / r.sum(-1, keepdims=True)
MU = np.linspace(-2, 2, 81); GHx, GHw = np.polynomial.hermite_e.hermegauss(9); GHw = GHw/GHw.sum()
TOT = np.array([a+b for a, b in OUT]); HOM = np.array([a for a, b in OUT]); AWY = np.array([b for a, b in OUT])
HW = np.array([a > b for a, b in OUT]); NP = 300
CACHE = {}
def tables(sig):
    if sig in CACHE: return CACHE[sig]
    S = sum(w*set_probs(expit(MU + sig*x)) for x, w in zip(GHx, GHw))       # [mu, outcome]
    def dp(pts):
        V = {}
        for i in range(4, -1, -1):
            for j in range(4, -1, -1):
                if i == 4 and j == 4: continue
                a = np.zeros((len(MU), NP))
                if i == 4 or j == 4: a[:, 0] = 1
                else:
                    for o in range(len(OUT)):
                        n = V[(i+1, j) if HW[o] else (i, j+1)]; s = pts[o]
                        a[:, s:] += S[:, o:o+1]*n[:, :NP-s]
                V[i, j] = a
        return {k: v.cumsum(1) for k, v in V.items()}
    win = {}
    for i in range(4, -1, -1):
        for j in range(4, -1, -1):
            if i == 4 and j == 4: continue
            if i == 4: win[i, j] = np.ones(len(MU))
            elif j == 4: win[i, j] = np.zeros(len(MU))
            else:
                ph = S[:, HW].sum(1); win[i, j] = ph*win[i+1, j] + (1-ph)*win[i, j+1]
    CACHE[sig] = dict(S=S, logS=np.log(S+1e-300), tot=dp(TOT), home=dp(HOM), away=dp(AWY), win=win[0, 0])
    return CACHE[sig]
# ---------- data ----------
F, L = pickle.load(open(D + 'otros.pkl', 'rb'))
M = []
for g, v in F.items():
    if g not in L or 'China' in (v[2] or '') or 'Super' in (v[2] or ''): continue
    sets = [((p.get('Value') or {}).get('S1', 0), (p.get('Value') or {}).get('S2', 0)) for p in L[g][1]]
    w = sum(a > b for a, b in sets)
    if not all(max(a, b) >= 11 and abs(a-b) >= 2 for a, b in sets) or max(w, len(sets)-w) != 4: continue
    sets = [(a, b) if (a, b) in OIDX else ((11, 9) if a > b else (9, 11)) for a, b in sets]
    od = {t: C for G_, t, P, C, B in v[1] if G_ == 1 and C and C > 1 and not B}
    ph = (1/od[1])/(1/od[1]+1/od[3]) if 1 in od and 3 in od else 0.5
    M.append((v[0], L[g][0] + 60000, g, v[3], v[4], [OIDX[s] for s in sets], sets, ph, v[1], v[2]))
del F, L; gc.collect()
# causal ratings: state before each match
ev = sorted([(m[0], 1, i) for i, m in enumerate(M)] + [(m[1], 0, i) for i, m in enumerate(M)])
theta = {}; diff = np.zeros(len(M))
for t, typ, i in ev:
    h, a, sets = M[i][3], M[i][4], M[i][6]
    if typ: diff[i] = theta.get(h, 0) - theta.get(a, 0); continue
    ph_ = sum(x for x, _ in sets)/sum(x+y for x, y in sets)
    err = np.log(ph_/(1-ph_)) - (theta.get(h, 0) - theta.get(a, 0))
    theta[h] = theta.get(h, 0) + 0.06*err; theta[a] = theta.get(a, 0) - 0.06*err
T = np.array([m[0] for m in M]); ph = np.array([m[7] for m in M]); END = np.array([m[1] for m in M])
week = pd.to_datetime(T - 10*3600000, unit='ms').strftime('%V').astype(int).values
def prior_mean(idx, sig, b1, b2):
    w = tables(sig)['win']; mh = np.interp(ph[idx], w, MU); return b1*mh + b2*diff[idx]
def nll(x, idx, sig):
    b1, b2, lt = x; tau = np.exp(lt); lS = tables(sig)['logS']
    ll = np.zeros((len(idx), len(MU)))
    for n, i in enumerate(idx): ll[n] = lS[:, M[i][5]].sum(1)
    pr = -0.5*((MU[None, :]-prior_mean(idx, sig, b1, b2)[:, None])/tau)**2
    pr -= logsumexp(pr, axis=1, keepdims=True)
    return -logsumexp(ll+pr, axis=1).mean()
PAR = {}
for wk in (47, 48, 49, 50, 51):
    idx = np.where(END < T[week == wk].min())[0]
    best = None
    for sig in (0.0, 0.15, 0.3):
        lS = tables(sig)['logS']; LL = np.array([lS[:, M[i][5]].sum(1) for i in idx])
        def f(x):
            b1, b2, lt = x; pr = -0.5*((MU[None, :]-prior_mean(idx, sig, b1, b2)[:, None])/np.exp(lt))**2
            pr -= logsumexp(pr, axis=1, keepdims=True); return -logsumexp(LL+pr, axis=1).mean()
        r = minimize(f, [0.8, 0.3, np.log(0.25)], method='Nelder-Mead', options=dict(maxiter=250, xatol=1e-3, fatol=1e-5))
        if best is None or r.fun < best[0]: best = (r.fun, sig, r.x)
    PAR[wk] = best[1], best[2]
    print(f'semana {wk}: ajustado con {len(idx)} partidos, sigma set={best[1]} b_casa={best[2][0]:.2f} b_historial={best[2][1]:.2f} tau={np.exp(best[2][2]):.2f}')
def posterior(i, done):
    sig, x = PAR[min(51, max(47, week[i]))]; tb = tables(sig)
    lp = -0.5*((MU - prior_mean([i], sig, x[0], x[1])[0])/np.exp(x[2]))**2
    for s in done: lp = lp + tb['logS'][:, OIDX.get(s, OIDX[(11, 9) if s[0] > s[1] else (9, 11)])]
    w = np.exp(lp - lp.max()); return w/w.sum(), tb
def p_under(w, tb, kind, i_, j_, played, line):
    n = int(np.floor(line - played))
    if n < 0: return 0.0
    return float(w @ tb[kind][i_, j_][:, min(n, NP-1)])
pos = {m[2]: i for i, m in enumerate(M)}
# ---------- in-play and pre-match match totals on the C1 candidate table ----------
d = pd.read_pickle(D + 'd.pkl'); X = np.load(D + 'X.npy')
keep = (d.gid.map(pos).notna() & d.wk.isin([f'2026-W{w}' for w in range(47, 51)])).values
d = d[keep].reset_index(drop=True); X = X[keep]
pp = np.zeros(len(d)); memo = {}
for n, (g, sets, side, line) in enumerate(zip(d.gid.values, d.sets.values, d.side.values, d.line.values)):
    if (g, sets) not in memo:
        done = [tuple(map(int, s.split('-'))) for s in sets.split(';')] if sets else []
        w, tb = posterior(pos[g], done)
        memo[g, sets] = w, tb, sum(a > b for a, b in done), sum(a < b for a, b in done), sum(a+b for a, b in done)
    w, tb, i_, j_, played = memo[g, sets]
    u = p_under(w, tb, 'tot', i_, j_, played, line); pp[n] = u if side == 'under' else 1-u
pp = np.clip(pp, .005, .995); d['pp'] = pp
pickle.dump((PAR, theta), open(D + 'pp_par.pkl', 'wb'))
def logit(p): return np.log(p/(1-p))
def fit(tr, Z):
    mu = Z[tr].mean(0); sd = Z[tr].std(0); sd[sd == 0] = 1
    m = LogisticRegression(C=0.3, max_iter=2000).fit((Z[tr]-mu)/sd, d.y.values[tr]); return m, mu, sd
# features: C1; C1+PP; PP + house only (recalibration)
extra = np.stack([logit(pp), logit(pp) - X[:, 0]], 1).astype(np.float32)
VAR = {'azul (C1)': X, 'PP + casa': np.hstack([X[:, :1], extra, (d.side == 'under').values[:, None].astype(np.float32)]), 'azul + PP': np.hstack([X, extra])}
def scores(Z):
    out = {}
    for wk in (48, 49, 50):
        tr = ((d.wk < f'2026-W{wk}') & (d.wk >= '2026-W47')).values; te = (d.wk == f'2026-W{wk}').values
        m, mu, sd = fit(tr, Z); q = d[te][['gid', 't', 'wk', 'day', 'side', 'line', 'price', 'y', 'imp', 'k']].copy()
        q['p'] = m.predict_proba((Z[te]-mu)/sd)[:, 1]; out[wk] = q
    return out
SC = {n: scores(Z) for n, Z in VAR.items()}
SC['PP solo'] = {wk: q.assign(p=d.pp.values[(d.wk == f'2026-W{wk}').values]) for wk, q in SC['azul (C1)'].items()}
ll = lambda p, y: -np.mean(y*np.log(p) + (1-y)*np.log(1-p))
print('\nPERDIDA LOGARITMICA (menor = predice mejor)')
for wk in (48, 49, 50):
    q = SC['azul (C1)'][wk]
    print(f'  W{wk} casa={ll(q.imp.values, q.y.values):.4f} ' + ' '.join(f'{n}={ll(np.clip(S[wk].p.values,.005,.995), S[wk].y.values):.4f}' for n, S in SC.items()))
def met(x, lab):
    x = x.sort_values('t'); u = np.where(x.y == 1, x.price-1, -1.0); c = s = 0
    for v in x.y: c = 0 if v else c+1; s = max(s, c)
    cum = np.r_[0, u.cumsum()]; dd = pd.Series(u).groupby(x.day.values).sum(); n = len(x)//10*10; b = x.y.values[:n].reshape(-1, 10).sum(1)
    print(f'  {lab:22s} n/d={len(x)/x.day.nunique():4.0f} gana={x.y.mean()*100:4.1f} rend={u.mean()*100:+5.1f} u/d={u.sum()/x.day.nunique():+5.1f} racha={s:2d} caida={(np.maximum.accumulate(cum)-cum).max():4.1f} 6de10={100*(b>=6).mean():.0f}% dias+={(dd>0).sum()}/{len(dd)} cuota={x.price.mean():.2f}')
PICKS = {}
def play(S, quota, prob_min=None):
    out = {}
    for prev, wk in ((48, 49), (49, 50)):
        a = S[prev].assign(ev=lambda q: q.p*q.price-1); b = S[wk].assign(ev=lambda q: q.p*q.price-1)
        if prob_min: a = a[a.p >= prob_min]; b = b[b.p >= prob_min]
        best = a.groupby('gid').ev.max(); thr = best.quantile(max(0, 1-quota*a.day.nunique()/len(best)))
        out[wk] = b[b.ev >= thr].sort_values(['t', 'ev'], ascending=[True, False]).drop_duplicates('gid')
    return out
for quota in (150, 50):
    print(f'\nAPUESTAS, cupo {quota}/dia')
    for n, S in SC.items():
        o = play(S, quota); PICKS[n, quota] = o
        for wk in (49, 50): met(o[wk], f'{n} W{wk}')
print('\nBUSCANDO MAS ACIERTO: exigir probabilidad minima (cupo 100)')
for n in ('azul (C1)', 'azul + PP'):
    for pm in (0.55, 0.60):
        o = play(SC[n], 100, pm)
        for wk in (49, 50): met(o[wk], f'{n} p>={pm:.2f} W{wk}')
pickle.dump(PICKS, open(D + 'pp_picks.pkl', 'wb'))
# ---------- pre-match: the other markets priced by PP alone ----------
rows = []
for i, m in enumerate(M):
    if week[i] not in PAR or week[i] > 50: continue
    q, sets = m[8], m[6]; w, tb = posterior(i, [])
    hp = sum(a for a, b in sets); ap = sum(b for a, b in sets)
    for mk, (G_, o_, u_, kind, real) in {'total': (17, 9, 10, 'tot', hp+ap), 'jug1': (15, 11, 12, 'home', hp), 'jug2': (62, 13, 14, 'away', ap)}.items():
        lad = {}
        for gg, t, P, C, B in q:
            if gg == G_ and P is not None and not B and C and C > 1: lad.setdefault(P, {})[t] = C
        for line, v in lad.items():
            if o_ not in v or u_ not in v or line == real: continue
            pu = p_under(w, tb, kind, 0, 0, 0, line)
            for side, price, p in (('under', v[u_], pu), ('over', v[o_], 1-pu)):
                if 1.5 <= price <= 2.7: rows.append((m[2], m[0], week[i], mk, side, price, p, int((real < line) == (side == 'under'))))
    od = {t: C for gg, t, P, C, B in q if gg == 1 and C and C > 1 and not B}
    if 1 in od and 3 in od:
        pw = float(w @ tb['win']); hw = sum(a > b for a, b in sets) == 4
        for side, price, p, y in (('home', od[1], pw, hw), ('away', od[3], 1-pw, not hw)):
            if 1.3 <= price <= 4: rows.append((m[2], m[0], week[i], 'ganador', side, price, p, int(y)))
r = pd.DataFrame(rows, columns=['gid', 't', 'wk', 'mk', 'side', 'price', 'p', 'y']); r['ev'] = r.p*r.price-1
r['u'] = np.where(r.y == 1, r.price-1, -1.0)
print('\nANTES DE EMPEZAR, PP SOLO (1 por partido y mercado): ventaja estimada minima')
for thr in (0.05, 0.10, 0.15):
    z = r[r.ev >= thr].sort_values('ev', ascending=False).drop_duplicates(['gid', 'mk'])
    print(f'  ev>={thr:.2f}'); print(z.groupby(['mk', 'wk']).agg(n=('u', 'size'), gana=('y', 'mean'), rend=('u', 'mean')).round(3).unstack().to_string())
print('\nCALIBRACION PP (dice -> ocurre), mercados de puntos')
z = r[r.mk != 'ganador']; print(z.groupby(pd.cut(z.p, [0, .4, .45, .5, .55, .6, .65, .7, 1]), observed=False).y.agg(['size', 'mean']).round(3).T.to_string())
# ---------- is the gain real? paired by betting day, W49+W50 ----------
def pool(n, q=150): return pd.concat(PICKS[n, q].values()).assign(u=lambda x: np.where(x.y == 1, x.price-1, -1.0))
rng = np.random.default_rng(0); base = pool('azul (C1)')
print('\nDIFERENCIA CONTRA LA AZUL (W49+W50, 150/dia), rango 90% remuestreando dias')
for n in ('azul + PP', 'PP solo'):
    o = pool(n); a = base.groupby('day')[['u', 'y']].sum().join(base.groupby('day').size().rename('n'))
    b = o.groupby('day')[['u', 'y']].sum().join(o.groupby('day').size().rename('n'))
    days = a.index.intersection(b.index); a, b = a.loc[days].values, b.loc[days].values
    i = rng.integers(0, len(days), (4000, len(days)))
    for col, lab in ((0, 'rendimiento'), (1, 'acierto')):
        diff_ = b[i, col].sum(1)/b[i, 2].sum(1) - a[i, col].sum(1)/a[i, 2].sum(1)
        print(f'  {n:10s} {lab:11s} {np.percentile(diff_, 5)*100:+.1f} a {np.percentile(diff_, 95)*100:+.1f} puntos')
    j = base[['gid', 'y']].merge(o[['gid', 'y']], on='gid', suffixes=('_a', '_b'))
    print(f'    partidos en comun {100*len(j)/len(o):.0f}% · correlacion ahi {j.y_a.corr(j.y_b):.2f} · cuando coinciden acierta la azul {j.y_a.mean()*100:.1f}%')
# ---------- unseen tape (after 13/12 22:06 UTC) ----------
import glob, io, orjson, zstandard as zstd
sys.path.insert(0, 'src')
from vectiq.feed.schema import parse_item
from vectiq.signals import laboratorio as LB
CUT = int(pd.Timestamp('2026-12-13 22:06:07').value // 10**6); recs = []
for f in sorted(glob.glob(D + 'new/*.jsonl.zst')):
    with open(f, 'rb') as fh, zstd.ZstdDecompressor().stream_reader(fh, read_across_frames=True) as rd:
        for line_ in io.BufferedReader(rd, 1 << 20):
            if b'Masters' not in line_: continue
            r_ = orjson.loads(line_)
            if r_['k'][0] == 'i' and r_['t'] > CUT: recs.append((r_['t'], r_['d']))
recs.sort(key=lambda x: x[0])
core = LB.Core(); core.players = {k: list(v) for k, v in __import__('json').loads(LB.MODEL_FILE.with_name('laboratorio_seed.json').read_text()).items()}
ends = sorted((m[1], m[2], sum(a+b for a, b in m[6])) for m in M if m[1] > CUT); e = 0; new = []
for t, dd_ in recs:
    while e < len(ends) and ends[e][0] <= t: core.final(ends[e][1], ends[e][2], t); e += 1
    s = parse_item(dd_, t)
    lad = [(q.line, q.selection, q.price, q.blocked) for q in s.quotes if q.scope == 'match' and q.market == 'total' and q.line is not None and q.price > 1]
    by = {}
    for ln, sel, pr_, bl in lad: by.setdefault(float(ln), {})[sel] = (pr_, bl)
    rows_ = core.snapshot(s.game_id, t, s.live, list(s.sets), sorted((ln, v['over'][0], v['under'][0], v['over'][1] or v['under'][1]) for ln, v in by.items() if 'over' in v and 'under' in v), s.league, s.home, s.away)
    new += rows_
final = {m[2]: sum(a+b for a, b in m[6]) for m in M}
new = [r_ for r_ in new if r_['gid'] in final and r_['gid'] in pos and final[r_['gid']] != r_['line']]
nd = pd.DataFrame({k: [r_[k] for r_ in new] for k in ('gid', 't', 'k', 'side', 'line', 'price', 'imp', 'sets')})
nd['y'] = [int((final[g] < l) == (s == 'under')) for g, s, l in zip(nd.gid, nd.side, nd.line)]; nd['day'] = 'x'
NX = np.array([r_['x'] for r_ in new], dtype=np.float32); npp = []
for g, sets, side, line in zip(nd.gid, nd.sets, nd.side, nd.line):
    done = [tuple(map(int, s.split('-'))) for s in sets.split(';')] if sets else []
    w, tb = posterior(pos[g], done)
    u = p_under(w, tb, 'tot', sum(a > b for a, b in done), sum(a < b for a, b in done), sum(a+b for a, b in done), line); npp.append(u if side == 'under' else 1-u)
npp = np.clip(np.array(npp), .005, .995); ne = np.stack([logit(npp), logit(npp) - NX[:, 0]], 1)
ALL = {'azul (C1)': (X, NX), 'azul + PP': (np.hstack([X, extra]), np.hstack([NX, ne]))}
print(f'\nDATOS NUNCA VISTOS: {nd.gid.nunique()} partidos, hasta {pd.to_datetime(nd.t.max() - 5*3600000, unit="ms")} hora Cuba')
def blind(n, p):
    prev = SC[n][50].assign(ev=lambda q: q.p*q.price-1); best = prev.groupby('gid').ev.max()
    thr = best.quantile(max(0, 1-150*prev.day.nunique()/len(best)))
    q = nd.assign(p=p); q['ev'] = q.p*q.price-1
    return q[q.ev >= thr].sort_values(['t', 'ev'], ascending=[True, False]).drop_duplicates('gid')
def line_(x, n): u = np.where(x.y == 1, x.price-1, -1.0); print(f'  {n:10s} n={len(x)} gana={x.y.mean()*100:.1f} rend={u.mean()*100:+.1f} unidades={u.sum():+.1f}')
for n, (Z, NZ) in ALL.items():
    m, mu, sd = fit(np.ones(len(d), bool), Z); line_(blind(n, m.predict_proba((NZ-mu)/sd)[:, 1]), n)
line_(blind('PP solo', npp), 'PP solo')
# ---------- agreement of two independent methods (C1 and PP solo), same match and side ----------
def agree(a, b, lab):
    j = a.merge(b[['gid', 'side']], on=['gid', 'side']); o = a[~a.gid.isin(j.gid)]
    for n, x in (('coinciden', j), ('solo azul', o)):
        u = np.where(x.y == 1, x.price-1, -1.0); c = s = 0
        for v in x.sort_values('t').y: c = 0 if v else c+1; s = max(s, c)
        print(f'  {lab:8s} {n:10s} n={len(x):4d} gana={x.y.mean()*100:.1f} rend={u.mean()*100:+.1f} racha={s}')
print('\nCOINCIDENCIA azul + punto-a-punto')
for wk in (49, 50): agree(PICKS['azul (C1)', 150][wk], PICKS['PP solo', 150][wk], f'W{wk}')
m, mu, sd = fit(np.ones(len(d), bool), X); agree(blind('azul (C1)', m.predict_proba((NX-mu)/sd)[:, 1]), blind('PP solo', npp), 'sin ver')
# ---------- CAUSAL version: at the very moment of the blue alert, does PP (same rung, same price) also see value? ----------
print('\nCOINCIDENCIA CAUSAL (en el mismo instante y cuota de la alerta azul)')
def thr_pp(prev):
    a = SC['PP solo'][prev].assign(ev=lambda q: q.p*q.price-1); best = a.groupby('gid').ev.max(); return best.quantile(max(0, 1-150*a.day.nunique()/len(best)))
ppm = d.set_index(['gid', 't', 'side', 'line']).pp; ppm = ppm[~ppm.index.duplicated()]
ppn = nd.assign(pp=npp).set_index(['gid', 't', 'side', 'line']).pp; ppn = ppn[~ppn.index.duplicated()]
m, mu, sd = fit(np.ones(len(d), bool), X); bl = blind('azul (C1)', m.predict_proba((NX-mu)/sd)[:, 1])
for lab, a, src, th in (('W49', PICKS['azul (C1)', 150][49], ppm, thr_pp(48)), ('W50', PICKS['azul (C1)', 150][50], ppm, thr_pp(49)), ('sin ver', bl, ppn, thr_pp(50))):
    v = src.reindex(pd.MultiIndex.from_frame(a[['gid', 't', 'side', 'line']])).values
    ok = v*a.price.values-1 >= th
    for n, x in (('con sello', a[ok]), ('sin sello', a[~ok])):
        u = np.where(x.y == 1, x.price-1, -1.0); c = s = 0
        for y_ in x.sort_values('t').y: c = 0 if y_ else c+1; s = max(s, c)
        w10 = x.sort_values('t').y.values; w10 = w10[:len(w10)//10*10].reshape(-1, 10).sum(1)
        print(f'  {lab:8s} {n} n={len(x):4d} gana={x.y.mean()*100:.1f} rend={u.mean()*100:+.1f} racha={s} bloques6de10={100*(w10>=6).mean():.0f}% cuota={x.price.mean():.2f}')
print('\nESPERAR A LOS DOS (se entra cuando avisa el segundo, con SU linea y cuota)')
for lab, a, b in (('W49', PICKS['azul (C1)', 150][49], PICKS['PP solo', 150][49]), ('W50', PICKS['azul (C1)', 150][50], PICKS['PP solo', 150][50]), ('sin ver', bl, blind('PP solo', npp))):
    j = a.merge(b[['gid', 'side', 't']], on=['gid', 'side'], suffixes=('', '_b'))
    both_ = pd.concat([a[a.gid.isin(j.gid)], b[b.gid.isin(j.gid)]]).merge(j[['gid', 'side']], on=['gid', 'side']).sort_values('t', kind='stable').drop_duplicates('gid', keep='last')
    u = np.where(both_.y == 1, both_.price-1, -1.0); c = s = 0
    for y_ in both_.y: c = 0 if y_ else c+1; s = max(s, c)
    print(f'  {lab:8s} n={len(both_):4d} gana={both_.y.mean()*100:.1f} rend={u.mean()*100:+.1f} racha={s} cuota={both_.price.mean():.2f}')
pickle.dump(dict(d=d, X=X, extra=extra, nd=nd, NX=NX, ne=ne), open(D + 'micro_base.pkl', 'wb'))
