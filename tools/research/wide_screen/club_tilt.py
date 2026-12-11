import sys,pickle,collections,statistics,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('GR.pkl','rb')); N=pickle.load(open('NAMES85.pkl','rb'))
def central(m):
    po={p:c for (g,t,p),c in m.items() if g==17 and t==9 and p is not None}; pu={p:c for (g,t,p),c in m.items() if g==17 and t==10 and p is not None}
    both=[(abs(po[p]-pu[p]),p,po[p],pu[p]) for p in po if p in pu]
    return min(both)[1:] if both else None
ev=[]
for gid,g in G.items():
    if g.get('sp')!=85 or gid not in R or not g.get('open') or gid not in N: continue
    ps=wlib.parse_score(R[gid]['score'])
    if not ps: continue
    c=central(g['open'][2])
    if not c: continue
    p,co,cu=c; tot=ps[0]+ps[1]
    ev.append((g['open'][0],g['le'],N[gid][2],N[gid][3],tot-p,0.0 if tot==p else (cu-1 if tot<p else -1.0),0.0 if tot==p else (co-1 if tot>p else -1.0)))
ev.sort()
hist=collections.defaultdict(list); out=[]; K=15
for t0,le,h,a,res,ru,ro in ev:
    hh=hist[(le,h)]; ha=hist[(le,a)]
    if len(hh)>=8 and len(ha)>=8:
        pred=(sum(hh[-60:])/(len(hh[-60:])+K)+sum(ha[-60:])/(len(ha[-60:])+K))
        out.append((t0,pred,res,ru,ro))
    hist[(le,h)].append(res); hist[(le,a)].append(res)
print('games with club history',len(out),'of',len(ev))
c=int(len(out)*0.6)
def corr(x,y):
    mx,my=statistics.mean(x),statistics.mean(y); sx=statistics.pstdev(x); sy=statistics.pstdev(y)
    return sum((a-mx)*(b-my) for a,b in zip(x,y))/len(x)/(sx*sy) if sx*sy else 0
for name,rows in (('DISCOVERY',out[:c]),('HOLDOUT',out[c:])):
    r=corr([x[1] for x in rows],[x[2] for x in rows]); print(name,'N',len(rows),'corr(pred club tilt, residual)=',round(r,3),'z=',round(r*math.sqrt(len(rows)),1))
qs=statistics.quantiles([x[1] for x in out[:c]],n=10)
for name,rows in (('DISCOVERY',out[:c]),('HOLDOUT',out[c:])):
    for lab,sel,col in (('top decile pred (Over)',lambda x:x[1]>=qs[8],4),('bottom decile pred (Under)',lambda x:x[1]<=qs[0],3)):
        v=[x[col] for x in rows if sel(x)]
        if len(v)>20:
            m=statistics.mean(v); z=m/((statistics.pstdev(v) or 1e-9)/math.sqrt(len(v)))
            print(f"  {name} {lab}: N={len(v)} ROI={m*100:+.1f}% z={z:+.1f}")
