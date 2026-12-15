"""End to end: raw tape after the freeze -> repo parser -> the exact live class; compare with the offline simulation."""
import glob, io, pickle, sys, time, orjson, zstandard as zstd, pandas as pd, tempfile, os
sys.path.insert(0, 'src')
from vectiq.feed.schema import parse_item
from vectiq.signals.lab_live import LabLive
from vectiq.signals import laboratorio as L
recs = []
for f in sorted(glob.glob('/home/claude/data/new/*.jsonl.zst')):
    with open(f, 'rb') as fh, zstd.ZstdDecompressor().stream_reader(fh, read_across_frames=True) as rd:
        for line in io.BufferedReader(rd, 1 << 20):
            if b'Masters' not in line: continue
            r = orjson.loads(line)
            if r['k'][0] == 'i': recs.append((r['t'], r['d']))
recs.sort(key=lambda x: x[0])
CUT = int(pd.Timestamp('2026-12-13 22:06:07').value // 10**6)
sent = []
lab = LabLive(os.path.join(tempfile.mkdtemp(), 'lab.sqlite'), token='x', chat_id='1', send=lambda t, c: sent.append(t) or 1, updates=lambda o: [])
last = {}; t0 = time.time()
for t, d in recs:
    s = parse_item(d, t)
    if t <= CUT: continue
    lab.observe(s); last[s.game_id] = s
    done = L.done_sets(s.sets)
    if max(s.sets_won) >= 4 and len(done) == sum(s.sets_won): lab.final(s.game_id, sum(a+b for a, b in done))
    lab.db.commit() if False else None
B, BL = pickle.load(open('/home/claude/data/bets.pkl', 'rb'))
sim = BL[BL.curve == 'azul']; got = pd.read_sql('select * from bets', lab.db)
m = got.merge(sim[['gid', 'side', 'line']].rename(columns={'gid': 'game_id'}), on=['game_id', 'side', 'line'])
print(f'bot: {len(got)} apuestas ({len(sent)} mensajes) · simulador: {len(sim)} liquidadas · coinciden {len(m)}')
print(lab.summary()); print(sent[0]); print(f'{(time.time()-t0)/len(recs)*1000:.2f} ms por registro')

# ---- SELECTA: live path against the bench scoring with the same frozen file
import numpy as np
exec(open('lab/scripts/selecta_exportar.py').read().split("print('paridad")[0])
md = SL.Model.load(); NZ = np.hstack([NA, NV]); q = nd[['gid', 't', 'side', 'line', 'price', 'y']].copy()
q['p'] = [md.prob(v) for v in NZ]; q['ev'] = q.p*q.price-1
off = q[q.ev >= md.threshold].sort_values(['t', 'ev'], ascending=[True, False]).drop_duplicates('gid')
live = pd.read_sql('select * from sbets', lab.db)
j = live.merge(off[['gid', 'side']].rename(columns={'gid': 'game_id'}), on=['game_id', 'side'])
print(f'SELECTA bot={len(live)} banco={len(off)} mismo partido y lado={len(j)}')
print(lab.summary(table='sbets'))
inb = live.game_id.isin(nd.gid)
print('del bot, en partidos que el banco tambien evaluo:', int(inb.sum()), '· coinciden', len(j), '· fuera del banco', int((~inb).sum()), 'de ellas ganadas', int((live[~inb].result == 'W').sum()), 'de', int(live[~inb].result.isin(['W', 'L']).sum()))
jj = live.merge(q[['gid', 't', 'side', 'line', 'p']].rename(columns={'gid': 'game_id', 't': 'ts_ms', 'p': 'p_off'}), on=['game_id', 'ts_ms', 'side', 'line'])
dif = (jj.prob - jj.p_off)
print('misma foto en ambos:', len(jj), '· diferencia de probabilidad mediana %.4f, p90 %.4f, sesgo %+.4f' % (dif.abs().median(), dif.abs().quantile(.9), dif.mean()))
# feature-level comparison on the worst case
lab2 = LabLive(os.path.join(tempfile.mkdtemp(), 'l.sqlite'), token='x', chat_id='1', send=lambda t, c: 1, updates=lambda o: [])
grab = {}; orig = lab2.smodel.features
def feat(r, ph, diff, micro):
    v = orig(r, ph, diff, micro); grab[r['gid'], r['t'], r['side'], r['line']] = v; return v
lab2.smodel.features = feat
for t, d_ in recs:
    s = parse_item(d_, t)
    if t <= CUT: continue
    lab2.observe(s); from vectiq.signals import laboratorio as LB_; done = LB_.done_sets(s.sets)
    if max(s.sets_won) >= 4 and len(done) == sum(s.sets_won): lab2.final(s.game_id, sum(a+b for a, b in done), done)
idx = {k: n for n, k in enumerate(zip(nd.gid, nd.t, nd.side, nd.line))}
D_ = np.array([np.abs(v - NZ[idx[k]]) for k, v in grab.items() if k in idx])
names_ = [f'c1_{i}' for i in range(A.shape[1]-2)] + ['pp', 'pp_menos_casa'] + [f'micro{i}' for i in range(20)]
print('filas comparadas', len(D_)); print({names_[i]: (round(float((D_[:, i] > 1e-3).mean()), 3), round(float(D_[:, i].mean()), 4)) for i in range(D_.shape[1]) if (D_[:, i] > 1e-3).mean() > 0.01})
