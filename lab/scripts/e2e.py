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
