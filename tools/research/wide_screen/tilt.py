"""Walk-forward 'tilt' in Esoccer totals: line minus the league's past mean final total (past games only). Is Under better when the line is high vs the league's own history?"""
import sys,pickle,collections,statistics,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('GR.pkl','rb'))
def central(m):
    po={p:c for (g,t,p),c in m.items() if g==17 and t==9 and p is not None}; pu={p:c for (g,t,p),c in m.items() if g==17 and t==10 and p is not None}
    both=[(abs(po[p]-pu[p]),p,po[p],pu[p]) for p in po if p in pu]
    return min(both)[1:] if both else None
def ladd(m,tot):
    ds=[]
    for (g,t,p),cu in m.items():
        if g==17 and t==10 and p is not None and (17,9,p) in m and tot!=p:
            co=m[(17,9,p)]; q=(1/cu)/((1/cu)+(1/co)); ds.append((1.0 if tot<p else 0.0)-q)
    return sum(ds)/len(ds) if ds else None
ev=[]
for gid,g in G.items():
    if g.get('sp')!=85 or gid not in R or not g.get('open'): continue
    ps=wlib.parse_score(R[gid]['score'])
    if not ps: continue
    c=central(g['open'][2])
    if not c: continue
    tot=ps[0]+ps[1]; d=ladd(g['open'][2],tot)
    if d is None: continue
    p,co,cu=c
    ev.append((g['open'][0],g['le'],p,tot,d,0.0 if tot==p else (cu-1 if tot<p else -1.0)))
ev.sort()
hist=collections.defaultdict(list); out=[]
for t0,le,p,tot,d,u in ev:
    h=hist[le]
    if len(h)>=25: out.append((t0,le,p-statistics.mean(h[-100:]),d,u))
    h.append(tot)
print('Esoccer games with tilt',len(out))
def rep(name,rows):
    if len(rows)<30: return
    n=len(rows); d=[r[3] for r in rows]; u=[r[4] for r in rows]
    zd=statistics.mean(d)/((statistics.pstdev(d) or 1e-9)/math.sqrt(n)); zu=statistics.mean(u)/((statistics.pstdev(u) or 1e-9)/math.sqrt(n))
    print(f"{name:34s} N={n:5d} calibration d={statistics.mean(d)*100:+5.1f}pp z={zd:+4.1f} | UnderROI={statistics.mean(u)*100:+6.1f}% z={zu:+4.1f}")
c=int(len(out)*0.6); disc,hold=out[:c],out[c:]
qs=statistics.quantiles([r[2] for r in disc],n=4)
print('tilt quartile cuts (from discovery):',[round(x,2) for x in qs])
def bucket(t): return 0 if t<=qs[0] else 1 if t<=qs[1] else 2 if t<=qs[2] else 3
for name,rows in (('DISCOVERY',disc),('HOLDOUT',hold)):
    print(name)
    for b,lab in enumerate(('Q1 line far BELOW league mean','Q2','Q3','Q4 line far ABOVE league mean')):
        rep('  '+lab,[r for r in rows if bucket(r[2])==b])
    rep('  Q4 only, tilt>=+0.8 goals',[r for r in rows if r[2]>=0.8])
