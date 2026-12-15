import glob,io,os,sys,pickle,multiprocessing as mp
import orjson, zstandard as z
def rd_file(f):
    first,last={},{}
    with open(f,'rb') as fh, z.ZstdDecompressor().stream_reader(fh,read_across_frames=True) as rd:
        for line in io.BufferedReader(rd,1<<20):
            if b'Masters' not in line: continue
            r=orjson.loads(line)
            if r['k'][0]!='i': continue
            d=r['d']; g=d['I']; sc=d.get('SC') or {}; ps=sc.get('PS') or []
            fs=sc.get('FS') or {}
            if max(fs.get('S1',0),fs.get('S2',0))>=4:
                last[g]=(r['t'],ps)
            pts=sum((p.get('Value') or {}).get('S1',0)+(p.get('Value') or {}).get('S2',0) for p in ps)
            if pts==0 and g not in first:
                q=[(e.get('G'),e.get('T'),e.get('P'),e.get('C'),bool(e.get('B'))) for e in (d.get('E') or [])]
                q+=[(e.get('G'),e.get('T'),e.get('P'),e.get('C'),bool(e.get('B'))) for a in (d.get('AE') or []) for e in (a.get('ME') or [])]
                if any(x[0] in (15,62) for x in q): first[g]=(r['t'],q,d.get('L'),str(d.get('O1E') or d.get('O1') or ''),str(d.get('O2E') or d.get('O2') or ''))
    return first,last
files=sorted(set(glob.glob('/home/claude/data/tape/*.jsonl.zst')+glob.glob('/home/claude/data/new/*.jsonl.zst')))
files=[f for f in files if os.path.basename(f)[:10]>='2026-11-02']
print(len(files),os.path.basename(files[0]) if files else glob.glob('/home/claude/data/tape/*')[:3],file=sys.stderr)
F,L={},{}
with mp.Pool(os.cpu_count()) as p:
    for first,last in p.map(rd_file,files):
        for g,v in first.items():
            if g not in F or v[0]<F[g][0]: F[g]=v
        L.update(last)
pickle.dump((F,L),open('/home/claude/data/otros.pkl','wb'))
print('partidos con totales individuales',len(F),'con final',len(set(F)&set(L)))
