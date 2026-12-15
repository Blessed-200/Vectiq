"""TT mercados POR SET (sub-partidos de GetGameZip, SG): total de puntos del set (G4 T9/T10), ganador del set (G1) y totales por jugador del set (G5/G6).
Por (partido, set): primera y última instantánea con el mercado ABIERTO (B falso). Sin filtros por resultado."""
import glob, io, os, sys, pickle, multiprocessing as mp
import orjson, zstandard as z
def rd_file(f):
    out = {}
    with open(f, 'rb') as fh, z.ZstdDecompressor().stream_reader(fh, read_across_frames=True) as rd:
        for line in io.BufferedReader(rd, 1 << 20):
            if b'Masters' not in line or b'"SG"' not in line: continue
            try: r = orjson.loads(line)
            except Exception: continue
            if r['k'][0] != 'g': continue
            d = r['d']; gid = d.get('I') or r['id']
            lg = d.get('L') or d.get('LE')
            sc = d.get('SC') or {}; ps = sc.get('PS') or []
            pts = sum((p.get('Value') or {}).get('S1', 0) + (p.get('Value') or {}).get('S2', 0) for p in ps)
            nset = len(ps)
            for sg in d.get('SG') or []:
                pn = sg.get('PN') or ''
                try: k = int(pn.split()[0])
                except Exception: continue
                lad = []; blocked = True
                for ge in sg.get('GE') or []:
                    for row in ge.get('E') or []:
                        for e in row:
                            if e.get('G') in (1, 4, 5, 6) and 'C' in e:
                                lad.append((e['G'], e['T'], e.get('P'), e['C'], bool(e.get('B'))))
                if not lad or all(x[4] for x in lad): continue
                key = (gid, k); rec = out.get(key)
                snap = (r['t'], pts, nset, tuple(x[:4] for x in lad if not x[4]))
                if rec is None: out[key] = [lg, snap, snap]
                else: rec[2] = snap
    return out
if __name__ == '__main__':
    files = sorted(set(glob.glob('/home/claude/data/tape/*.jsonl.zst') + glob.glob('/home/claude/data/new/*.jsonl.zst')))
    files = [f for f in files if os.path.basename(f)[:10] >= '2026-11-02']
    print(len(files), file=sys.stderr)
    S = {}
    with mp.Pool(2) as p:
        for o in p.imap(rd_file, files, chunksize=4):
            for k, v in o.items():
                if k not in S: S[k] = v
                else:
                    if v[1][0] < S[k][1][0]: S[k][1] = v[1]
                    if v[2][0] > S[k][2][0]: S[k][2] = v[2]; 
    pickle.dump(S, open('/home/claude/data/sets_mkt.pkl', 'wb'))
    print('sub-partidos con mercado abierto', len(S))
