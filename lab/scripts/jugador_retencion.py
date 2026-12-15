import glob,io,os,pickle,multiprocessing as mp,numpy as np,pandas as pd,orjson,zstandard as z
p=pd.read_pickle('/home/claude/data/jug_150.pkl')
want={}
for r in p.itertuples(): want[r.g]=(15 if r.pl==1 else 62,(11 if r.pl==1 else 13)+(r.side=='over'),r.line,r.t,r.price)
def one(f):
    out={}
    with open(f,'rb') as fh, z.ZstdDecompressor().stream_reader(fh,read_across_frames=True) as rd:
        for line in io.BufferedReader(rd,1<<20):
            if b'Masters' not in line: continue
            r=orjson.loads(line)
            if r['k'][0]!='i': continue
            d=r['d']; g=d['I']
            w=want.get(g)
            if not w or not (w[3]<r['t']<=w[3]+310000): continue
            G,T,P,t0,price=w
            es=list(d.get('E') or [])+[e for a in (d.get('AE') or []) for e in (a.get('ME') or [])]
            now=next((e['C'] for e in es if e.get('G')==G and e.get('T')==T and e.get('P')==P and not e.get('B')),None)
            pts=sum((s.get('Value') or {}).get('S1',0)+(s.get('Value') or {}).get('S2',0) for s in ((d.get('SC') or {}).get('PS') or []))
            out.setdefault(g,[]).append((r['t']-t0,now,pts))
    return out
if __name__=='__main__':
    files=sorted(set(glob.glob('/home/claude/data/tape/*.jsonl.zst')+glob.glob('/home/claude/data/new/*.jsonl.zst')))
    files=[f for f in files if os.path.basename(f)[:10]>='2026-11-22']
    seq={}
    with mp.Pool(2) as pool:
        for o in pool.map(one,files):
            for g,v in o.items(): seq.setdefault(g,[]).extend(v)
    print('UNDER por jugador: ¿sigue la misma linea y cuota despues del aviso?')
    for secs in (30,120,300):
        n=ok=same=0; keep=[]
        for r in p.itertuples():
            v=sorted(x for x in seq.get(r.g,[]) if x[0]>=secs*1000-4000)
            if not v: continue
            n+=1; now=v[0][1]; good=now is not None and now>=r.price-0.03
            ok+=good; keep.append((r.g,good))
        k=dict(keep); q=p[p.g.map(k).fillna(False).astype(bool)]
        u=np.where(q.y==1,q.price-1,-1)
        print(f'  {secs:3d}s: disponible {100*ok/n:.0f}% (n={n}); rendimiento de las que siguen {u.mean()*100:+.1f}%')
    b=pd.read_pickle('/home/claude/data/c1_picks.pkl')
    q=p[p.g.isin(b.gid)&(p.wk>=48)]
    print(f'solapamiento con la azul: {100*len(q)/len(p[p.wk>=48]):.0f}% de estos partidos tambien los avisa la azul; rend aparte {np.where(p[~p.g.isin(b.gid)].y==1,p[~p.g.isin(b.gid)].price-1,-1).mean()*100:+.1f}%')
    cut=pd.Timestamp('2026-12-13 22:06').value//10**6
    z_=p[p.t>cut]; print('sin ver (13/12 17h en adelante, Cuba): n',len(z_),'gana',round(z_.y.mean()*100,1),'rend',round(np.where(z_.y==1,z_.price-1,-1).mean()*100,1))
