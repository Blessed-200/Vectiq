"""CIEGO REAL: cinta posterior al congelado (13/12 22:06 UTC) -> clase viva del repo, registrando TODAS las filas candidatas.
Luego se compara la política actual (primera fila con EV>=umbral) con la p-primero (primera fila con p>=p* y EV>=umbral)."""
import glob, io, pickle, sys, os, tempfile, orjson, zstandard as zstd, numpy as np, pandas as pd, json
sys.path.insert(0, 'src')
from vectiq.feed.schema import parse_item
from vectiq.signals.lab_live import LabLive
from vectiq.signals import laboratorio as L
cand = []; cur = {}
orig = L.Model.pick
def spy(self, rows, pmin=0.0):
    for r in rows:
        if pmin: continue
        p = self.prob(r['x']); cand.append((cur['gid'], cur['t'], r['k'], r['side'], r['line'], r['price'], p))
    return orig(self, rows, pmin)
L.Model.pick = spy
recs = []
for f in sorted(glob.glob('/home/claude/data/new/*.jsonl.zst')):
    with open(f, 'rb') as fh, zstd.ZstdDecompressor().stream_reader(fh, read_across_frames=True) as rd:
        for line in io.BufferedReader(rd, 1 << 20):
            if b'Masters' not in line: continue
            try: r = orjson.loads(line)
            except Exception: continue
            if r['k'][0] == 'i': recs.append((r['t'], r['d']))
recs.sort(key=lambda x: x[0])
CUT = int(pd.Timestamp('2026-12-13 22:06:07').value // 10**6)
lab = LabLive(os.path.join(tempfile.mkdtemp(), 'lab.sqlite'), token='x', chat_id='1', send=lambda t, c: 1, updates=lambda o: [])
fin = {}
for t, d in recs:
    s = parse_item(d, t)
    if t <= CUT: continue
    cur['gid'] = s.game_id; cur['t'] = t
    lab.observe(s)
    done = L.done_sets(s.sets)
    if max(s.sets_won) >= 4 and len(done) == sum(s.sets_won): fin[s.game_id] = sum(a + b for a, b in done)
c = pd.DataFrame(cand, columns=['gid', 't', 'k', 'side', 'line', 'price', 'p']); c['ev'] = c.p * c.price - 1
c['final'] = c.gid.map(fin); c = c[c.final.notna()].copy()
c['y'] = np.where(c.side == 'under', c.final < c.line, c.final > c.line).astype(int); c = c[c.final != c.line]
c['day'] = pd.to_datetime(c.t, unit='ms').dt.strftime('%m-%d')
c.to_pickle('/home/claude/data/ciego_cands.pkl'); print('filas candidatas liquidables', len(c), 'partidos', c.gid.nunique(), c.day.value_counts().sort_index().to_dict())
# ---- paridad: la rama AZUL-P de la clase viva contra la política offline sobre las mismas filas
pb = pd.read_sql('select game_id,ts_ms,side,line,prob,same_blue,result from pbets', lab.db)
off = c[(c.p >= 0.576) & (c.ev >= lab.model.threshold)].sort_values(['t', 'ev'], ascending=[True, False]).drop_duplicates('gid')
j = pb.merge(off[['gid', 't', 'side', 'line']].rename(columns={'gid': 'game_id', 't': 'ts_ms'}), on=['game_id', 'ts_ms', 'side', 'line'])
print('AZUL-P viva: %d apuestas | offline (liquidables): %d | idénticas (partido, instante, lado, línea): %d | misma que la azul: %d' % (len(pb), len(off), len(j), int(pb.same_blue.sum())))
print(lab.summary(table='pbets'), lab.summary())
