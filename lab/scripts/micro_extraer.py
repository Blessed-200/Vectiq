"""State of EVERY house market for each candidate match, stored when it changes (causal look-ups later)."""
import glob, io, os, pickle, multiprocessing as mp, orjson, zstandard as z
D = '/home/claude/data/'
b = pickle.load(open(D + 'micro_base.pkl', 'rb')); WANT = set(b['d'].gid) | set(b['nd'].gid); del b
def devig(u, o): return round((1/u)/(1/u+1/o), 4)
def one(f):
    out, last = {}, {}
    with open(f, 'rb') as fh, z.ZstdDecompressor().stream_reader(fh, read_across_frames=True) as rd:
        for line in io.BufferedReader(rd, 1 << 20):
            if b'Masters' not in line: continue
            r = orjson.loads(line)
            if r['k'][0] != 'i': continue
            d = r['d']; g = d['I']
            if g not in WANT: continue
            es = list(d.get('E') or []) + [e for a in (d.get('AE') or []) for e in (a.get('ME') or [])]
            m = {}
            for e in es:
                if e.get('B') or not e.get('C') or e['C'] <= 1: continue
                m.setdefault(e.get('G'), {}).setdefault(e.get('P'), {})[e.get('T')] = e['C']
            w = m.get(1, {}).get(None, {}); pw = devig(w[1], w[3]) if 1 in w and 3 in w else None
            def lad(G, o, u): return tuple(sorted((p, devig(v[u], v[o])) for p, v in m.get(G, {}).items() if p is not None and o in v and u in v))
            def main(l): return min(l, key=lambda x: abs(x[1]-.5))[0] if l else None
            hc = [(abs(p or 0), abs(devig(v[7], v[8]) - .5)) for p, v in m.get(2, {}).items() if 7 in v and 8 in v]
            st = (pw, min(hc, key=lambda x: x[1])[0] if hc else None, main(lad(15, 11, 12)), main(lad(62, 13, 14)), lad(17, 9, 10))
            if last.get(g) != st:
                last[g] = st; out.setdefault(g, []).append((r['t'],) + st)
    return out
if __name__ == '__main__':
    files = sorted(set(glob.glob(D + 'tape/*.jsonl.zst') + glob.glob(D + 'new/*.jsonl.zst')))
    files = [f for f in files if os.path.basename(f)[:10] >= '2026-11-16']
    S = {}
    with mp.Pool(os.cpu_count()) as p:
        for o in p.map(one, files):
            for g, v in o.items(): S.setdefault(g, []).extend(v)
    for v in S.values(): v.sort(key=lambda x: x[0])
    pickle.dump(S, open(D + 'micro.pkl', 'wb'))
    print('archivos', len(files), 'partidos', len(S), 'cambios', sum(map(len, S.values())))
