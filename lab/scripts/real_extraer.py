"""REAL etapa A: de las piezas del release `real` saca por partido (meta, escalera completa por ventana _off, resultado oficial, último estado visto).
Salida: /home/claude/data/real_m.pkl  {gid: {'sp','le','o1','o2','S','off':{480/120/12:{(G,T,P):C}}, 'res':(score,sportId,champ), 'last_sc':SC}}"""
import glob, io, sys, pickle, collections
import orjson, zstandard as z
fs = sorted(glob.glob('/home/claude/data/real_raw/x/**/*.zst', recursive=True))
M = {}; RES = {}
for f in fs:
    with open(f, 'rb') as fh, z.ZstdDecompressor().stream_reader(fh, read_across_frames=True) as rd:
        for line in io.BufferedReader(rd, 1 << 20):
            try: o = orjson.loads(line)
            except Exception: continue
            k = o['k']; d = o['d']
            if k == 'result':
                for it in d['payload'].get('items', []): RES[it['id']] = (it.get('score'), it.get('sportId'), it.get('champName'), it.get('opp1'), it.get('opp2'), it.get('dateStart'))
                continue
            if k in ('item', 'line', 'game', 'gone'):
                gid = int(o['id']) if not isinstance(o['id'], int) else o['id']
                m = M.setdefault(gid, {'off': {}, 'first_t': o['t']})
                if k != 'gone':
                    m.setdefault('sp', d.get('_sp')); m['le'] = d.get('LE') or d.get('L') or m.get('le'); m['o1'] = d.get('O1') or m.get('o1'); m['o2'] = d.get('O2') or m.get('o2')
                    m['S'] = d.get('S') or m.get('S')
                if k == 'game' and '_off' in d:
                    lad = {}
                    for ge in d.get('GE') or []:
                        for col in ge.get('E') or []:
                            for e in col:
                                if 'C' in e and not e.get('B'): lad[(e['G'], e['T'], e.get('P'))] = e['C']
                    m['off'][d['_off']] = (o['t'], lad)
                if k in ('item', 'game'): m['last_sc'] = d.get('SC') or m.get('last_sc')
                if k == 'gone': m['last_sc'] = d.get('SC') or m.get('last_sc'); m['gone'] = True
for gid, m in M.items():
    if gid in RES: m['res'] = RES[gid]
pickle.dump(M, open('/home/claude/data/real_m.pkl', 'wb'))
print('partidos', len(M), 'con escalera', sum(1 for m in M.values() if m['off']), 'con resultado', sum(1 for m in M.values() if 'res' in m), 'ambos', sum(1 for m in M.values() if m['off'] and 'res' in m))
c = collections.Counter(); c2 = collections.Counter(); c3 = collections.Counter()
for m in M.values():
    if m['off']: c[m.get('sp')] += 1
    if m['off'] and 'res' in m: c2[m.get('sp')] += 1
    for k in m['off']: c3[k] += 1
print('con escalera por deporte', dict(c)); print('con escalera y resultado', dict(c2)); print('por ventana', dict(c3))
