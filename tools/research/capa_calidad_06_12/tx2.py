import zstandard as zs, json, io, os, sys, pickle, time
from multiprocessing import Pool
TD='../tape/'
GR=(2,15,62,17)
def proc(f):
    G={}
    t=io.TextIOWrapper(zs.ZstdDecompressor().stream_reader(open(TD+f,'rb')),encoding='utf8')
    for l in t:
        if '"k":"item"' not in l[:40]: continue
        r=json.loads(l); d=r['d']
        if d.get('SE')!='Table Tennis' or 'Masters' not in (d.get('LE') or d.get('L') or ''): continue
        g=G.get(d['I'])
        if g is None: g=G[d['I']]={'lg':d.get('LE') or d.get('L'),'start':d.get('S'),'q':{},'tl':0}
        sc=d.get('SC') or {}
        pre=r['t']/1000 < (d.get('S') or 9e12)
        if pre:
            for e in (d.get('E') or []):
                if e.get('G') in GR and 'P' in e: g['q'].setdefault((e['G'],e['P']),{}).setdefault(e['T'],e['C'])
            for a in (d.get('AE') or []):
                if a.get('G') in GR:
                    for e in a.get('ME') or []:
                        if 'P' in e: g['q'].setdefault((a['G'],e['P']),{}).setdefault(e['T'],e['C'])
        ps=[(x['Value'].get('S1',0),x['Value'].get('S2',0)) for x in (sc.get('PS') or [])]
        g['last']=ps; g['tl']=r['t']; g['fs']=(sc.get('FS',{}).get('S1',0),sc.get('FS',{}).get('S2',0))
    return G
if __name__=='__main__':
    fs=sorted(x for x in os.listdir(TD) if x.endswith('.zst') and '2026-11-05'<=x[:10]<='2026-11-24'); A={}
    with Pool(2) as p:
        for G in p.imap(proc,fs):
            for k,v in G.items():
                a=A.get(k)
                if a is None: A[k]=v
                else:
                    for kk,vv in v['q'].items(): 
                        for tt,cc in vv.items(): a['q'].setdefault(kk,{}).setdefault(tt,cc)
                    if v['tl']>=a['tl']: a.update({x:v[x] for x in ('last','tl','fs')})
    pickle.dump(A,open('tx2.pkl','wb')); print('listo',len(A))
