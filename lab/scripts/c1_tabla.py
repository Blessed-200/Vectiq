"""Stream the whole tape, in time order, through the live class (laboratorio.Core) and build the candidate table."""
import pickle, sys, time, numpy as np
sys.path.insert(0, 'src')
from vectiq.signals import laboratorio as L
G, meta, F = pickle.load(open('/home/claude/data/games.pkl', 'rb'))
ev = []
for g, seq in G.items():
    for t, kind, live, sets, sw, lad in seq:
        if kind == 'i' and lad:
            ev.append((t, 1, g, (live, sets, lad)))
    if F[g]:
        ev.append((seq[-1][0] + 60000, 0, g, None))
ev.sort(key=lambda e: (e[0], e[1]))
core = L.Core(); rows = []
for t, typ, g, v in ev:
    if typ == 0:
        core.final(g, F[g], t - 60000); continue
    lg, lid, home, away, st, bo = meta[g]
    for r in core.snapshot(g, t, v[0], v[1], v[2], lg, home, away):
        r['final'] = F[g]; rows.append(r)
pickle.dump((rows, core.players), open('/home/claude/data/c1_rows.pkl', 'wb'))
print(len(rows), 'rows', len({r['gid'] for r in rows}), 'games', len(core.players), 'players')
