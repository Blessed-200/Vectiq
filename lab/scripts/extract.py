"""Tape -> compact per-shard pickles (Masters TT only), using the repo's own parser."""
import sys, glob, os, pickle, orjson
sys.path.insert(0,'/home/claude/vectiq/src')
import zstandard as zstd, io
from multiprocessing import Pool
from vectiq.feed.schema import parse_item

def one(path):
    out=f'/home/claude/data/ex/{os.path.basename(path)[:-10]}.pkl'
    if os.path.exists(out): return 0
    rows=[]; bad=0
    with open(path,'rb') as fh, zstd.ZstdDecompressor().stream_reader(fh,read_across_frames=True) as rd:
        try:
            for line in io.BufferedReader(rd,1<<20):
                if b'Masters' not in line: continue
                try:
                    r=orjson.loads(line)
                    s=parse_item(r['d'],r['t'])
                except Exception: bad+=1; continue
                if 'masters' not in (s.league or '').lower() and 'Masters' not in s.league_en: continue
                lad={}
                for q in s.quotes:
                    if q.scope=='match' and q.market=='total' and q.line is not None and q.price>1:
                        lad.setdefault(float(q.line),{})[q.selection]=(q.price,q.blocked)
                L=tuple(sorted((ln,v['over'][0],v['under'][0],v['over'][1] or v['under'][1]) for ln,v in lad.items() if 'over' in v and 'under' in v))
                w={q.selection:q.price for q in s.quotes if q.scope=='match' and q.market=='winner' and not q.blocked}
                rows.append((s.game_id,r['t'],r['k'][0],s.live,s.best_of,tuple(s.sets),s.sets_won,L,w.get('home'),w.get('away'),s.league,s.league_id,s.home,s.away,s.start_ts))
        except zstd.ZstdError: bad+=1
    pickle.dump((rows,bad),open(out,'wb'),protocol=4)
    return len(rows)

if __name__=='__main__':
    fs=sorted(glob.glob('/home/claude/data/tape/*.jsonl.zst'))
    with Pool(2) as p:
        n=sum(p.imap_unordered(one,fs,chunksize=2))
    open('/home/claude/data/ex.done','w').write(str(n))
