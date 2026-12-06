import zstandard as zs, json, io, os, sys, pickle, time
from multiprocessing import Pool
TD='../tape/'
def proc(f):
    G={}
    t=io.TextIOWrapper(zs.ZstdDecompressor().stream_reader(open(TD+f,'rb')),encoding='utf8')
    for l in t:
        if '"k":"item"' not in l[:40]: continue
        r=json.loads(l); d=r['d']
        if d.get('SE')!='Table Tennis': continue
        g=G.get(d['I'])
        if g is None: g=G[d['I']]={'lg':d.get('LE') or d.get('L'),'o1':d.get('O1E'),'o2':d.get('O2E'),'start':d.get('S'),'t0':r['t'],'lad':None,'ladt':None}
        sc=d.get('SC') or {}
        # escalera de totales (G=17): over T9 / under T10 por línea, de E y AE
        q={}
        for e in (d.get('E') or []):
            if e.get('G')==17 and 'P' in e: q.setdefault(e['P'],{})[e['T']]=e['C']
        for a in (d.get('AE') or []):
            if a.get('G')==17:
                for e in a.get('ME') or []:
                    if 'P' in e: q.setdefault(e['P'],{})[e['T']]=e['C']
        lad=sorted((p,v[9],v[10]) for p,v in q.items() if 9 in v and 10 in v)
        pre=(sc.get('SLS') or '').startswith('Esperando') or sc.get('CP',1)==1 and not (sc.get('PS') and sc['PS'][0].get('Value',{}).get('S1'))
        if lad and g['lad'] is None and r['t']/1000 < (d.get('S') or 9e12): g['lad']=lad; g['ladt']=r['t']
        ps=[(x['Value'].get('S1',0),x['Value'].get('S2',0)) for x in (sc.get('PS') or [])]
        g['last']=ps; g['tl']=r['t']; g['fs']=(sc.get('FS',{}).get('S1',0),sc.get('FS',{}).get('S2',0)); g['sls']=sc.get('SLS')
    return G
if __name__=='__main__':
    fs=sorted(x for x in os.listdir(TD) if x.endswith('.zst') and '2026-11-05'<=x[:10]<='2026-11-24')
    if len(sys.argv)>1: fs=fs[:int(sys.argv[1])]
    t=time.time(); A={}
    with Pool(2) as p:
        for i,G in enumerate(p.imap(proc,fs)):
            for k,v in G.items():
                a=A.get(k)
                if a is None: A[k]=v
                else:
                    if a['lad'] is None and v['lad'] is not None: a['lad']=v['lad']; a['ladt']=v['ladt']
                    if v['tl']>=a['tl']: a.update({x:v[x] for x in ('last','tl','fs','sls')})
            if i%40==0: print(i,len(fs),round(time.time()-t),len(A),flush=True)
    pickle.dump(A,open('tx.pkl','wb')); print('listo',len(A),round(time.time()-t))
